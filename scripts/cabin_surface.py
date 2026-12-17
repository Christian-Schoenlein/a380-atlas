"""Prepare the sparse near-surface lighting cache. No camera data is used.
The coarse directional field remains available throughout the vessel.
"""
from pathlib import Path
import math,sys,subprocess,argparse,json,time
from collections import defaultdict
import numpy as np
from scipy.ndimage import maximum_filter
from cabin_light import source,work,trace,rig
from cabin_pack import source_samples

surface=work/'surfaces'
surface.mkdir(exist_ok=True,parents=True)
base=np.array([0.,-3.6,2.])
span=np.array([60.,7.2,9.])

def raster(occupancy,rate,geometry,tag):
    exe=work/'surface'
    cpp=Path('scripts/cabin_surface.cpp')
    if not exe.exists() or exe.stat().st_mtime<cpp.stat().st_mtime:
        subprocess.run(['clang++','-O3','-std=c++20','-Wall',str(cpp),'-o',str(exe)],check=True)
    cfg,ix,v=source_samples(occupancy)
    shape=cfg['size']
    space=np.zeros(shape[::-1],dtype='B')
    confidence=np.clip(v[:,18]*2.05,0,1)*np.clip(v[:,19]*2.4,0,1)*np.clip(1.-(v[:,3]-.24)*2.5,0,1)
    confidence*=np.clip((v[:,:3].sum(-1)-.000045)*1500.,0,1)
    space.reshape(-1)[ix]=np.uint8(np.rint(confidence*255.))
    space=np.maximum(space,maximum_filter(space,size=3)//5)
    air=surface/(tag+'.space')
    with air.open('wb') as f:
        np.asarray(shape,'<i4').tofile(f)
        np.asarray([*cfg['origin'],cfg['step']],'<f4').tofile(f)
        space.tofile(f)
    raw=surface/(tag+'.raw')
    subprocess.run([str(exe),str(geometry),str(air),str(raw),str(rate)],check=True)
    dims=np.rint(span*rate).astype(int)
    points=np.memmap(raw,mode='r',dtype='<f4').reshape(-1,8)
    print('columns',len(points),'rate',rate,flush=True)
    settings=dict(dims=dims.tolist(),rate=rate,config=occupancy,origin=base.tolist())
    (surface/(tag+'.json')).write_text(json.dumps(settings))
    return points

def scout(tag,geometry,shot='01',rays=32):
    sites=np.memmap(surface/(tag+'.raw'),mode='r',dtype='<f4').reshape(-1,8)
    active='surfaces/'+tag+'-scout'
    rig(shot,sites,active,rays,0,0,kind=3)
    trace(geometry,[active])
    out=work/(active+'.samples')
    v=np.memmap(out,mode='r',dtype='<f4').reshape(-1,20)
    assert len(v)==len(sites)
    hist=np.zeros(4,dtype='int64')
    dest=surface/(tag+'.access')
    with dest.open('wb')as f:
        for i in range(0,len(v),1048576):
            a=v[i:i+1048576]
            h=np.rint(a[:,[0,1,2,3]]*[rays,rays,255/.26,rays]).astype('B')
            hist+=np.sum(h>0,axis=0,dtype='int64')
            h.tofile(f)
    print(tag,'accessible at 190,65,0,460 mm',hist)
    out.unlink()
    (work/(active+'.rig')).unlink()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',default='near')
    p.add_argument('--source',default='cabin1-01')
    p.add_argument('--rate',type=int,default=40)
    p.add_argument('--reuse',action='store_true')
    p.add_argument('--scout',action='store_true')
    o=p.parse_args()
    geo=source(o.source.startswith('bed'),boarding=o.source.startswith(('boarding','transfer')))
    if not o.reuse:raster(o.source,o.rate,geo,o.tag)
    if o.scout:scout(o.tag,geo)
