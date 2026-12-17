"""Reorder existing quantized mesh data for the opening bank. A conservative
visibility test runs over the complete aircraft and a second time without
its right half shell. The union is sufficient before separation. The
complement is still delivered for free orbit and exploded views. There
is no additional quantization, resampling, or mesh simplification here.
"""
import argparse
from pathlib import Path
import json
import zlib
import struct
import numpy as np
import meshoptimizer as m
from source import dest, tmp, qa
import sight

m.encode_vertex_version(0)
m.encode_index_version(1)

def header(name,root=dest):
    raw=zlib.decompress((root/(name+'.jet')).read_bytes())
    return json.loads(raw[4:4+int.from_bytes(raw[:4],'little')])

def planes(table):
    # Hidden rib geometry compresses best as sixteen planar byte streams.
    # Predict the position against the preceding vertex. Zigzag the signed
    # differences so a one-unit motion in either direction has high byte 0.
    m=table.copy()
    p=m.view('<i2')[:,:3]
    p[1:]-=p[:-1]
    p[:]=(p<<1)^(p>>15)
    return m.T.tobytes()

def restore(data,count):
    m=np.frombuffer(data,'B').reshape(16,count).T.copy()
    p=m.view('<u2')[:,:3]
    p[:]=np.cumsum((p>>1)^(-(p&1)),axis=0,dtype='<u2')
    return m

def read(name,root=dest):
    data=zlib.decompress((root/(name+'.jet')).read_bytes())
    end=4+int.from_bytes(data[:4],'little')
    info=json.loads(data[4:end])
    for row in info['meshes']:
        group,spin,count,size,vs,isize,*box=row
        block=data[end:end+vs]
        v=restore(block,count) if info.get('planes') else m.decode_vertex_buffer(count,16,block).view('u1').reshape(count,16).copy()
        if info.get('predict'):
            v[:,12]+=v[:,13]
            v[:,14]+=v[:,13]
        i=m.decode_index_buffer(size,4,data[end+vs:end+vs+isize]).reshape(-1,3)
        assert i.max()<len(v)
        end+=vs+isize
        p=(v[:,:6].copy().view('<u2')*np.array(box[3:])+box[:3]).astype('f')
        yield (group,spin,box,p,v,i)
    assert end==len(data)

def write(name,items,header=None,output=tmp):
    meta=dict(header or {})
    meta['meshes']=[]
    meta["predict"]=True
    flat=name=='ribs'
    if flat:
        meta["planes"]=True
    buf=bytearray()
    for group,spin,box,v,ix in items:
        if not len(ix):continue
        ix=ix.ravel().copy()
        mask=np.zeros(len(v),bool)
        mask[ix]=True
        remap=np.cumsum(mask,dtype='u4')-1
        table=v[mask]
        table[:,12]-=table[:,13]
        table[:,14]-=table[:,13]
        ids=remap[ix].astype('u4')
        vb=planes(table) if flat else m.encode_vertex_buffer(table)
        ib=m.encode_index_buffer(ids)
        check=restore(vb,len(table)) if flat else m.decode_vertex_buffer(len(table),16,vb).view('u1').reshape(-1,16)
        assert np.array_equal(table,check)
        ia=m.decode_index_buffer(len(ids),4,ib).reshape(-1,3)
        b=np.concatenate([ids.reshape(-1,3)]*2,axis=1)
        assert np.any([np.all(ia==b[:,k:k+3],axis=1) for k in range(3)],axis=0).all()
        meta['meshes'].append([group,spin,len(table),len(ids),len(vb),len(ib),*box])
        buf.extend(vb)
        buf.extend(ib)
    meta=json.dumps(meta,separators=(',',':')).encode()
    file=zlib.compress(struct.pack('<I',len(meta))+meta+buf,9)
    (output/(name+'.jet')).write_bytes(file)
    print(name,len(file),len(buf),len(items),flush=True)

def split(base,output):
    output.mkdir(exist_ok=True,parents=True)
    info=header('cruise',base)
    if info.get('predict'):raise ValueError('Provide the unpartitioned files from aircraft.py')
    original=list(read('cruise',base))
    n0=len(original)
    inventory=original+list(read('orbit',base))
    m.encode_vertex_version(1)
    opaque=[]
    for group,spin,box,p,v,i in inventory:
        skip=group in {'skinR','keelR'}
        opaque.append((group,(p,np.full_like(p,skip),None,None,i.ravel())))
    sight.program('bank.comp')
    hits=sight.select(opaque,'bank')
    pos=0
    # The rear opening cannot see into the intakes. Ship all four rotors
    # with the first turn and apply the same clock to them when they arrive.
    start=[]
    early=[]
    rest=[]
    for g,s,box,p,v,ix in original:
        (early if s else start).append((g,s,box,v,ix))
    for k,(g,spin,box,p,v,i) in enumerate(inventory):
        mask=hits[pos:pos+len(i),1].copy()
        pos+=len(i)
        if k<n0:continue
        seen=np.zeros(len(v),bool)
        seen[i[mask]]=True
        mask|=np.any(seen[i],axis=1)
        if spin:mask[:]=True
        early.append((g,spin,box,v,i[mask]))
        rest.append((g,spin,box,v,i[~mask]))
    assert pos==len(hits)
    # The array under the radome appears at the end of the opening slice.
    # Exposed turbines and wing internals first appear during separation.
    structure=[]
    for g,s,box,p,v,ix in read('machinery',base):
        (early if g=='rad' else structure).append((g,s,box,v,ix))
    write('ribs',structure,output=output)
    write('bank',early,output=output)
    write('far',rest,output=output)
    write('cruise',start,info,output=output)
    print('visible',sum(len(q[-1]) for q in early),'complement',sum(len(q[-1]) for q in rest))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',type=Path,default=dest)
    parser.add_argument('--output',type=Path,default=tmp/'ordered')
    args=parser.parse_args()
    split(args.base,args.output)
