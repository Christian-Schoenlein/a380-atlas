"""Lossless subsets of the existing five-level GGX reflection captures.

Each fixed eye has a surveyed set of visible cells from every direction.
Leave space around the observed cells for the normal offset and subpixel
silhouettes. Group nearby eyes where they can share the same small packet.
The full, unrestricted field remains available for motion, raw inspection
and for cabins where the smaller atlas would cost more to download.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import zlib

import numpy as np
from PIL import Image
from scipy.ndimage import maximum_filter
from room_bounds import coverage as guard_cells

root = Path('build/skyway')
stream = root / 'Atlas/stream'
metadata = json.loads(zlib.decompress((stream / 'radiance.bin').read_bytes()))


def read(key, group, cfg):
    raw = (stream / f'cabin-{group}-{key}.bin').read_bytes()
    size, = struct.unpack_from('<I', raw)
    field = np.frombuffer(zlib.decompress(raw[4:4+size]), dtype=np.uint8)
    image = np.asarray(Image.open(BytesIO(raw[4+size:])).convert('RGB'))
    assert image.shape == (cfg['h'], cfg['w'], 3)
    rgb = image.reshape(-1,114,cfg['tiles'],172,3).transpose(0,2,1,3,4).reshape(-1,114,172,3)
    n = cfg['n']
    return (field[:4*n].reshape(n,4), field[4*n:-3364*n],
            field[-3364*n:].reshape(n,58,58), rgb[:n].copy(), len(raw))


def fittings(points, cfg):
    # Recreate the hardware neighbourhood, including the original last
    # writer at overlaps. Entries come in pairs on either side of a fitting.
    step = cfg['step']
    origin = np.asarray(cfg['origin'])
    shape = np.asarray(cfg['shape'])
    room = np.zeros(shape[::-1], np.uint8)
    for i, (a,b,c,d) in enumerate(points.astype(int)):
        site = np.array([(a+256*b)/1024., (c-128)/35., d/22.])
        cell = np.floor((site-origin)/step+.5).astype(int)
        lo = np.maximum(0, cell-3)
        hi = np.minimum(shape, cell+4)
        if (hi<=lo).any():
            continue
        coords = np.meshgrid(*(np.arange(x,y) for x,y in zip(lo,hi)), indexing='ij')
        diff = np.stack(coords,axis=-1)*step + origin - site
        inside = (diff**2).sum(-1) <= .25
        room[tuple(c[inside] for c in coords[::-1])] = 1+i//2
    return room.ravel()


class Field:
    def __init__(self, key):
        self.key = key
        self.cfg = cfg = metadata['reflection'][key]
        extra = metadata['fittings'][key]
        assert cfg['tiles'] == extra['tiles'] == 23 and extra['n']%2 == 0
        points, field, depth, rgb, size = read(key,'reflect',cfg)
        hardware, more, glass, taps, added = read(key,'fittings',extra)
        assert not len(more)
        self.bytes = size + added
        self.points = np.concatenate((points, hardware))
        self.depth = np.concatenate((depth, glass))
        self.rgb = np.concatenate((rgb, taps))
        self.rooms = fittings(hardware, cfg)
        a,b,c,self.blend = field.reshape(4,-1)
        self.walk = np.array([a.astype(np.int32)+256*(c%4).astype(np.int32),
                              b.astype(np.int32)+256*(c//4).astype(np.int32)])
        assert self.walk.max() < cfg['n']
        assert self.walk.shape[1] == len(self.rooms)

    def needs(self, eye, cells, guard):
        hit = np.zeros(self.cfg['shape'][::-1], np.uint8)
        hit.ravel()[cells] = 1
        guard_cells(eye, hit, self.cfg)
        mask = maximum_filter(hit, size=1+2*guard).ravel().astype(bool)
        main = set(np.unique(self.walk[:,mask]).tolist())
        extra = set(np.unique(self.rooms[mask]).tolist()) - {0}
        return main, extra

    def packet(self, main, extra, method):
        # Keep the addresses and interpolation weights for every cell
        # referencing the selected probes, including cells not in the survey.
        ids = sorted(main)
        first = len(ids) if extra else 0
        extra = sorted(extra)
        for room in extra:
            base = self.cfg['n'] + (room-1)*2
            ids.extend([base,base+1])
        lookup = np.full(len(self.points),-1,np.int32)
        lookup[ids] = np.arange(len(ids))
        a,b = lookup[self.walk]
        usable = (a>=0)&(b>=0)
        a = np.where(usable,a,0)
        b = np.where(usable,b,0)
        cells = np.stack((a&255,b&255,(a>>8)+4*(b>>8),self.blend*usable)).astype(np.uint8)
        assert np.array_equal(a,cells[0].astype(int)+256*(cells[2].astype(int)%4))
        assert np.array_equal(b,cells[1].astype(int)+256*(cells[2].astype(int)//4))
        raw = self.points[ids].tobytes()+self.depth[ids].tobytes()+cells.tobytes()
        if extra:
            table = np.zeros(256,np.uint8)
            table[extra] = np.arange(1,len(extra)+1)
            raw += table[self.rooms].tobytes()
        packed = zlib.compress(raw, 6)
        count = len(ids)
        rows = (count+22)//23
        atlas = np.zeros((23*rows,114,172,3), np.uint8)
        atlas[:count] = self.rgb[ids]
        raster = atlas.reshape(rows,23,114,172,3).transpose(0,2,1,3,4).reshape(114*rows,-1,3)
        image = BytesIO()
        Image.fromarray(raster).save(image, format='WEBP', lossless=True, quality=66, method=method)
        # Re-read the final encoded colours. These values are logarithmic
        # radiance, not display RGB. Never apply another lossy encode.
        colours = image.getvalue()
        assert np.array_equal(raster, np.asarray(Image.open(BytesIO(colours))))
        header = struct.pack('<4sHHII',b'A38G', count, first, len(packed), len(raw))
        return header + packed + colours


def clusters(choices, cost):
    def size(row):
        return len(row[0])+2*len(row[1])

    groups = sorted(choices, key=lambda x: size(x))
    while True:
        best = None
        for i,small in enumerate(groups):
            for j in range(i+1, len(groups)):
                large = groups[j]
                union = tuple(a|b for a,b in zip(small,large))
                spent = 0
                for g in (small,large):
                    spent += len(g[2])*(size(union)-size(g))
                price = spent/max(1,min(size(small),size(large)))
                if price <= cost and (best is None or price < best[0]):
                    best = price,i,j,union
        if best is None:
            return groups
        _,i,j,merged = best
        groups.pop(j)
        groups[i] = merged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dest', type=Path, required=True)
    parser.add_argument('--raster', type=Path, action='append', required=True)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--method', type=int, default=4)
    parser.add_argument('--guard', type=int, default=2)
    parser.add_argument('--merge', type=float, default=.23)
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    args.dest.mkdir(parents=True)
    cells = {}
    for raster in args.raster:
        seen = set()
        for row in raster.read_text().splitlines():
            eye, coverage = json.loads(row)
            assert eye not in seen and coverage
            seen.add(eye)
            cells.setdefault(eye,set()).update(coverage)
        if not args.probe:
            assert len(seen)==122
    manifest = {}
    stats = []
    for key in sorted({s[:2] for s in cells}):
        f = Field(key)
        candidates = []
        for eye in sorted(k for k in cells if k[:2]==key):
            main_ids, hardware = f.needs(eye, list(cells[eye]), args.guard)
            # If even an optimistic lossless encoding cannot beat the shared
            # whole cabin, that larger room can keep using the full dataset.
            if (len(main_ids)+2*len(hardware))*12400 < f.bytes:
                candidates.append((main_ids,hardware,{eye}))
        groups = clusters(candidates, args.merge)

        def encode(sets):
            main_ids, hardware, eyes = sets
            size = len(main_ids)+2*len(hardware)
            data = f.packet(main_ids,hardware,args.method)
            use = len(data)<f.bytes*.93
            code = hashlib.sha256(data).hexdigest()[:16]
            if use:
                (args.dest/(code+'.bin')).write_bytes(data)
            return sorted(eyes), size, len(data), f.bytes, code if use else None

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows = list(pool.map(encode,groups))
        for eyes,n,cost,full,code in rows:
            stats.append([eyes,n,cost,full,code])
            if code:
                for eye in eyes:
                    manifest[eye] = code
        chosen = [r for r in rows if r[-1]]
        print(key, len(chosen),'files',sum(len(r[0]) for r in chosen),'eyes',
              sum(r[2] for r in chosen),'bytes',flush=True)
    index = json.dumps(manifest, separators=(',',':'), sort_keys=True)
    (args.dest/'index.json').write_text(index)
    args.dest.with_suffix('.json').write_text(json.dumps(stats))
    print(len(manifest),'of',len(cells),'viewpoints;',len(set(manifest.values())),'distinct atlases')


if __name__ == '__main__':
    main()
