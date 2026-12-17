"""Repack the measured triangle runs for closed-camera cabin exploration.

The exact same vertex bytes, visibility bytes, triangle order and attributes
are used as in the master. The extra packets keep first entry and streaming
small without changing the editable model or imposing a motion restriction.
Free orbit, slicing, animation and manual inspection use their original data.

Input: one or more rosters from gaze-roster.mjs and the packed sightlines.
"""
import argparse
import collections
import concurrent.futures
import functools
import hashlib
import json
from pathlib import Path
import struct
import zlib

import meshoptimizer as meshopt
import numpy as np

root=Path('build/skyway')
stream=root/'Atlas/stream'
catalogue=json.loads(zlib.decompress((stream/'catalogue.bin').read_bytes()))['data']
harness=json.loads(zlib.decompress((stream/'radiance.bin').read_bytes()))['harness']['links']
meshes=catalogue['meshes']
items=catalogue['items']


def index():
    grouped=collections.defaultdict(list)
    for i,mesh in enumerate(meshes):
        for level in ('h','l'):
            if level+'f' not in mesh:continue
            f,off=mesh[level+'f']
            grouped[f].append((off,str(i)+level,mesh[level]))
    lookup={}
    for f,group in grouped.items():
        next_off=ao=0
        for off,key,rows in sorted(group):
            assert off==next_off
            lookup[key]=(f,off,ao,rows)
            for row in rows:
                next_off+=row[5]+row[6]+sum(s[0] for s in (row[8] or [])) if len(row)>8 else row[5]+row[6]
                ao+=2*row[2]
    return lookup

source=index()


@functools.lru_cache(maxsize=42)
def read(file):
    b=(stream/(file+'.bin')).read_bytes()
    cut,n,a=struct.unpack_from('<III',b)
    g=zlib.decompress(b[12:12+cut])
    o=zlib.decompress(b[12+cut:])
    assert len(g)==n and len(o)==a
    return g,o


def masks(camera):
    raw=(root/'dawn/eyes'/(camera+'.bin')).read_bytes()
    data=zlib.decompress(raw[4:])
    assert len(data)==struct.unpack_from('<I',raw)[0]
    p=np.frombuffer(data,'<u4')
    assert list(p[:2])==[0xa3805a02,int(camera.replace('-',''))]
    i=7
    mask={}
    while i<len(p):
        key=int(p[i]);i+=1
        length=key>>24
        mask[key&0xffffff]=int.from_bytes(p[i:i+length].tobytes(),'little')
        i+=length
    assert i==len(p)
    return int(p[2]),mask

def mirror(id):
    obj=items[id]
    return (obj.get('props',{}).get('lavatory') or
        obj['name'].startswith(('Pilot lavatory','Pilot rooms • passage')) or
        obj['path'][-1].startswith('CCRC'))


def survey(plans,guard):
    all_views=collections.defaultdict(dict)
    zeros=collections.defaultdict(list)
    step=None
    for camera,keys in sorted(plans.items()):
        batch,mask=masks(camera)
        if step is None:step=batch
        assert step==batch
        for key,ids in keys.items():
            rows=source[key][3]
            counts=[]
            # Preserve the original index layout for picking lights, mirror
            # optics, morph data, decal lettering and per-vertex harness UV.
            keep=key in harness or any(mirror(i) for i in ids) or key in guard.get(camera,set())
            for j,row in enumerate(rows):
                if keep or row[1] or len(row)>8 and row[8]:
                    counts.append(-1)
                    continue
                prism=j+(64 if key.endswith('h') else 0)
                hit=0
                for item in ids:hit|=mask.get(item*128+prism,-1)
                if hit>0 and hit.bit_count()*9*3*batch>=row[3]*8:hit=-1
                counts.append(hit)
            if not any(counts):zeros[camera].append(key)
            else:all_views[key][camera]=tuple(counts)
    return all_views,zeros,step


