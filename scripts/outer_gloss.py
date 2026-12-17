"""Spatially and angularly filtered first-return lighting on exterior panels."""
from pathlib import Path
import numpy as np
import os,json,argparse,subprocess,zlib
import exterior_bounce as bounce
from web_light import publish, data
root=Path('build/outer-gloss')
out=root/'Atlas'

start=np.array([-2.,-42.,-1.])
d=np.array([77,84,28])
def prepare(keys,rate,side,spp,force):
    base=root/('grid-%d-%d'%(rate,side))
    os.environ.update(ATLAS_SPHERE=str(side),PANEL_ENERGY="ggx",PANEL_LEGS="4")
    base.mkdir(exist_ok=True,parents=True);out.mkdir(exist_ok=True,parents=True)
    layout=np.array([1./rate,*(rate*d+1),*start],'<f4')
    fp=base/'scale'
    if fp.is_file()and not np.array_equal(np.fromfile(fp,'<f4'),layout):force=True
    layout.tofile(fp)
    layout.tofile(base/'layout')
    bounce.tmp=base
    poses=sorted({bounce.geometry(k) for k in keys})
    todo=[p for p in poses if force or not (base/(p+'.idx')).is_file()]
    if todo:bounce.run('node','viewer/exterior-bounce-geometry.mjs',base,*todo)
    bounce.run('clang++','-O3','-Wall','-std=c++20','scripts/outer_distance.cpp','-o',root/'distance')
    bounce.run('clang++','-O3','-Wall','-std=c++20','-fobjc-arc','-framework','Metal','-framework','Foundation',
               'scripts/exterior_bounce.mm','-o',root/'return')
    if set(keys).isdisjoint(bounce.parked):bounce.ground(next(l for k,l in bounce.cfg['lamps'].items()if k in bounce.cfg['stages']['01']['lights']and l['type']=='SUN'))
    for k in keys:bounce.prepare(k,spp)
    for p in poses:
        contacts=base/(p+'.contacts')
        if force or not contacts.is_file():
            bounce.run(root/'distance',fp,base/p,contacts)
        stages=[k for k in keys if bounce.geometry(k)==p]
        subprocess.run([root/'return',base,p,str(spp),*stages],check=True)

def compact(raw,rate,side):
    # Fully enclosed spots return no significant radiance. Share a black
    # opaque tile between them and an empty tile between the unblocked ones.
    n=len(raw)
    passed=np.zeros(n,bool)
    black=np.zeros(n,bool)
    for i in range(0,n,4096):
        sl=slice(i,i+4096)
        a=raw[sl].astype('f')
        assert np.isfinite(a).all() and a.min()>=0 and a[:,:,:,3].max()<=1
        passed[sl]=a[:,:,:,3].max((1,2))<=.001
        black[sl]=(a[:,:,:,3].min((1,2))>.999)&(a[:,:,:,:3].max((1,2,3))<.003)
    keep=~(passed|black)
    count=int(keep.sum())
    print(n,count,'active',black.sum(),'enclosed',passed.sum(),'clear',flush=True)
    index=np.ones(n,dtype='i')
    index[black]=2
    index[keep]=3+np.arange(count)
    assert count+3<262144
    return index,np.flatnonzero(keep)

def package(key,rate,side):
    base=root/('grid-%d-%d'%(rate,side))
    geom=bounce.geometry(key)
    c=np.fromfile(base/(geom+'.contacts'),'<f4').reshape(-1,8)
    raw=np.memmap(base/(key+'.sphere'),mode='r',dtype='<f2').reshape(len(c),side,side,4)
    slot,selection=compact(raw,rate,side)
    stride=side+2
    dim=1024
    across=dim//stride
    shape=d*rate+1
    page=dim*dim
    first=(shape.prod()+page-1)//page
    layer_count=(len(selection)+3+across**2-1)//across**2
    pixels=np.zeros((first+layer_count,dim,dim,4),'B')
    n=c[:,4:7]
    n=n/np.abs(n).sum(1,keepdims=True)
    normal=np.where(n[:,2:3]>=0,n[:,:2],(1-np.abs(n[:,1::-1]))*np.where(n[:,:2]>=0,1,-1))
    u,v=np.rint((normal*.5+.5)*[63,255]).astype('i').T
    pixels.reshape(-1,4)[c[:,7].view('<u4')]=np.column_stack((slot&255,(slot>>8)&255,(slot>>16)+4*u,v))
    tiles=pixels[first:,:across*stride,:across*stride].reshape(layer_count,across,stride,across,stride,4).transpose(0,1,3,2,4,5)
    tiles[0,0,2,:,:,3]=255
    for i in range(0,len(selection),4096):
        values=raw[selection[i:i+4096]].astype('f')
        # Log radiance. The low end of the range retains night light.
        rgb=values[:,:,:,:3]
        values[:,:,:,:3]=np.log2(1+rgb*256)/11
        enc=np.uint8(np.rint(np.clip(values,0,1)*255))
        b=np.pad(enc,((0,0),(1,1),(1,1),(0,0)),mode='edge')
        b[:,0,1:-1]=enc[:,0,::-1]
        b[:,-1,1:-1]=enc[:,-1,::-1]
        b[:,1:-1,0]=enc[:,::-1,0]
        b[:,1:-1,-1]=enc[:,::-1,-1]
        b[:,0,0]=enc[:,-1,-1];b[:,0,-1]=enc[:,-1,0]
        b[:,-1,0]=enc[:,0,-1];b[:,-1,-1]=enc[:,0,0]
        ids=np.arange(len(enc))+i+3
        tiles[ids//across**2,(ids//across)%across,ids%across]=b
    header=np.array([*start,rate,*shape,first,dim,len(pixels),side,across],'<f4')
    # Decorrelate the three spectral channels before compression.
    pixels[first:,:,:,0]-=pixels[first:,:,:,1]
    pixels[first:,:,:,2]-=pixels[first:,:,:,1]
    raw=pixels.transpose(3,0,1,2)
    payload=header.tobytes()+zlib.compress(raw.tobytes(),4)
    rec=publish(out,'gloss-'+key,payload)
    print(key,'layers',len(pixels),'%.1f MiB, %.1f MiB compressed'%(raw.nbytes/1048576,len(payload)/1048576),flush=True)
    return rec

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--shots',default=','.join(bounce.order))
    p.add_argument('--rate',default=3,type=int)
    p.add_argument('--side',default=12,type=int)
    p.add_argument('--spp',default=96,type=int)
    p.add_argument('--refresh',action='store_true')
    p.add_argument('--repack',action='store_true')
    p.add_argument('--trace-only',action='store_true')
    opt=p.parse_args()
    keys=opt.shots.split(',')
    if not opt.repack:prepare(keys,opt.rate,opt.side,opt.spp,opt.refresh)
    if not opt.trace_only:
        idx=data/'hull-gloss.json'
        f=json.loads(idx.read_text()) if idx.is_file() else {}
        for k in keys:
            f[k]=package(k,opt.rate,opt.side)
            idx.write_text(json.dumps(f,indent=2))
