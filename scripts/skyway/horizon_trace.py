"""Trace external visibility for occluded, self-contained rig components.
Run after horizon.py, on the RTX PC. Numbers are original mesh and vertex IDs.
Individual moving panels never serve as blockers for the static airframe.
"""
import argparse
import collections
from pathlib import Path
import struct
import base64
import subprocess
from source import (tmp, items, matrix, assignment, catalog, meshopt, np, zlib, json, lights)
import sight

def blocks(root):
    files,table=json.loads(zlib.decompress((root/'view.bin').read_bytes()))
    chunks=[]
    for f in files:
        packet=(root/f).read_bytes()
        n,raw,access=struct.unpack_from('<III',packet)
        g=zlib.decompress(packet[12:12+n])
        a=zlib.decompress(packet[12+n:])
        assert len(g)==raw and len(a)==access
        chunks.append((g,a))
    return table,chunks

def pieces(table,chunks,key):
    if not table[key]:
        return
    part,off,base,layout=table[key]
    buf,ao=chunks[part]
    for j,row in enumerate(layout):
        tex,alpha,n,nindex,stride,nv,ni,span,*morph=row
        octets=np.frombuffer(ao,'B',2*n,base).reshape(-1,2)
        v=meshopt.decode_vertex_buffer(n,stride,buf[off:off+nv],np.dtype((np.uint8,stride))).reshape(n,-1)
        off+=nv
        orig=meshopt.decode_index_buffer(nindex,4,buf[off:off+ni]).reshape(-1,3)
        off+=ni
        shapes=[]
        for length,*scale in (morph[0] if morph else []):
            shapes.append((buf[off:off+length],scale))
            off+=length
        yield j,row,v,octets,orig,shapes
        base+=n*2

def vertices(v,row):
    q=v.view("<u2")[:,:3].astype("i")
    if row[4]>(16 if row[0]>=0 else 12):
        q+=v[:,-4:-1].astype("i")<<16
    return (q*row[7][3:6]+row[7][:3]).astype("f")

def group(scene,i):
    p=items[i].get('props',{})
    if scene=='45':
        return assignment[i]
    if scene=='48' and p.get('swing'):
        return None
    if scene=='50':
        if p.get('travel') is not None:
            return None
        if p.get('departure'):
            return 'flex'
        link=catalog['departure']['drives'].get(str(i))
        if link:
            return 'pod'+str(link[0])
    return 'solid'

def trace(key,path,poses,source,hits,samples,art=None,frame=None):
    geo=path.with_suffix('.geo')
    parts=[]
    n=t=c=0
    with geo.open('wb') as f:
        f.write(bytes(16))
        for mesh,member in poses:
            xf=matrix(member)
            controls=items[member].get('props',{})
            if art is not None and controls.get('gate'):
                name,on=controls['gate']
                if (catalog['departure']['controls'][name][frame]>=.0001)!=on:
                    continue
            for k,points,indices in source[mesh]:
                if art is not None and k in art[0]:
                    start,count=controls['shapes']
                    weights=art[1][frame,start:start+count]
                    assert len(weights)==len(art[0][k])
                    points=points+np.einsum('t,tij->ij',weights,art[0][k])
                v=np.zeros((len(points),6),'f')
                v[:,:3]=points @ xf[:3,:3].T+xf[:3,3]
                parts.append((k,len(indices)))
                f.write(struct.pack('<II',len(v),indices.size))
                v.tofile(f)
                (indices+np.uint32(n)).astype('<u4').tofile(f)
                n+=len(v)
                t+=len(indices)
                c+=1
        f.write(bytes(128))
        f.seek(0)
        f.write(struct.pack('<4I',n,t,c,2))
    if n<128 or t<1400 or c<2:
        for k,size in parts:
            hits[k][:]=True
        return
    with path.with_suffix(".rig").open("wb") as file:
        np.array([t,1,1,24,samples,1,0,3],"<u4").tofile(file)
        file.write(bytes(128+96+384+1024*512*8))
        file.truncate(file.tell()+32*t)
    subprocess.run([sight.tracer,geo,tmp/"plain.bin",path],check=True,stdout=subprocess.DEVNULL)
    result = np.memmap(path.with_suffix(".samples"),dtype="<f4",mode='r').reshape(-1,20)[:,0]
    assert len(result)==t and np.isfinite(result).all()
    base=keep=0
    for k,size in parts:
        ok=result[base:base+size]>.5
        hits[k]|=ok
        keep+=ok.sum()
        base+=size
    print(key,t,int(keep),flush=True)

def main(args):
    table,chunks=blocks(args.base)
    poses=json.loads(args.pose.read_text())
    out=args.base/'passes'
    out.mkdir(exist_ok=True)
    sight.tracer=tmp/'silhouette'
    sight.program('horizon.comp')
    source=collections.defaultdict(list)
    targets={}
    animation=catalog['departure']
    samples=np.frombuffer(base64.b64decode(animation['values']),'<f4').reshape(-1,animation['width'])
    for mesh in table:
        for j,row,v,ao,indices,shapes in pieces(table,chunks,mesh):
            if row[1] or mesh in lights['harness']['links']:
                continue
            points=vertices(v,row)
            name=mesh+':'+str(j)
            source[mesh].append((name,points,indices))
            if shapes:
                deltas=[]
                for b,s in shapes:
                    signed=meshopt.decode_vertex_buffer(len(v),12,b,np.dtype((np.int16,6))).reshape(-1,6)
                    deltas.append(signed[:,:3].astype('f')*np.array(s,'f'))
                targets[name]=np.stack(deltas)
    for shot,frame in poses.items():
        scene=shot[:2]
        if args.scenes and scene not in args.scenes:
            continue
        file=out/(scene+'.npz')
        if args.resume and file.exists():
            continue
        hits={}
        batches=collections.defaultdict(list)
        for mesh,ids in frame['items']:
            for member in ids:
                g=group(scene,member)
                if g is not None:
                    batches[g].append((mesh,member))
                for k,v,indices in source[mesh]:
                    if k not in hits:
                        hits[k]=np.zeros(len(indices),bool)
                    if g is None:
                        hits[k][:]=True
        for g,places in batches.items():
            if g=='flex':
                # Include both shutter states and the extreme flex poses.
                for frame in [0,32,158,270,391,436,438,439,476,533,575]:
                    trace(scene+' '+g+str(frame),tmp/'silhouette-run',places,source,hits,
                          max(24,args.samples//4),(targets,samples),frame)
            else:
                trace(scene+' '+g,tmp/'silhouette-run',places,source,hits,args.samples)
        np.savez_compressed(file,**hits)
        print(shot,'complete',sum(map(np.size,hits.values())),sum(np.count_nonzero(row) for row in hits.values()),flush=True)
    for suffix in ('.samples','.rig','.geo'):
        (tmp/'silhouette-run').with_suffix(suffix).unlink(missing_ok=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('pose',type=Path)
    p.add_argument('--samples',type=int,default=128)
    p.add_argument('--scenes',nargs='*')
    p.add_argument('--resume',action='store_true')
    main(p.parse_args())