def versions(key,entries,batch):
    rows=source[key][3]
    def cost(counts):
        size=0
        for row,bits in zip(rows,counts):
            raw=row[5]+row[6]+2*row[2]
            size+=raw if bits<0 else raw*min(1,bits.bit_count()*3*batch/row[3])
        return size
    def union(sets):
        return tuple(functools.reduce(int.__or__,bits) for bits in zip(*sets))
    unique=collections.defaultdict(list)
    for k,m in entries.items():unique[m].append(k)
    # Share small components across the fleet. Only issue distinct runs for
    # large parts for which locality buys a measurable transfer reduction.
    any_eye=union(list(unique))
    broad=cost(any_eye)
    average=sum(cost(part) for part in entries.values())/len(entries)
    answer=[]
    if len(unique)==1 or broad<=average*1.12+6800:
        answer.append((any_eye,sorted(entries)))
    else:
        for part,eyes in unique.items():
            answer.append((part,sorted(eyes)))
    return answer


def sphere(vertices,row):
    """Match the original WebGL draw order, including coplanar details.

    Three.js sorts opaque meshes by the centre of their uncut bounding
    spheres. Recomputing it after a trim can flip one-pixel panel seams.
    Reconstruct the original sphere with the same float32 staging round.
    """
    raw=vertices.view('<u2')[:,:3].astype('i')
    span=np.array(row[7])
    if row[4]>(16 if row[0]>=0 else 12):
        raw+=vertices[:,-4:-1].astype('i')<<16
    p=(span[:3]+raw*span[3:6]).astype('f').astype('d')
    center=.5*(p.max(axis=0)+p.min(axis=0))
    distance=np.sum((p-center)**2,axis=1)
    return [*center.tolist(),float(np.sqrt(distance.max()))]


