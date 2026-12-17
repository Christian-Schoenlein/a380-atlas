"""Trace stationary, spatially varying radiance for curved cabin reflections.

Each capture is omnidirectional. It has colour and radial depth, and is
shared by every neighbouring surface irrespective of the visitor's eye.
"""
import argparse,json,math,os,struct,io,zlib,sys,time
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import maximum_filter
from PIL import Image
from cabin_light import rig,trace,work,source,catalog,data,meta
from cabin_pack import source_samples,rec709
from web_light import publish

def captures(key,spacing=1.48,detail=False):
    """Select open positions, including private spaces across bulkheads."""
    cfg,ix,v=source_samples(key)
    shape=tuple(cfg['size'][::-1])
    bounds=cfg['origin']
    usable=np.clip(v[:,18],0,1)*np.clip(v[:,19]*1.45,0,1)*np.clip(1.-v[:,3]*2.1,0,1)
    usable*=(v[:,:3].sum(axis=1)>.0005)
    pts=np.argwhere(usable>.67)[:,0]
    # Subsample uniformly in XYZ, retaining the best free-space cells at
    # every other step. This makes the search stable across bake quality.
    kr=np.stack(np.unravel_index(ix[pts],shape)[::-1],axis=1)
    mask=np.all(kr%2==0,axis=1)
    kr,pts=kr[mask],pts[mask]
    samples=np.asarray(bounds)+kr*cfg['step']
    tree=cKDTree(samples)
    positions=[]
    def place(p,r=.7,apart=.5):
        neighbours=tree.query_ball_point(p,r)
        if not len(neighbours):return
        d=samples[neighbours]-p
        dist=(d[:,0]**2+d[:,1]**2+d[:,2]**2*1.35)/r**2
        scores=dist+2.7*(1.-usable[pts[neighbours]])
        best=neighbours[np.argmin(scores)]
        a=samples[best]
        if positions and np.min(np.sum((np.asarray(positions)-a)**2,axis=1))<apart**2:return
        positions.append(a)
    for k in meta['stages'][cfg['scene']]['lights']:
        l=meta['lamps'][k]
        x,y,z=l['p']
        if l['type']=='AREA' and (k.startswith('WC ') or 'lavatory' in k.lower() or 'wash' in k.lower() or 'FD · ' in k or 'bunk' in k.lower()):
            place(np.array([x,y,z])-np.array(l['z'])*.50,.55,.49)
    for h in [9.18,6.45,3.84]:
        if h<7.8 and cfg['part']=='beds':continue
        for x in np.arange(2.35,57.90,spacing):
            for y in (0,-1.34,1.34,-2.62,2.62):
                place((x,y,h),.77,.84)
    if cfg['part']!='beds':
        for x in (2.96,3.68,4.82):
            for y in (0,-.8,.8):place((x,y,7.02),.5,.4)
        for z in (8.57,6.94,3.01,4.45):
            for x in (4.72,16.3,18.3,20.3,22.3):
                if z>5 and x>6:continue
                for y in (0,-1.08,1.08):place((x,y,z),.42,.51)
    if detail:
        # Ceiling coves, window reveals and gloss partitions are on the
        # far side of the bins from a probe at seated eye level. Give these
        # surfaces their own line of sight. Preserve every original probe.
        beds=cfg['part']=='beds'
        for z,stop in [(9.62,31.5 if beds else 55.8)]+([] if beds else [(6.99,55.8)]):
            for x in np.arange(10.3,stop,2.52):
                for y in (-1.18,1.18,-2.36,2.36):
                    place((x,y,z),.335,.435)
        for x in (2.12,2.69,3.54,4.35):
            if not beds:
                for y in (-.99,-.42,.42,.99):place((x,y,6.70),.26,.27)
        for x in (7.5,9.3,14.18,18.3,23.2,25.9,28.25):
            for y in (-2.47,-1.34,-.3,1.34,2.47):
                place((x,y,8.69),.49,.53)
        assert len(positions)<=759,len(positions)
    return np.array(positions,dtype='<f4')

def normalize(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-9)
def oct_direction(size):
    y,x=(np.indices((size,size),dtype='f')+.5)*(2./size)-1
    z=1.-abs(x)-abs(y)
    t=np.minimum(z,0.)
    return normalize(np.stack((x+np.sign(x)*t,y+np.sign(y)*t,z),axis=-1))

def oct_coords(v):
    u=v/np.maximum(np.abs(v).sum(-1,keepdims=True),1.e-9)
    xy=u[...,:2]
    return np.where(u[...,2:]<0.,(1.-np.abs(np.flip(xy,-1)))*np.where(xy<0.,-1.,1.),xy)*.5+.5

def trace_atlas(root,shots,points,size,spp,bounces,geometry,fixtures=True):
    # Derive the footprint of an octahedral texel directly from the
    # Jacobian. Corners are much smaller than the face centres.
    directions=oct_direction(size)
    footprint=1.55*np.sum(np.abs(directions),axis=-1)**1.5/size
    template=np.empty((len(points),size,size,8),dtype='<f4')
    template[...,:3]=points[:,None,None,:]
    template[...,3]=0
    template[...,4:7]=directions
    template[...,7]=footprint
    cfg=dict(centers=points.tolist(),size=size,samples=spp,depth=bounces)
    batches=[]
    for shot in shots:
        name=root+'-'+shot
        print(name,len(points),'probes',size,'pixels wide',spp,'paths per pixel',flush=True)
        rig(shot,template.reshape(-1,8),name,spp,bounces,0,kind=1,cap=40.,lights_in_reflections=float(fixtures))
        (work/(name+'.json')).write_text(json.dumps(dict(**cfg,scene=shot)))
        batches.append(name)
    trace(geometry,batches)

def raw_atlas(name):
    config=json.loads((work/(name+'.json')).read_text())
    size=config['size']
    points=np.array(config['centers'],dtype='f')
    samples=np.memmap(work/(name+'.samples'),mode='r',dtype='<f4').reshape(len(points),size,size,20)
    assert np.isfinite(samples).all()
    return config,points,samples

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',default='reflection')
    p.add_argument('--shots',default='01')
    p.add_argument('--source',default='cabin1-01')
    p.add_argument('--size',type=int,default=112)
    p.add_argument('--spp',type=int,default=32)
    p.add_argument('--depth',type=int,default=4)
    p.add_argument('--spacing',type=float,default=1.52)
    p.add_argument('--detail',action='store_true')
    p.add_argument('--indirect',action='store_true')
    o=p.parse_args()
    cfg=json.loads((work/(o.source+'.json')).read_text())
    geo=source(cfg['part']=='beds',boarding=cfg['scene']=='19')
    loc=captures(o.source,o.spacing,o.detail)
    trace_atlas(o.tag,o.shots.split(','),loc,o.size,o.spp,o.depth,geo,not o.indirect)
