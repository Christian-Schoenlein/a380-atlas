"""Calibrate scattered light with the same Cycles responses as the viewer.

A finish can occur several times with different artwork and night emission.
Join by its physical inputs. Never assume a palette index equals a material ID.
"""
import base64,zlib,json,os
from pathlib import Path
import numpy as np

def smith(rough,cosine,samples=4096):
    """Integrate the single-scattering microfacet model for F0=0 and F0=1.

    Use the spherical-cap visible normal sampler in scattering.glsl. Form
    the two integrals once for each roughness, not at each flight surface.
    """
    u=(np.arange(samples)+.5)/samples
    phi=np.arange(samples)*(2*np.pi*.6180339887498949)
    alpha=max(.0025,float(rough)**2)
    nv=cosine[:,None]
    x=alpha*np.sqrt(1-nv*nv)
    rootV=np.hypot(nv,x)
    vx,vz=x/rootV,nv/rootV
    z=1-u*(1+vz)
    r=np.sqrt(1-z*z)
    hx=alpha*(r*np.cos(phi)+vx)
    hy=alpha*r*np.sin(phi)
    hz=z+vz
    length=np.sqrt(hx*hx+hy*hy+hz*hz)
    vh=(np.sqrt(1-nv*nv)*hx+nv*hz)/length
    nl=np.maximum(0.,2*hz/length*vh-nv)
    rootL=np.sqrt(nl*nl*(1-alpha*alpha)+alpha*alpha)
    g=nl*(nv+rootV)/(nl*rootV+nv*rootL)
    return np.stack(((g*(1-vh)**5).mean(1),g.mean(1)),axis=1)

def read_response(file):
    data=json.loads(file.read_text())
    w,n=data['width'],data['count']
    assert w==80
    codes=np.frombuffer(zlib.decompress(base64.b64decode(data['data'])),'B')
    values=codes.reshape(10,n,w).transpose(1,2,0).copy().view('<u2')
    return values.cumsum(axis=1,dtype='<u2')/65535.

def prepare(geometry):
    dest=Path(str(geometry)+'.bsdf')
    root=Path('build/photometry')
    coatings=root/'coatings.json'
    swatches=root/'response.json'
    table=Path('build/web/manifest.json')
    if dest.exists() and all(dest.stat().st_mtime_ns>p.stat().st_mtime_ns
            for p in (geometry,table,coatings,swatches,Path(__file__))):return
    f=np.array(json.loads(table.read_text())['finishes'],'<f4')
    row=np.array(json.loads(coatings.read_bytes())['rows'],'<f4')
    readings=read_response(swatches)
    with geometry.open('rb') as src:
        n=int(np.fromfile(src,'<u4',4)[-1])
        src.seek(-64*n,2)
        palette=np.fromfile(src,'<f4').reshape(n,16)
    match=(palette[:,None,[0,1,2,3,7]]==f[None,:,[0,1,2,4,5]]).all(2)
    assert match.any(1).all()
    for i in np.flatnonzero(match.sum(1)>1):
        assert np.ptp(readings[match[i]],axis=0).max()==0.
    ids=match.argmax(axis=1)
    width=readings.shape[1]
    result=np.zeros((n,1+width*2,4),'<f4')
    a=row[ids]
    x=np.clip((.5-a[:,11])/np.maximum(1.e-6,a[:,15]-a[:,11]),0.,1.)
    dye=a[:,8:11]+(a[:,12:15]-a[:,8:11])*x[:,None]
    result[:,0,:3]=np.where(((a[:,4]>0)&(a[:,15]>a[:,11]))[:,None],dye,1.)
    result[:,0,3]=a[:,3]
    result[:,1::2]=readings[ids,:,:4]
    result[:,2::2,0]=readings[ids,:,4]
    unique,index=np.unique(palette[:,3],return_inverse=True)
    t=(np.arange(width)+.5)/width
    result[:,2::2,1:3]=np.stack([smith(r,t) for r in unique])[index]
    assert np.isfinite(result).all() and (result[:,2::2,2]>.01).all()
    tmp=dest.with_suffix('.bsdf.'+str(os.getpid()))
    result.tofile(tmp)
    tmp.replace(dest)
    print('Calibrated',n,'surface entries at',width,'incidences',flush=True)
