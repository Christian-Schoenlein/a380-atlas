"""Visible surface-light columns for fixed cabin viewpoints.

The online inspector looks up fine irradiance with a tangent-plane test
and a binary search along the dominant normal. Preserve the integer
depths, their column order, the sign-separated lists and fixture pairs.
Open cameras and views in motion keep the unrestricted pages.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np
from scipy.ndimage import maximum_filter
from room_bounds import camera,silver

src=Path('build/skyway/Atlas/stream')
def read(name):return zlib.decompress((src/(name+'.bin')).read_bytes())
meta=json.loads(read('radiance'))


def pack(key):return 'portal' if key=='19' else 'bed' if key in ['46','47'] else 'upright'


def fade(n,start,end):
    t=min(1.,max(0.,(n-start)/(end-start)))
    return t*t*(3.-2.*t)


def pages(eye):
    key=eye[:2]
    book=meta['surface'][pack(key)]
    x,y,z=camera(eye)
    if abs(y)>(6.6 if key=='19' else 4.4) or z<2.1 or z>10.9 or x<.5 or x>59:return
    # Retain exactly the pages in bands() at rest. The reader always has
    # a full fallback in case the browser requests any additional zone.
    deck=2 if z>=7.8 else (1 if z>=5 else 0)
    other=(0 if z<6.4 else 2) if deck==1 else 1
    front=max(6.5-x,x-11.12,abs(y)-.8)
    aft=max(55.06-x,x-57.5,abs(y)-1.73)
    hatch=max(18.37-x,x-19.51,abs(y)-.51)
    for level in [deck,other]:
        if level!=deck:
            if min(level,deck)==0:
                if abs(z-5)>=.43+1.04*(1-fade(hatch,0,1.32)):continue
            elif abs(z-7.8)>=.43+1.73*(1-fade(min(front,aft),0,1.32)):continue
        middle=int(x//3)+20*level
        for zone in (middle,middle-1,middle+1):
            if zone//20==level and key in book.get(str(zone),{}):yield zone


@lru_cache(maxsize=7)
def source(bank,zone):
    book=meta['surface'][bank]
    schema=book['geometry']
    nx,ny,nz=schema['sz']
    pitch=1/schema['rate']
    m,n=schema['cols'],book[str(zone)]['count']
    data=np.frombuffer(read(f'cabin-detail-{bank}-{zone}'),np.uint8)
    header=data[:2*m].reshape(2,m)
    signed=np.repeat(np.arange(m*2,dtype=np.int32),header.T.ravel().astype(np.int32))
    assert len(signed)==n
    values=data[2*m:].reshape(5,n)
    # Position is in the (u,v,depth) frame of each column family.
    origin=[3*(zone%20)-pitch,-3.6,schema['starts'][zone//20]-pitch]
    xyz=np.empty((3,n),np.float32)
    offset=0
    for axis,width,height in ((0,ny,nz),(1,nz,nx),(2,nx,ny)):
        first,last=np.searchsorted(signed,[2*offset,2*(offset+width*height)])
        rows=slice(first,last)
        u,v=(axis+1)%3,(axis+2)%3
        idx=(signed[rows]>>1)-offset
        xyz[u,rows]=(idx%width+.5)*pitch+origin[u]
        xyz[v,rows]=(idx//width+.5)*pitch+origin[v]
        xyz[axis,rows]=(values[0,rows]+256.*values[1,rows])/8192.+origin[axis]
        offset+=width*height
    assert offset==m and np.isfinite(xyz).all()
    return signed,values,xyz


def select(eye,zone,active,extra=0.075):
    key=eye[:2]
    bank=pack(key)
    book=meta['surface'][bank]
    m=book['geometry']['cols']
    signed,values,xyz=source(bank,zone)
    origin,step,shape,support=active
    coords=[np.clip(np.floor((xyz[i]-origin[i])/step).astype(np.int32),0,shape[i]-1) for i in range(3)]
    use=support[tuple(coords[::-1])]
    cx,_,cz=camera(eye)
    # The joins at the loaded pallet sills and under the forward stair
    # are narrower than a sample of the visibility cube. Keep lighting
    # on both faces of those returns even through subpixel gaps.
    if cz<5:
        use|=(xyz[1]>1.20)&(xyz[1]<2.03)&(xyz[2]>3.02)&(xyz[2]<3.23)
    if 6.25<cx<14.25 and 5<cz<7.8:
        use|=(xyz[0]>7.33)&(xyz[0]<11.36)&(xyz[2]>7.67)&(xyz[2]<7.88)
    use&=np.abs(xyz[0]-cx)<=3+extra
    reduced=np.bincount(signed[use],minlength=2*m)
    assert reduced.max()<256
    cols=reduced.astype(np.uint8).reshape(m,2).T
    exact=np.flatnonzero(use)
    colours=np.frombuffer(read(f'cabin-detail-{key}-{zone}'),np.uint8).reshape(7,-1)
    assert colours.shape[1]==len(signed)
    used=len(exact)
    plain=cols.tobytes()+values[:,exact].tobytes()+colours[:,exact].tobytes()
    code=zlib.compress(plain,6)
    assert len(plain)==2*m+12*used and zlib.decompress(code)==plain
    return used,len(signed),code


def survey(paths,guard):
    result={}
    for path in paths:
        for record in path.read_text().splitlines():
            eye,(ids,dims,origin,step)=json.loads(record)
            if eye not in result:
                result[eye]=(origin,step,dims,np.zeros(dims[::-1],np.uint8))
            o,s,d,mask=result[eye]
            assert d==dims and s==step and np.allclose(origin,o)
            mask.ravel()[ids]=1
    for eye,(o,s,d,mask) in result.items():
        silver(eye,mask,np.array(o),s)
        result[eye]=(o,s,d,maximum_filter(mask,size=guard*2+1).astype(bool))
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--dest',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=4)
    parser.add_argument('--survey',type=Path,action='append',required=True)
    parser.add_argument('--guard',type=int,default=1)
    parser.add_argument('--shots',nargs='*')
    args=parser.parse_args()
    masks=survey(args.survey,args.guard)
    args.dest.mkdir(parents=True)
    books={}
    def work(entry):
        eye,zone=entry
        n,total,code=select(eye,zone,masks[eye])
        name=hashlib.sha256(code).hexdigest()[:16]
        (args.dest/(name+'.bin')).write_bytes(code)
        return eye,zone,n,total,name,len(code)
    items=sorted(((eye,zone) for eye in (args.shots or masks) for zone in pages(eye)),key=lambda t:(pack(t[0][:2]),t[1],t[0]))
    with ThreadPoolExecutor(args.jobs) as pool:
        for eye,zone,n,total,code,size in pool.map(work,items):
            books.setdefault(eye,{})[zone]=[code,n,size]
            print(eye,zone,n,total,size,flush=True)
    (args.dest/'index.json').write_text(json.dumps(books,separators=(',',':'),sort_keys=True))
    print(len(books),'eyes,',len(items),'pages,',sum(p.stat().st_size for p in args.dest.iterdir()),'bytes')

if __name__=='__main__':main()
