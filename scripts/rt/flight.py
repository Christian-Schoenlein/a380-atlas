"""Shadowed disk lights for the flight deck.

Each light has its own finite surface. Trace first-hit distances over its
emitting hemisphere from several points on the disk, independent of the
viewer. The same geometry serves parked, in-flight and night lighting.
"""
import json,argparse,sys,zlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cabin_light import work,data,source,trace,rig,lamps
from web_light import publish

def sources(scene):
    rows=lamps(scene)
    return rows[(rows[:,0,0]<4.5)&(rows[:,0,3]==1)]

def build(size):
    lights=sources('01')
    # The wider wash lights are separate objects outside the flight deck.
    assert len(lights)==9
    for scene in ('19','24','25','27','46','47'):
        l=sources(scene)
        assert np.allclose(l[:,:4],lights[:,:4])
        if scene not in ('27','47'):assert np.allclose(l[:,4],lights[:,4])
    assert np.allclose(lights[:,1,3],lights[:,2,3])
    assert np.allclose(lights[:,5,3],1.)
    centers=lights[:,0,:3]
    diameter=lights[:,1,3:4]
    right=lights[:,1,:3]/diameter
    up=lights[:,2,:3]/diameter
    z=lights[:,3,:3]
    assert np.allclose(np.cross(right,up),z,atol=.00003)
    angle=np.arange(8)*np.pi/4.
    pattern=np.vstack([[0.,0.],.75*np.stack([np.cos(angle),np.sin(angle)],axis=1)])
    n=len(pattern)
    t=(np.arange(size,dtype='f')+.5)*(2./size)-1.
    x,y=np.meshgrid(t,t)
    r2=x*x+y*y
    i,j=np.where(r2<1.)
    r=r2[i,j,None]
    x,y=x[i,j,None],y[i,j,None]
    local=np.c_[x*2,y*2,1-r]/(1+r)
    pts=np.empty((len(lights),n,len(local),8),dtype='<f4')
    for k in range(len(lights)):
        axes=np.stack([right[k],up[k],z[k]])
        targets=centers[k]+(.5*diameter[k])*pattern@axes[:2]
        pts[k,:,:,:3]=targets[:,None]
        pts[k,:,:,4:7]=-(local@axes)
    pts[:,:,:,3]=pts[:,:,:,7]=0
    key='flightshade-'+str(size)
    f=work/(key+'.samples')
    if not f.exists():
        rig('01',pts.reshape(-1,8),key,1,0,0,kind=1)
        trace(source(),[key])
    depth=np.memmap(f,mode='r',dtype='<f4').reshape(len(lights),n,len(local),20)[...,4]
    assert np.isfinite(depth).all() and (depth>0.).all()
    # The shader reads unsigned linear distance. Horizontal prediction
    # preserves millimetre-scale edges without an extra texture channel.
    samples=np.zeros((len(lights),n,size,size),'<u2')
    samples[:,:,i,j]=np.clip(np.rint(depth*8192.),0,65535)
    delta=samples.copy()
    delta[:,:,:,1:]-=samples[:,:,:,:-1]
    bytes_=np.moveaxis(delta.view('B').reshape(-1,2),1,0).copy().tobytes()
    target=work/'Atlas'
    target.mkdir(exist_ok=True,parents=True)
    package=publish(target,'cabin-lamps',zlib.compress(bytes_,7))
    def energy(scene):
        return (sources(scene)[:,4,:3]/(np.pi*np.pi*(diameter*.5)**2)).round(6).tolist()
    package.update(size=size,center=np.hstack([centers,diameter*.5]).tolist(),
                   right=right.tolist(),up=up.tolist(),day=energy('01'),night=energy('27'))
    (data/'flight.json').write_text(json.dumps(package,indent=2))
    print('Flight deck',pts.size//8,'rays',package['bytes'],'bytes, radial depth quantiles',np.quantile(depth,[0,.1,.5,.9,1]))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--size',type=int,default=224)
    build(p.parse_args().size)
