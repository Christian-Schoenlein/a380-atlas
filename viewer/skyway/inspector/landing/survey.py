"""Merge the forward entrance surveys into the original packet addresses.

Run after both densities of survey.mjs for the fixed eyes and the floor.
Writes only supplemental masks. See README.md for the full procedure.
"""
from pathlib import Path
import base64
import json
import os
import struct
import zlib

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('FOLDER','build/skyway'))
LOGS = Path('qa/skyway') / os.environ.get('OUT','landing')
TARGET = Path(os.environ.get('DEST',HERE))
DAWN = DATA/'dawn'


def binary(path):
    raw = zlib.decompress(path.read_bytes()[4:])
    return memoryview(raw).cast('I')


def packet(path):
    return json.loads(zlib.decompress(path.read_bytes()))


def collect(name):
    result = {}
    sampled = []
    for suffix in ('','-hd'):
        lines = (LOGS / f'{name}{suffix}.jsonl').read_text().splitlines()
        sampled.append(set())
        for line in lines:
            key, _, groups = json.loads(line)
            # The wider HD guard can reach an additional marginal cell.
            # Both runs must cover the same columns on the same decks.
            sample = key if name == 'eyes' else ((key-8)//(8*53),(key-8)%53)
            sampled[-1].add(sample)
            slots = result.setdefault(key,{})
            for tag,count,hits in groups:
                slots.setdefault((tag,count),set()).update(hits)
    assert sampled[0] == sampled[1] and len(sampled[0]) == (36 if name == 'eyes' else 15), (
        f'Incomplete {name} survey')
    return result


def masks(data,start,end):
    result = {}
    while start < end:
        tag, n = data[start]&0xffffff, data[start]>>24
        result[tag] = data[start+1:start+1+n]
        start += n+1
    assert start == end
    return result


def supplement(groups,old,tags=None):
    data = []
    residents = set()
    for (tag,count),hits in groups.items():
        if tag not in (old if tags is None else tags):
            continue
        words = old.get(tag,())
        extra = [i for i in hits if not words or not words[i>>5] & (1<<(i%32))]
        if not extra:
            continue
        residents.add(tag>>7)
        n = (count+31)//32
        assert n < 256 and len(words) in (0,n)
        block = [0]*n
        for i in extra:
            # Leave two extra clusters on each side for MSAA edge samples.
            for j in range(max(i-2,0),min(count,i+3)):
                block[j>>5] |= 1<<(j%32)
        data += [n<<24|tag] + block
    if not data:
        return None,residents
    raw = struct.pack('<%dI'%len(data),*data)
    return base64.b64encode(zlib.compress(raw,9)).decode(),residents


def fixed():
    items = packet(DATA/'Atlas/stream/catalogue.bin')['data']['items']
    visible = packet(DAWN/'rooms.bin')['visible']
    summary,overlays = {},{}
    for shot,groups in collect('eyes').items():
        if not groups:
            continue
        data = binary(DAWN/'eyes'/f'{shot}.bin')
        assert data[2] == 48
        old = masks(data,7,len(data))
        patch,residents = supplement(groups,old)
        if patch:
            overlays[shot] = patch
        _,_,_,skip,table = packet(DAWN/'views'/f'{shot}.bin')
        # A patch can enable more triangle runs, but cannot restore a
        # missing packet. Keep its original mesh in the download list.
        for tag,_ in groups:
            obj = tag>>7
            key = str(items[obj]['mesh']) + ('h' if tag%128>=64 else 'l')
            if key in skip or obj not in visible[shot]:
                residents.add(obj)
            elif key in table:
                slot = tag%64
                row = next((r for r in table[key][3] if (r if isinstance(r,int) else r[0])==slot),None)
                if row is None or (not isinstance(row,int) and tag not in old):
                    residents.add(obj)
        if residents:
            summary[shot] = sorted(residents)
    return summary,overlays


def floor():
    data = binary(DAWN/'freewalk.bin')
    assert tuple(data[:4]) == (0xa3805a03,32,53,8)
    base = 9+2*data[2]*data[3]
    tags = set(data[base:data[8]])
    assert data[6] == len(tags)
    patches = {}
    for cell,groups in collect('floor').items():
        old = masks(data,data[cell],data[cell+1])
        if old:
            patch,_ = supplement(groups,old,tags)
            if patch:
                patches[cell] = patch
    return patches


if __name__ == '__main__':
    shots,eyes = fixed()
    payloads = dict(sightlines=shots,clusters=eyes,ground=floor())
    TARGET.mkdir(exist_ok=True,parents=True)
    for name,payload in payloads.items():
        text = json.dumps(payload,separators=(',',':'))+'\n'
        (TARGET/(name+'.json')).write_text(text)
        print(name,len(payload),'positions',len(text),'bytes')
