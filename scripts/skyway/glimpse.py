"""Preserve the aircraft's apron reflections seen through actual windows.

A fitted cabin eye never leaves its position. Project the ground through the
visible geometry over a complete sphere, including additional slightly offset
views to protect thin openings. Keep the original lattice, all twelve channels
and bilinear filtering. Outside the guarded cells store each block's average
to retain the contribution of the coarsest mip levels.
"""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np
from scipy.ndimage import maximum_filter
from room_bounds import camera, rooms

root=Path('build/skyway')
stream=root/'Atlas/stream'
metadata=json.loads(zlib.decompress((stream/'radiance.bin').read_bytes()))
side=896
block=16


@lru_cache(maxsize=2)
def source(pose):
    suffix='' if pose=='01' else '-'+pose
    compressed=(stream/('apron-gloss'+suffix+'.bin')).read_bytes()
    meta=metadata['pavement'][pose]
    assert hashlib.sha256(compressed).hexdigest()==meta['sha256']
    raw=zlib.decompress(compressed)
    az=meta['azimuths']
    offset=8+80*5*2*8+az*meta['levels']*9*8
    assert np.frombuffer(raw,'<u4',2).tolist()==[side,az]
    plane=np.frombuffer(raw,np.uint8,offset=offset).reshape(3,side,side,4)
    field=plane.cumsum(axis=2,dtype=np.uint8)
    base=field.reshape(3,side//block,block,side//block,block,4).mean(axis=(2,4))
    return raw[:offset],field,np.rint(base).astype(np.uint8),len(compressed)


def write(pose,seen,radius,audit):
    head,field,base,size=source(pose)
    mask=np.zeros((side//2)**2,dtype=np.uint8)
    mask[np.array(sorted(seen))-1]=1
    cells=side//block
    blocks=mask.reshape(cells,block//2,cells,block//2).max(axis=(1,3))
    keep=maximum_filter(blocks,size=1+2*radius).astype(bool)
    # Store sites in exactly the same order as the unrestricted shader.
    image=np.where(keep[None,:,None,:,None,None],
                   field.reshape(3,cells,block,cells,block,4),
                   255 if audit else base[:,:,None,:,None,:]).reshape(field.shape)
    image[:,:,1:]-=image[:,:,:-1]
    result=zlib.compress(head+image.tobytes(),5)
    decoded=np.frombuffer(zlib.decompress(result),np.uint8,offset=len(head)).reshape(field.shape)
    used=keep.repeat(block,0).repeat(block,1)
    assert np.array_equal(decoded.cumsum(axis=2,dtype=np.uint8)[:,used],field[:,used])
    return result,size


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--dest',type=Path,required=True)
    parser.add_argument('--guard',type=int,default=2)
    parser.add_argument('--audit',action='store_true')
    parser.add_argument('--survey',type=Path,action='append',required=True)
    args=parser.parse_args()
    args.dest.mkdir(parents=True)
    index={}
    masks={}
    for path in args.survey:
        for line in path.read_text().splitlines():
            eye,points=json.loads(line)
            masks.setdefault(eye,set()).update(points)
    for eye,points in sorted(masks.items()):
        # A mirror has a second viewpoint. Open doors use apron lighting
        # in their independent angular reflection shader, even out of shot.
        p=camera(eye)
        if any(np.all(low<=p) and np.all(p<=high) for low,high in rooms()):continue
        pose=eye[:2] if eye[:2] in metadata['aprons'] else '01'
        lit=points-{0}
        if not lit:
            index[eye]='sky' if points or pose=='19' else 'closed'
            continue
        data,size=write(pose,lit,args.guard,args.audit)
        if len(data)>.86*size:continue
        tag=hashlib.sha256(data).hexdigest()[:16]
        index[eye]=[tag,len(data)]
        (args.dest/(tag+'.bin')).write_bytes(data)
        print(eye,len(lit),len(data),flush=True)
    (args.dest/'index.json').write_text(json.dumps(index,separators=(',',':'),sort_keys=True))
    print(len(index),'eyes,',len(masks)-len(index),'full,',
          sum(p.stat().st_size for p in args.dest.iterdir()),'bytes')


if __name__=='__main__':main()
