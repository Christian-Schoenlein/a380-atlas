"""Trace light emerging from each oval passenger window.

Fit the actual curved laminate, then record radiance at two spatial and two
directional coordinates. No camera, screenshot or photographic input. This
retains a view through both decks when distant interior meshes unload.
"""
from pathlib import Path
import argparse, io, json, math, sys
import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cabin_light as source
from web_light import publish


def sections(geometry):
    # Passenger glass is transparent finish 12, remapped to transport id
    # 17 by the grouped airframe mesh export. The adjacent id is the cockpit.
    data=np.memmap(geometry,dtype='u1',mode='r')
    _,_,meshes,count=map(int,data[:16].view('<u4'))
    materials=data[-count*64:].view('<f4').reshape(-1,16)
    assert .7<materials[17,14]<.8
    offset=16
    for _ in range(meshes):
        n,j=map(int,data[offset:offset+8].view('<u4'))
        offset+=8
        points=data[offset:offset+24*n].view('<f4').reshape(-1,6)
        offset+=24*n+4*j
        if n>14000:continue
        found=points[:,3].view('<i4')==17
        if not found.any():continue
        p=points[found,:3].astype(float)
        # Exclude moved exit panels. Their glazing travels with the door.
        if len(p)<1000:continue
        p=p[p[:,0].argsort()]
        groups=np.flatnonzero(np.diff(p[:,0])>.2)+1
        for part in np.split(p,groups):
            assert len(part)>=150
            yield part


def normalize(a):
    return a/np.linalg.norm(a,axis=-1,keepdims=True)


def frame(points,width,height,side):
    middle=.5*(points.min(0)+points.max(0))
    x,y,z=(points-middle).T
    # The patch curvature is such that a tangent plane alone misses the
    # edge of the upper deck glass. A quadric fits it to submillimetres.
    def quad(a,b):
        return np.stack((np.ones_like(a),a,b,a*a,b*b,a*b),axis=-1)
    fit=quad(x,z)
    co=np.linalg.lstsq(fit,y,rcond=None)[0]
    assert np.abs(fit@co-y).max()<.00115
    s=math.copysign(1.,middle[1])
    normal=normalize(np.array([co[1],-1.,co[2]]))*s
    along=normalize(np.array([1.,co[1],0.]))
    up=np.cross(normal,along)*s
    # Keep sites in the rounded corners just inside the perimeter.
    hull=ConvexHull(np.stack([x,z],axis=1)).equations
    dx,dz=np.meshgrid(np.linspace(x.min(),x.max(),width),np.linspace(z.min(),z.max(),height))
    offset=np.stack([dx,dz],axis=-1)
    clip=np.maximum(1.,(offset@(hull[:,:2].T/-hull[:,2])).max(axis=-1))
    u,v=np.moveaxis(.987*offset/clip[...,None],-1,0)
    surface=np.stack([u,quad(u,v)@co,v],axis=-1)+middle+normal*.002
    # Rotate the upper half of the unit octahedron to a square. The viewer
    # applies the inverse transform to the current eye at each fragment.
    b,a=(np.indices((side,side),dtype='f')+.5)/side-.5
    h=a+b
    k=a-b
    d=along*h[...,None]+up*k[...,None]+normal*(1.-abs(h)-abs(k))[...,None]
    spread=.53*np.linalg.norm(d,axis=-1)**-1.5/side
    samples=np.empty((height,width,side,side,8),'<f4')
    samples[...,:3]=surface[:,:,None,None,:]
    samples[...,3]=0.
    samples[...,4:7]=normalize(d)
    samples[...,7]=spread
    meta=[middle[0],middle[2],1./np.ptp(x),1./np.ptp(z),co[1],co[2],s]
    return np.round(meta,7).tolist(),samples


def rig(key,sites,name,spp,depth):
    if key!='02':
        source.rig(key,sites,name,spp,depth,0,kind=1,cap=28.,lights_in_reflections=1.)
        return
    from studies import setup
    config,lights,cells,sky=setup(key)
    config[6]=[28,1,0,0]
    with (source.work/(name+'.rig')).open('wb') as f:
        np.array([len(sites),len(lights),len(cells),24,spp,depth,0,1],'<u4').tofile(f)
        for a in (config,lights,cells,sky,sites):a.tofile(f)


