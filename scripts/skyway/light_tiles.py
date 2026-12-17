"""Lossless subsets of diffuse illumination and luminaire fields for an eye.

The cubemap sweep covers opaque and transparent surfaces. Pad its
occupied cells for normal offsets, filtering and quantization. Group
shared tiles by viewpoint overlap to limit request count. Complete
fields are unchanged for inspection, motion, mirrors and fallback.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import struct
import zlib

import numpy as np
from scipy.cluster.hierarchy import linkage
from scipy.ndimage import maximum_filter
from grid import coefficients
from room_bounds import coverage

root=Path('build/skyway')
src=root/'Atlas/stream'
rad=json.loads(zlib.decompress((src/'radiance.bin').read_bytes()))
unit=np.array([6,4,3])
survey={}


def emitters(key):
    if key=='19':return 'boarding'
    if key in ['46','47']:return 'beds'
    return 'cabin'


def surface_mask(field, eye, guard, stride=1):
    # Cell centres may be offset by the material normal (up to .23 m
    # at a window), plus interpolation and the survey quantization error.
    # Work in world coordinates as the bed and aisle grids have different
    # origins, resolutions and boundary clamps.
    capture=rad['reflection'][eye[:2]]
    dims=np.array(field['size'])
    # interiorAt() clamps a sample outside the bed field back to the
    # edge of the volume. A view through the stairwell can see well past
    # that edge, especially on the lower side of the upper-deck field.
    lo=np.array(field['origin'])
    hi=lo+field['step']*(dims-1)
    base=np.array(capture['origin'])
    indices=np.stack(np.nonzero(survey[eye])[::-1],axis=1)
    xyz=np.clip(base+capture['step']*indices,lo,hi)
    snapped=np.floor((xyz-base)/capture['step']+.5).astype(int)
    snapped=np.clip(snapped,0,np.array(capture['shape'])-1)
    visible=survey[eye].copy()
    visible[tuple(snapped[:,::-1].T)]=1
    support=maximum_filter(visible,size=2*guard+1)
    axes=[]
    for i,n in enumerate(capture['shape']):
        centre=np.arange(0,dims[i],stride)+(stride-1)*.5
        p=field['origin'][i]+centre*field['step']
        at=np.floor((p-capture['origin'][i])/capture['step']+.5).astype(int)
        axes.append(np.clip(at,0,n-1))
    return support[np.ix_(*axes[::-1])]


def survey_mask(field,grid,eyes,guard):
    pad=unit*grid-np.asarray(field['size'])
    axes=np.stack((grid,unit),axis=1)[::-1].ravel()
    result=[]
    for eye in eyes:
        grid_mask=surface_mask(field,eye,guard)
        padded=np.pad(grid_mask,[(0,n) for n in pad[::-1]])
        result.append(padded.reshape(*axes).max((1,3,5)).ravel())
    return np.array(result,dtype=bool).T


def families(mask,cost,price):
    # A tree of viewpoints. Send their common samples exactly once, sharing
    # large groups across neighbouring views. Small common ranges travel in
    # the children rather than creating dozens of tiny network requests.
    m=mask.shape[1]
    tree=linkage(mask.T,method='average',metric='jaccard') if m>1 else []
    nodes=[([i],mask[:,i],None) for i in range(m)]
    for left,right,*_ in tree:
        a,b=nodes[int(left)],nodes[int(right)]
        nodes.append((a[0]+b[0],a[1]&b[1],(a,b)))
    packets=[]
    limit=8200000//(16*int(unit.prod())+2)
    def visit(node,taken):
        people,cells,children=node
        unique=np.flatnonzero(cells&~taken)
        size=cost[unique].sum()
        if len(unique) and (children is None or size>=price):
            for start in range(0,len(unique),limit):
                packets.append((people,unique[start:start+limit].tolist()))
            taken=cells
        if children:
            for child in children:visit(child,taken)
    visit(nodes[-1],np.zeros(len(mask),dtype=bool))
    return packets


def source(field,key,light):
    x,y,z=field['size']
    s='cabin-'+('strips-' if light else '')+key+'.bin'
    raw=np.frombuffer(zlib.decompress((src/s).read_bytes()),np.uint8)
    fixtures=None
    if light:
        assert field['diffusers']
        table=raw[4*4*x*y*z:].reshape(y,x,4)
        assert not table[24:].any() and not table[:,256:].any()
        fixtures=table[:24,:256,:].tobytes()
        data=raw[:4*4*x*y*z].reshape(4,z,y,x,4).transpose(0,4,1,2,3).reshape(16,z,y,x)
    else:
        data=raw.reshape(12,z,y,x)
    dims=np.array(field['size'])
    grid=(dims+unit-1)//unit
    pad=grid*unit-dims
    full=np.pad(data,[(0,0),*((0,n) for n in pad[::-1])])
    axes=np.stack((grid,unit),axis=1)[::-1].ravel()
    blocks=full.reshape(len(data),*axes).transpose(1,3,5,0,2,4,6).reshape((grid.prod(),len(data),*unit[::-1]))
    return grid,blocks,fixtures


def encode(blocks,ids):
    values=blocks[ids].transpose(1,0,2,3,4).copy()
    if len(values)==12:
        values[0]-=values[1]
        values[2]-=values[1]
        green=values[1].reshape(-1)
        green[1:]-=green[:-1]
        w=unit[0]
        green[w:]-=green[:-w]
    header=struct.pack('<HH',len(ids),len(values))+np.array(ids,'<u2').tobytes()
    # Contiguous channel planes preserve runs through blank cabin air.
    plain=header+values.tobytes()
    data=zlib.compress(plain,7)
    assert zlib.decompress(data)==plain
    return struct.pack('<I',len(plain))+data


def build(dest,key,light,args,index,tables):
    field=rad['luminaires' if light else 'volumes'][key]
    eyes=sorted(k for k in survey if (emitters(k[:2]) if light else k[:2])==key)
    if not eyes:return
    grid,blocks,fixtures=source(field,key,light)
    if fixtures:tables[key]=fixtures
    assert grid.prod()<65536
    mask=survey_mask(field,grid,eyes,args.radius)
    cost=np.asarray([len(zlib.compress(v.tobytes(),1)) for v in blocks])
    packets=families(mask,cost,args.price)
    packets.sort(key=lambda t:(-len(t[0]),min(t[1])))
    category='strips' if light else 'field'
    dest.mkdir(parents=True,exist_ok=True)
    records={k:[] for k in eyes}
    sizes=np.zeros(len(eyes),int)
    review=np.zeros_like(mask)
    def write(entry):
        views,members=entry
        ids=sorted(members)
        payload=encode(blocks,ids)
        code=hashlib.sha256(payload).hexdigest()[:16]
        (dest/(code+'.bin')).write_bytes(payload)
        return code,len(payload),views,ids
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        rows=list(pool.map(write,packets))
    for code,n,users,ids in rows:
        review[np.ix_(ids,users)]=True
        sizes[users]+=n
        for i in users:records[eyes[i]].append(code)
    assert np.array_equal(review,mask)
    for i,eye in enumerate(eyes):
        z,_,x=np.where(mask[:,i].reshape(*grid[::-1]))
        left,top=x.min()*unit[0],z.min()*unit[2]
        right,bottom=(x.max()+1)*unit[0],(z.max()+1)*unit[2]
        span=list(map(int,(left,top,min(right,field['size'][0]),min(bottom,field['size'][2]))))
        index.setdefault(eye,{})[category]=[records[eye],span,int(sizes[i])]
    print(key,len(eyes),'eyes',len(rows),'packets',sum(row[1] for row in rows),'bytes,',
          np.percentile(sizes,[0,50,95,100]).astype(int),'cost,',
          np.percentile([len(r) for r in records.values()],[0,50,95,100]).astype(int),'requests',flush=True)


def first_packets(args,key,shots):
    # Keep the actual grid when it fits inside the cost of the old mip.
    # Otherwise use a sparse average, preserving the support coefficient
    # and all eight directional terms. No per-view colour tuning.
    budget=(root/'dawn'/(key+'.bin')).stat().st_size
    field=rad['volumes'][key]
    eyes=[eye for eye in shots if eye[:2]==key]
    grids={q:coefficients(key,q) for q in (2,3)}
    def choose(eye):
        exact=shots[eye][0][2]
        if exact<=budget:
            return [1,None,exact]
        for stride,data in grids.items():
            support=surface_mask(field,eye,args.radius+1,stride)
            pixels=data*support
            packet=zlib.compress(pixels.tobytes(),7)
            if stride==2 and len(packet)>budget:continue
            assert len(packet)<budget and zlib.decompress(packet)==pixels.tobytes()
            code=hashlib.sha256(packet).hexdigest()[:16]
            (args.dest/(code+'.bin')).write_bytes(packet)
            return [stride,code,len(packet)]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for eye,preview in zip(eyes,pool.map(choose,eyes)):
            shots[eye].append(preview)


def main():
    survey.clear()
    parser=argparse.ArgumentParser()
    parser.add_argument('--dest',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=5)
    parser.add_argument('--price',type=int,default=210000,help='minimum shared packet payload estimate, in bytes')
    parser.add_argument('--survey',type=Path,action='append',required=True,help='cube coverage from bake-cells.mjs')
    parser.add_argument('--radius',type=int,default=3)
    args=parser.parse_args()
    index={};tables={}
    for path in args.survey:
        seen=set()
        for row in path.read_text().splitlines():
            eye,ids=json.loads(row)
            assert eye not in seen and ids
            if eye not in survey:
                shape=rad['reflection'][eye[:2]]['shape']
                survey[eye]=np.zeros(shape[::-1],np.uint8)
            survey[eye].ravel()[ids]=1
            seen.add(eye)
        assert len(seen)==122
    assert len(survey)==122
    for eye,hits in survey.items():coverage(eye,hits,rad['reflection'][eye[:2]])
    args.dest.mkdir(parents=True)
    for key in sorted({eye[:2] for eye in survey}):
        build(args.dest,key,False,args,index,tables)
    for key in ('cabin','boarding','beds'):
        build(args.dest,key,True,args,index,tables)
    shots={k:[v['field'],v['strips']] for k,v in index.items() if 'field' in v and 'strips' in v}
    assert len(shots)==len(survey)
    for key in sorted({eye[:2] for eye in survey}):
        first_packets(args,key,shots)
    print('initial levels',np.bincount([v[2][0] for v in shots.values()]))
    catalog=[3,unit.tolist(),shots,list(tables)]
    header=json.dumps(catalog,separators=(',',':')).encode()
    binary=struct.pack('<I',len(header))+header+b''.join(tables.values())
    (args.dest/'index.bin').write_bytes(zlib.compress(binary,9))
    print(len(shots),'positions',sum(p.stat().st_size for p in args.dest.iterdir()),'bytes')

if __name__=='__main__':main()
