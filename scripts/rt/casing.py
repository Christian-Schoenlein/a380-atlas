"""Separate directional skylight from local reflections on glossy fixtures.

The diffuse surface pass already provides a visible set at steady density.
Preserve its receiver order exactly. A second query into the real geometry
resolves the narrow gaps between harnesses, pipes and instruments.
"""
import argparse,json,zlib,os
from pathlib import Path
import numpy as np
from studies import out,geometry,setup,calculate,source,publish,studio_floor
from aperture import lobe_bank

def field(name,src,opt):
    key,rate,_,_,_=name.removeprefix('strip-').rsplit('-',4)
    v=np.load(src,mmap_mode='r')
    if opt.limit:v=v[::max(1,(len(v)+opt.limit-1)//opt.limit)]
    pts=v[:,:8]
    path=src.with_name('sky-'+name+'-'+str(opt.strata))
    file=path.with_suffix('.npy')
    if opt.limit or opt.fresh or not file.exists() or src.stat().st_mtime>file.stat().st_mtime:
        geo=geometry(key)[0]
        scene=setup(key)
        floor=key=='02'
        if floor:scene+=(studio_floor(),)
        elif key=='19-doors':
            import worklight
            folder=source.work/'pavement'/'19'
            folder.mkdir(exist_ok=True,parents=True)
            scene+=worklight.lighting(None,'19',folder)[-1:]
            floor=True
        sample=calculate(geo,path,pts,scene,[opt.strata*256,0,int(floor),10])
        assert len(sample)==len(pts)
        if not opt.limit:
            tmp=file.with_suffix('.partial.npy')
            np.save(tmp,sample)
            tmp.replace(file)
    else:sample=np.load(file,mmap_mode='r')
    assert np.isfinite(sample[:,:4]).all()
    visibility=sample[:,3].clip(0,1)
    sky=sample[:,:3]
    assert sky.min()>=0 and np.abs(sample[:,3]-visibility).max()<.0001
    delta=np.abs(visibility-v[:,11])
    print(key,len(sample),'receivers. Escape discrepancy',np.percentile(delta,[25,50,90,95,99,100]),flush=True)
    mask=sample[:,4:].copy().view('<u4')
    counts=np.count_nonzero(mask==0,axis=1)
    clear=np.count_nonzero(mask==4294967295,axis=1)
    assert (visibility[counts==16]<.01).all() and (visibility[clear==16]>.99).all()
    print('Mixed directions',np.sum((counts<16)&(clear<16)),flush=True)
    if opt.limit:return
    assert len(sample)==len(v)
    encode(key,int(rate),pts,v[:,12:15],mask,visibility,sky,opt)

def encode(key,rate,pts,incoming,mask,visibility,sky,opt):
    # Recreate the same front/back split and depth order as the irradiance grid.
    _,lo,hi=geometry(key)
    start=np.floor((lo-.035)*rate)/rate
    x,y,z=np.ceil((hi+.035-start)*rate).astype(int)
    columns=int(y*z+z*x+x*y)
    col=np.rint(pts[:,3]).astype('i')
    axis=np.searchsorted([y*z,y*z+z*x],col,side='right')
    side=(pts[np.arange(len(pts)),4+axis]>0.).astype('i')
    order=np.argsort(2*col+side,kind='stable')
    n=len(pts)
    v=visibility[order]
    keep=(v>.01)&(v<.99)
    count=int(keep.sum())
    selected=mask[order[keep]]
    reflected=(incoming-sky)/np.maximum(.05,1-visibility[:,None])
    color=np.clip(np.rint(np.log2(np.maximum(0,reflected)*2048+1)*(255/15)),0,255).astype('B')
    color[:,0]-=color[:,1];color[:,2]-=color[:,1]
    status=np.where(keep,2,(v>.5)).astype('B')
    data=np.column_stack([status,color[order]]).T.tobytes()
    code,table=lobe_bank(selected)
    assert len(code)==count and table.nbytes==3*1024*1024
    data+=code.tobytes()+table.tobytes()
    payload=zlib.compress(data,5)
    folder=Path(opt.folder)
    folder.mkdir(exist_ok=True,parents=True)
    file=publish(folder,'exhibit-sky-'+key,payload)
    info=dict(n=n,columns=columns,count=count,strata=opt.strata,bank=3,**file)
    path=source.data/opt.registry
    bank=json.loads(path.read_bytes()) if path.exists() else {}
    bank[key]=info
    path.write_text(json.dumps(bank,indent=2))
    print(key,'angular sky',info,flush=True)

if __name__=='__main__':
    os.environ['A380_LIGHT_TRANSPORT']='study'
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jobs',required=True,help='Comma-separated strip stems from studies.py, e.g. strip-11-52-3072-448-5')
    p.add_argument('--strata',type=int,default=6)
    p.add_argument('--folder',default='build/exhibit-light/Atlas')
    p.add_argument('--registry',default='casing.json')
    p.add_argument('--limit',type=int,default=0)
    p.add_argument('--fresh',action='store_true')
    opt=p.parse_args()
    if opt.strata<1 or opt.limit<0:p.error('Invalid sample count')
    for name in opt.jobs.split(','):
        field(name,out/(name+'.npy'),opt)