def reduce_field(rgb,low):
    # Filter each of the four physical axes separately. A conventional
    # mipmap here leaks energy across unrelated panes and directions.
    result=rgb
    for axis,target in enumerate(low):
        step=result.shape[axis]/target
        old=np.arange(result.shape[axis])
        a=np.arange(target)[:,None]*step
        weights=np.clip(np.minimum(old+1,a+step)-np.maximum(old,a),0,1)/step
        result=np.moveaxis(np.tensordot(weights.astype('f'),result,axes=(1,axis)),0,axis)
    return result


def encode(path,n,nx,nz,side,quality,mobile=False):
    raw=np.memmap(path,mode='r',dtype='<f4').reshape(n,nz,nx,side,side,20)
    if mobile:nx,nz,side=7,10,16
    # Adjacent texels are adjacent directions on the interior hemisphere.
    # Choose the most compact tile grid that fits the WebGL texture limit.
    w,h=side*nx,side*nz
    cols=min(range(1,1+4096//w),key=lambda c:max(c*w,math.ceil(n/c)*h))
    rows=math.ceil(n/cols)
    assert max(rows*h,cols*w)<=4096
    encoded=np.zeros((rows*h,cols*w,3),'u1')
    for i,a in enumerate(raw):
        rgb=a[...,:3]
        assert np.isfinite(rgb).all() and rgb.min()>-.0001
        # Filtering in log radiance keeps the shape of bright lamps.
        code=17.*np.log2(1.+1024.*rgb)
        if mobile:code=reduce_field(code,(nz,nx,side,side))
        y,x=divmod(i,cols)
        encoded[y*h:(y+1)*h,x*w:(x+1)*w]=np.clip(.5+code.transpose(0,2,1,3,4).reshape(h,w,3),0,255)
    buffer=io.BytesIO()
    Image.fromarray(encoded).save(buffer,format='WEBP',method=4,quality=quality)
    return dict(cols=cols,w=cols*w,h=rows*h,nx=nx,nz=nz,side=side),buffer.getvalue()


def bake(opt):
    geo=source.work/(opt.part+'.geo')
    nx,nz,d=opt.horizontal,opt.vertical,opt.directions
    pieces=list(sections(geo))
    assert len(pieces)==202,len(pieces)
    sites=np.empty((len(pieces),nz,nx,d,d,8),'<f4')
    panes=[]
    for i,p in enumerate(pieces):
        info,sites[i]=frame(p,nx,nz,d)
        panes.append(info)
    print(len(panes),'panes,',sites.size//8,'directional samples per sky',flush=True)
    opt.folder.mkdir(exist_ok=True,parents=True)
    catalog=dict(panes=panes,nx=nx,nz=nz,side=d,spp=opt.samples,depth=opt.depth,fields={})
    keys=opt.shots.split(',')
    work=[opt.tag+'-'+k for k in keys]
    if not opt.repack:
        for i,k in enumerate(keys):
            rig(k,sites.reshape(-1,8),work[i],opt.samples,opt.depth)
        source.trace(geo,work)
    for k,name in zip(keys,work):
        for mobile in [False,True]:
            item,blob=encode(source.work/(name+'.samples'),len(panes),nx,nz,d,opt.quality,mobile)
            field=k+'-small' if mobile else k
            item.update(publish(opt.folder,'cabin-pane-'+field,blob))
            catalog['fields'][field]=item
            print(field,item,flush=True)
    (source.data/(opt.tag+'.json')).write_text(json.dumps(catalog))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--shots',default='01,02,24,25,27')
    p.add_argument('--part',default='cabin',choices=['cabin','boarding','beds'])
    p.add_argument('--horizontal',type=int,default=10)
    p.add_argument('--vertical',type=int,default=14)
    p.add_argument('--directions',type=int,default=22)
    p.add_argument('--samples',type=int,default=640)
    p.add_argument('--depth',type=int,default=6)
    p.add_argument('--tag',default='panes')
    p.add_argument('--quality',type=int,default=98)
    p.add_argument('--folder',type=Path,default=source.work/'Atlas')
    p.add_argument('--repack',action='store_true')
    bake(p.parse_args())