def extract(key,counts,batch):
    file,start,origin,rows=source[key]
    geo,ao=read(file)
    pieces=[]
    buf=bytearray()
    access=bytearray()
    total=0
    for j,(row,mask) in enumerate(zip(rows,counts)):
        n,num,stride,nv,ni=row[2:7]
        end=start+nv+ni+sum(u[0] for u in (row[8] or []) if u) if len(row)>8 else start+nv+ni
        stop=origin+2*n
        if mask==-1:
            pieces.append(j)
            buf.extend(geo[start:end])
            access.extend(ao[origin:stop])
            total+=num
        elif mask:
            assert not row[1] and (len(row)<=8 or not row[8])
            clusters=(num+batch*3-1)//(batch*3)
            assert mask.bit_length()<=clusters
            ids=np.unpackbits(np.frombuffer(mask.to_bytes((clusters+7)//8,'little'),np.uint8),bitorder='little')
            tris=np.repeat(ids,batch*3)[:num].view(bool)
            vertices=meshopt.decode_vertex_buffer(n,stride,geo[start:start+nv],np.dtype((np.uint8,stride))).reshape(n,-1)
            triangles=meshopt.decode_index_buffer(num,4,geo[start+nv:end])
            index=triangles[tris]
            # Do not rotate or re-order a single surviving triangle. Exact
            # index sequences avoid differences at coincident panel seams.
            active=np.zeros(n,dtype='?')
            active[index]=True
            compact=np.cumsum(active,dtype='uint32')-1
            v=vertices[active]
            remap=compact[index]
            local=np.frombuffer(ao[origin:stop],np.uint8).reshape(n,2)[active]
            vdata=meshopt.encode_vertex_buffer(v)
            idata=meshopt.encode_index_sequence(remap,vertex_count=len(v))
            check=meshopt.decode_vertex_buffer(len(v),stride,vdata,np.dtype((np.uint8,stride))).reshape(len(v),-1)
            assert np.array_equal(v,check)
            decoded=meshopt.decode_index_sequence(len(remap),4,idata)
            assert np.array_equal(np.flatnonzero(active)[decoded],index)
            assert np.array_equal(v[decoded],vertices[index])
            pieces.append([j,len(v),len(index),len(vdata),len(idata),sphere(vertices,row)])
            buf.extend(vdata);buf.extend(idata)
            access.extend(local.tobytes())
            total+=len(index)
        start=end
        origin=stop
    assert pieces and total>0 and total%3==0
    return dict(key=key,pieces=pieces,buf=buf,ao=access,n=len(buf)+len(access),triangles=total//3)


def compress_one(args):
    group,dest=args
    g=bytearray();a=bytearray()
    offsets=[]
    for row in group:
        offsets.append((len(g),len(a)))
        g.extend(row['buf']);a.extend(row['ao'])
    body=zlib.compress(g,7)
    exposure=zlib.compress(a,8)
    payload=struct.pack('<III',len(body),len(g),len(a))+body+exposure
    assert zlib.decompress(body)==g and zlib.decompress(exposure)==a
    name='seat-'+hashlib.sha256(payload).hexdigest()[:16]
    (dest/(name+'.bin')).write_bytes(payload)
    return name,len(payload),offsets


def pack(views,step,dest,workers,threshold,share):
    unique=[]
    for key,entries in views.items():
        for counts,owners in versions(key,entries,step):
            unique.append((key,counts,owners))

    def build(task):
        key,counts,owners=task
        row=extract(key,counts,step)
        row['users']=frozenset(owners)
        return row

    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        rows=list(pool.map(build,unique))
        print(len(views),'source keys',len(rows),'versions',sum(row['n'] for row in rows),'raw bytes',flush=True)
        # Shared runs of fittings are reused across views. Bin loose screws
        # and other tiny shared groups with their consumers, to avoid a new
        # round trip costing more than their total bytes on cellular links.
        same=collections.defaultdict(list)
        for row in rows:same[row['users']].append(row)
        rows=[]
        for users,group in same.items():
            n=sum(row['n'] for row in group)
            if len(users)>1 and ((n<share and len(users)<20) or n<share/3 or share>1e8):
                for stream in sorted(users):
                    rows.extend({**row,'users':frozenset([stream])} for row in group)
            else:rows.extend(group)
        rows.sort(key=lambda row:(sorted(row['users']),row['key']))
        group=[];size=0;groups=[]
        for row in rows:
            if group:
                users=group[0]['users']
                similarity=len(users & row['users'])/max(len(users),len(row['users']))
                if size+row['n']>threshold or similarity<.8:
                    groups.append(group)
                    group=[];size=0
            group.append(row)
            size+=row['n']
        if group:groups.append(group)
        tables=collections.defaultdict(dict)
        sizes={}
        for group,(file,length,offsets) in zip(groups,pool.map(compress_one,[(group,dest) for group in groups])):
            sizes[file]=length
            for record,(geo,ao) in zip(group,offsets):
                label=record['key']
                for camera in record['users']:
                    tables[camera][label]=[file,geo,ao,record['pieces']]
    print(len(sizes),'packets',sum(sizes.values()),'unique bytes')
    return tables,sizes


def plan(args):
    dest=args.dest
    dest.mkdir(parents=True,exist_ok=False)
    plans=collections.defaultdict(lambda: collections.defaultdict(set))
    for book in args.roster:
        for camera,row in json.loads(book.read_bytes()).items():
            if args.keys and camera not in args.keys:continue
            for key,*ids in row['complete']:
                plans[camera][key].update(ids)
    guard=collections.defaultdict(set)
    for book in args.guards:
        for entry in book.read_text().splitlines():
            r=json.loads(entry)
            guard[r['key']].update(r['keep'])
    views,omitted,step=survey(plans,guard)
    tables,sizes=pack(views,step,dest,args.jobs,args.chunk,args.share)
    charges=[]
    for camera,keys in sorted(plans.items()):
        table=tables[camera]
        files=sorted(set(t[0] for t in table.values()))
        costs=sum(sizes[f] for f in files)
        charges.append(costs)
        assert set(omitted[camera])|set(table)==set(keys)
        contents={k:[files.index(f),g,a,v] for k,(f,g,a,v) in sorted(table.items())}
        payload=json.dumps([2,camera,files,sorted(omitted[camera]),contents],separators=(',',':')).encode()
        code=zlib.compress(payload,9)
        assert zlib.decompress(code)==payload
        (dest/(camera+'.bin')).write_bytes(code)
        if args.keys or camera in ('01-42','25-15','24-13','27-08','46-01','01-58','19-10'):
            print(camera,len(omitted[camera]),'hidden,',len(table),'keys,',len(files),'fetches,',costs,'bytes,',len(code),'index')
    print(len(plans),'eyes. Transfer percentiles',np.percentile(charges,[0,20,50,80,95,100]).astype(int))


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('roster',type=Path,nargs='+')
    args.add_argument('--dest',type=Path,required=True)
    args.add_argument('--jobs',type=int,default=5)
    args.add_argument('--chunk',type=int,default=1440000)
    args.add_argument('--share',type=int,default=180000)
    args.add_argument('--keys',nargs='+')
    args.add_argument('--guards',type=Path,action='append',default=[])
    plan(args.parse_args())
