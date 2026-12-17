"""Lossless mesh runs for the camera rail through both passenger decks.

Use a 360° raster census along the whole path, plus the actual forward
sweeps. Merge every instance and camera that can share a mesh. Keep sight
lines when turning in place. The complete model is still used off the rail.
"""
import argparse
from collections import defaultdict, Counter
import concurrent.futures
import json
from pathlib import Path
import struct
import zlib
from views import source, extract, compress_one, mirror, harness, items

def combine(surveys, guard):
    hits = defaultdict(set)
    sizes = {}
    params = None
    for name in surveys:
        d = json.loads(zlib.decompress(name.read_bytes()))
        meta = (d['last'], d['batch'])
        if params is None:
            params = meta
        assert d['scene'] == '01' and meta == params
        for rows in d['bins'].values():
            for code, size, groups in rows:
                assert sizes.setdefault(code, size) == size
                hits[code].update(groups)
    masks = {}
    for code, groups in hits.items():
        limit = sizes[code]
        bits = sum(1 << j for j in groups)
        assert bits.bit_length() <= limit
        if bits:
            base = bits
            for j in range(1, guard + 1):
                bits |= base << j | base >> j
            bits &= (1 << limit) - 1
        masks[code] = bits
    return *params, masks

def roster(files, last, stride):
    levels = defaultdict(set)
    route = [set() for _ in range(last // stride + 1)]
    entrance = set()
    for path in files:
        d = json.loads(path.read_bytes())
        assert d['stops'][0]['i'] == 0 and d['stops'][-1]['i'] == last
        for step in d['stops']:
            slot = int(step['i'] // stride)
            for key, *ids in step['all']:
                if key not in source:
                    continue
                route[slot].add(key)
                levels[key].update(ids)
        entrance.update(row[0] for row in d['stops'][0]['first'])
    order = {}
    for i, group in enumerate([entrance, *route]):
        for key in group:
            order.setdefault(key, i)
    return levels, order, route

def recipe(key, ids, masks, batch, protect):
    rows = source[key][3]
    # The label plate and its printed face batch independently by row.
    # Thin seals in the door and overhead seams can be seen end-on as
    # a single line of pixels when the visitor looks upwards.
    def delicate(i):
        name = items[i]['name']
        return (name.startswith('Locator •') or 'plug door, latch & porthole' in name
                or 'Scalloped bins' in name or 'Row markers' in name)
    hold = (key in protect or key in harness or any(mirror(i) or delicate(i) for i in ids))
    cut = []
    for j, row in enumerate(rows):
        if hold or row[1] or len(row) > 8 and row[8]:
            cut.append(-1)
            continue
        prism = j + (64 if key.endswith('h') else 0)
        mask = 0
        for i in ids:
            mask |= masks.get(i * 128 + prism, -1)
        if mask > 0 and mask.bit_count() * batch * 3 >= row[3] * .86:
            mask = -1
        cut.append(mask)
    return cut

def runs(mask):
    """Record gaps in the source cluster order for the per-frame draw mask."""
    start = 0
    values = []
    while mask:
        distance = (mask & -mask).bit_length() - 1
        mask >>= distance
        start += distance
        stop = ((mask + 1) & -(mask + 1)).bit_length() - 1
        values.extend([start, stop])
        start += stop
        mask >>= stop
    return values

def build(opt):
    dest = opt.dest
    last, batch, masks = combine(opt.survey, opt.guard)
    levels, order, route = roster(opt.usage, last, opt.stride)
    protect = set(opt.protect.split())
    parts = {k: recipe(k, items, masks, batch, protect) for k, items in levels.items()}
    skip = sorted(k for k, c in parts.items() if not any(c))
    keys = sorted(set(parts) - set(skip), key=lambda k: (order[k], k))
    def make(key):
        masks = parts[key]
        item = extract(key, masks, batch)
        for part in item['pieces']:
            if not isinstance(part, int):
                part.append(runs(masks[part[0]]))
        return item
    dest.mkdir(parents=True, exist_ok=False)
    with concurrent.futures.ThreadPoolExecutor(opt.jobs) as pool:
        groups, current, size = [], [], 0
        for data in pool.map(make, keys):
            # Keep the first view independent and combine neighboring
            # requests without dragging later cabins onto the critical path.
            if current and (size + data['n'] > opt.packet or
                            order[current[0]['key']] == 0 < order[data['key']] or
                            order[data['key']] > order[current[0]['key']] + 3):
                groups.append(current)
                current, size = [], 0
            current.append(data)
            size += data['n']
        groups.append(current)
        table, files, sizes, budget = {}, [], [], Counter()
        for i, (group, (f, n, offsets)) in enumerate(zip(groups, pool.map(compress_one, [(g,dest) for g in groups]))):
            name = 'mesh-' + f[5:]
            (dest/(f+'.bin')).rename(dest/(name+'.bin'))
            files.append(name)
            sizes.append(n)
            budget[order[group[0]['key']]] += n
            for item, (start, vis) in zip(group, offsets):
                table[item['key']] = [i, start, vis, item['pieces']]
    schedule = [sorted(set(table[k][0] for k in rows if k in table)) for rows in route]
    archive = json.dumps([1,last,opt.stride,files,schedule,sizes,skip,table,batch], separators=(',',':')).encode()
    payload = struct.pack('<I', len(archive)) + zlib.compress(archive, 9)
    (dest/'plan.bin').write_bytes(payload)
    print(len(table), 'levels,', len(skip), 'hidden,', len(files), 'files,', len(payload), 'index bytes')
    print('Preview, first frame, 4s, 8s, 12s, total', [sum(n for t,n in budget.items() if t<=i) for i in (0,1,5,9,13,len(route))])
    print('Unchanged exact level layout', sum(all(n==-1 for n in values) for values in parts.values()))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--survey', type=Path, action='append', required=True)
    parser.add_argument('--usage', type=Path, action='append', required=True)
    parser.add_argument('--guard', type=int, default=2)
    parser.add_argument('--protect', default='')
    parser.add_argument('--stride', type=int, default=24)
    parser.add_argument('--jobs', type=int, default=5)
    parser.add_argument('--packet', type=int, default=376000)
    parser.add_argument('--dest', required=True, type=Path)
    build(parser.parse_args())
