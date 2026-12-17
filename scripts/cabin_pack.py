"""Pack the light field into a volume with hardware trilinear filtering."""
import argparse,sys,time,json,zlib,os,math
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter,uniform_filter,maximum_filter,median_filter
from cabin_light import work,data,grid
from web_light import publish
rec709=np.array([.2126,.7152,.0722],dtype='f')
def source_samples(key):
    cfg=json.loads((work/(key+'.json')).read_text())
    layout,sites=grid(cfg['part'],cfg['step'])
    values=np.memmap(work/(key+'.samples'),mode='r',dtype='<f4').reshape(-1,20)
    assert layout['size']==cfg['size']
    if len(sites)!=len(values):
        # Accept the previous sparse grid only with an exact fill of every
        # site added at the flight crew bunk. New bakes include it directly.
        old=np.memmap(work/(key+'.rig'),mode='r',dtype='<f4')[-8*len(values):].reshape(-1,8)
        missing=np.flatnonzero(~np.isin(sites[:,3],old[:,3]))
        assert len(values)+len(missing)==len(sites)
        assert np.all((sites[missing,0]>4.3)&(sites[missing,0]<5.8))
        extra=np.fromfile(work/(key+'-crown.samples'),'<f4').reshape(-1,20)
        assert len(extra)==len(missing)
        values=np.concatenate((values,extra))
        ids=np.concatenate((old[:,3],sites[missing,3])).astype('i')
    else:
        ids=sites[:,3].astype('i')
    assert np.isfinite(values).all()
    return cfg,ids,values

def smooth(a,sig):
    return gaussian_filter(a,sig,mode='nearest',truncate=2.7)

def encode(key,spread,save_as=None):
    cfg,ix,v=source_samples(key)
    shape=tuple(cfg['size'][::-1])
    scene=cfg['scene']
    print(key,len(ix),cfg['size'],flush=True)
    def dense(a):
        dst=np.zeros(shape,dtype='f')
        dst.reshape(-1)[ix]=a
        return dst
    # Reject sky-exposed cells beyond the shell and sealed voids within
    # cushions, cabinets and the ceiling. Probe confidence survives packing.
    sky,space,inside=[dense(v[:,i]) for i in [3,18,19]]
    luma=dense(v[:,:3]@rec709)
    left=(1.-np.clip((sky-.20)*3.9,0,1))
    hits=np.clip((inside-.19)*2.8,0,1)
    confidence=left*hits*np.clip((space-.018)*5.5,0,1)
    confidence*=np.clip((luma-.000025)*5500,0,1)
    # Robustly temper isolated near-emitters and single-path outliers.
    nearby=uniform_filter(luma*confidence,3)/np.maximum(.001,uniform_filter(confidence,3))
    cap=nearby*3.1+(.011 if scene in ('27','47') else .04)
    ratio=np.minimum(1,cap/np.maximum(luma,.0001))
    base=confidence*ratio
    weight=smooth(confidence,spread)
    vis=np.clip(weight*4.,0,1)
    total=smooth(luma*base,spread)
    invL=1./np.maximum(total,.00035)
    invW=1./np.maximum(weight,.014)
    out=np.zeros((12,*shape),'u1')
    valid=vis>.015
    for ch in range(3):
        radiance=smooth(dense(v[:,ch])*base,spread)*invW
        gain=np.log2(1+radiance*1024)/12
        out[ch]=np.clip(gain*vis*255+.5,0,255).astype('B')
    for j in range(3):
        c=4*j+4
        term=dense(v[:,c:c+3]@rec709)
        m=smooth(term*base,spread)*invL
        out[j+3]=np.clip(np.rint(m*vis*36)*1.75+128,1,255).astype('B')
    for ch,k in enumerate([7,11,15,16,17]):
        coeff=smooth(dense(v[:,k])*base,spread)*invL
        scale=2 if ch<3 else 1 if ch==3 else .66
        out[ch+6]=np.clip(np.rint(coeff*vis*(32/scale))*3.96875+128,1,255).astype('B')
    out[11]=np.uint8(np.rint(vis*63)*255/63+.5)
    out[:3,~valid]=0;out[3:11,~valid]=128;out[11,~valid]=0
    packed=zlib.compress(out.tobytes(),4)
    name=save_as or (('bed'+scene) if cfg['part']=='beds' and scene in ('24','25') else scene)
    folder=work/'Atlas';folder.mkdir(exist_ok=True,parents=True)
    info=publish(folder,'cabin-'+name,packed)
    info.update(origin=cfg['origin'],size=cfg['size'],step=cfg['step'],channels=12)
    path=data/'volumes.json'
    registry=json.loads(path.read_text()) if path.exists() else {}
    registry[name]=info
    path.write_text(json.dumps(registry,indent=2))
    print('%s %d valid, %.2f MiB compressed'%(name,valid.sum(),len(packed)/1048576),flush=True)
    return info
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('keys',nargs='+')
    p.add_argument('--smooth',type=float,default=.70)
    args=p.parse_args()
    for k in args.keys:encode(k,args.smooth)
