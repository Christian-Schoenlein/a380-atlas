"""Directional specular transport at the airfield.

Measure the incident light through the concrete's GGX lobe from many outgoing
directions. The sunlight and the surface texture stay live. The response on
the five concrete finishes is measured with chips.py -- --pavement.
"""
import argparse,json,os,zlib
from pathlib import Path
import cv2,numpy as np
import studies as st
import worklight as service
from web_light import publish

def lattice(side,azimuths):
    # Concentrate rows near the wheels. Keep full coverage beyond both tips.
    q=(np.arange(side,dtype='f')+.5)/side-.5
    x,y=np.meshgrid(36+96*q,9*np.sinh(2*np.arcsinh(48/9)*q))
    points=np.zeros((side*side,8),'<f4')
    points[:,0]=x.ravel()
    points[:,1]=y.ravel()
    points[:,2]=.0012
    points[:,3]=.04*(1.-.077)+.225*.077
    points[:,7]=.67**2
    # More rings at grazing angles, where the sky meets the airframe.
    angles=[]
    for z in (.0125,.1111111111,.4444444444,.8191520443,1.):
        a=np.arange(azimuths if z<1 else 1)*(2*np.pi/azimuths)
        r=np.sqrt(1-z*z)
        angles.extend(zip(r*np.cos(a),r*np.sin(a),[z]*len(a)))
    return points,np.array(angles,'<f4')

def trace(folder,shot,opt):
    points,views=lattice(opt.side,opt.azimuths)
    geo=st.geometry(shot)[0]
    scene=service.lighting(None,shot,folder)
    assert scene[0][-1,0]==len(scene[1])==2
    prefix=f'g{opt.side}-{opt.azimuths}-{opt.samples}-{opt.bounces}-{opt.direct}'
    dest=folder/(prefix+'.npy')
    if dest.exists() and not opt.fresh:return np.load(dest,mmap_mode='r')
    jobs=[]
    width=opt.side**2
    missing=[]
    for i,view in enumerate(views):
        p=folder/f'{prefix}-{i}'
        jobs.append(str(p.relative_to(st.work)))
        snapshot=p.with_suffix('.samples')
        if not opt.fresh and snapshot.is_file() and snapshot.stat().st_size==80*width:continue
        missing.append(jobs[-1])
        points[:,4:7]=view
        with p.with_suffix('.rig').open('wb') as f:
            np.array([width,2,1,24,opt.samples,opt.bounces,opt.direct,8],'<u4').tofile(f)
            for arr in (*scene,points):arr.tofile(f)
    print('Integrating',len(missing),'outgoing directions over',width,'locations',flush=True)
    if missing:st.source.trace(geo,missing)
    result=np.empty((width,len(jobs),3),'f')
    for i,key in enumerate(jobs):
        src=(st.work/key).with_suffix('.samples')
        value=np.fromfile(src,'<f4').reshape(width,20)
        normalizer=value[:,7:8]
        assert np.isfinite(value).all() and (normalizer>.01).all() and (normalizer<.5).all()
        # The white-light integral removes the sampled BRDF. Apply the
        # material's real angle-dependent Cycles throughput at display time.
        radiance=(value[:,:3]+value[:,8:11])/normalizer
        # The lobe is broad. Average nearby samples of open pavement,
        # using a range kernel to preserve the lip of a tyre contact.
        tile=np.sqrt(np.maximum(radiance,0.)).reshape(opt.side,opt.side,3)
        smooth=cv2.bilateralFilter(tile,5,.155,1.)
        result[:,i]=smooth.reshape(-1,3)**2
    tmp=dest.with_suffix('.partial.npy')
    np.save(tmp,result)
    tmp.replace(dest)
    for key in jobs:
        (st.work/key).with_suffix('.samples').unlink()
        (st.work/key).with_suffix('.rig').unlink()
    return result

def standards():
    import OpenEXR
    source=Path('build/rt-chips/pavement.exr')
    channels={k.split('.',1)[1]:c.pixels for p in OpenEXR.File(str(source)).parts for k,c in p.channels.items()}
    y,x=5,80
    assert np.max(abs(channels['Material Index.X'][1::3,2::5]-np.arange(1,y+1)[:,None]))<1.e-6
    # At 2048 paths, accumulation of the constant FP32 normals has about
    # 2e-5 roundoff. Check well below one percent of an incidence interval.
    assert np.max(abs(channels['Normal.Z'][1::3,2::5]-(np.arange(x)+.5)/x))<.0025/x
    def panel(key):
        field=channels[key+' Color']
        apply=lambda a:a.reshape(y,3,x,5,3)[:,1,:,1:4].mean(2)
        energy=apply(field*(channels[key+' Direct']+channels[key+' Indirect']))
        assert np.abs(energy-apply(field)).mean()<.007
        return apply(field)
    return np.concatenate([panel('Glossy'),panel('Diffuse')[:,:,:1],panel('Diffuse')[:,:,2:3]],2)

def pack(shot,opt,values):
    # All directions at a given location see the same surrounding geometry.
    # Fit the square root of the RGB response across the full angular grid.
    # A twelve-channel factorization replaces dozens of RGB textures.
    width=opt.side**2
    angles=values.shape[1]
    v=values.reshape(width,-1)
    rng=np.random.default_rng(380)
    train=np.sqrt(v[rng.choice(width,min(70000,width),replace=False)]).astype('d')
    centre=train.mean(0)
    deviations=train-centre
    eig,basis=np.linalg.eigh(deviations.T@deviations)
    basis=basis[:,-11:][:,::-1].astype('f')
    print(shot,'angular variance retained',np.sum(eig[-11:])/eig.sum(),flush=True)
    coef=np.empty((width,11),'f')
    for i in range(0,width,32768):
        end=i+32768
        coef[i:end]=(np.sqrt(v[i:end])-centre.astype('f'))@basis
    lo,hi=np.quantile(coef,[.00001,.99999],axis=0)
    amp=np.maximum(hi-lo,1.e-6)
    pixels=np.empty((width,12),np.uint8)
    pixels[:,:11]=np.uint8(np.rint(np.clip((coef-lo)/amp,0.,1.)*255))
    pixels[:,11]=255
    weights=np.column_stack([basis*amp,centre+basis@lo]).astype('<f2')
    probe=pixels[::11].astype('f')/255
    reference=v[::11]
    estimate=(probe@weights.astype('f').T).clip(0)**2
    err=abs(estimate-reference)
    print(shot,'RGB linear reconstruction MAE',err.mean(),'p99',np.quantile(err,.99),flush=True)
    z=opt.azimuths
    # Basis texture array layers (RGB x three RGBA coefficient vectors)
    grid=weights.reshape(angles,3,3,4)
    grid=np.concatenate([grid[:-1],grid[-1:].repeat(z,axis=0)],0)
    grid=grid.reshape(5,z,3,3,4).transpose(2,3,0,1,4).copy()
    panel=standards()
    lookup=np.zeros((2,5,80,4),'<f2')
    lookup[0]=panel[:,:,:4]
    lookup[1,:,:,0]=panel[:,:,4]
    encoded=pixels.reshape(opt.side,opt.side,3,4).transpose(2,0,1,3).copy()
    encoded[:,:,1:]-=encoded[:,:,:-1]
    raw=np.array([opt.side,z],'<u4').tobytes()+lookup.tobytes()+grid.tobytes()+encoded.tobytes()
    dest=Path(opt.folder)
    dest.mkdir(exist_ok=True,parents=True)
    name='apron-gloss'+('' if shot=='01' else '-'+shot)
    receipt=publish(dest,name,zlib.compress(raw,8))
    receipt.update(side=opt.side,azimuths=opt.azimuths,levels=5,angles=angles,samples=opt.samples,
        bounces=opt.bounces,direct=opt.direct,error=float(err.mean()))
    print(name,receipt,flush=True)
    return receipt

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--shots',default='01,19,22,48')
    args.add_argument('--side',type=int,default=896)
    args.add_argument('--azimuths',type=int,default=16)
    args.add_argument('--samples',type=int,default=768)
    args.add_argument('--direct',type=int,default=160)
    args.add_argument('--bounces',type=int,default=4)
    args.add_argument('--folder',default='build/apron-light/Atlas')
    args.add_argument('--registry',default='pavement.json')
    args.add_argument('--fresh',action='store_true')
    opt=args.parse_args()
    assert 32<=opt.side<=1024 and 4<=opt.azimuths<=64 and opt.samples>=64
    os.environ['A380_LIGHT_TRANSPORT']='study'
    reports={}
    for id in opt.shots.split(','):
        assert id in ('01','19','22','48')
        dest=st.work/'pavement'/id
        dest.mkdir(exist_ok=True,parents=True)
        measured=trace(dest,id,opt)
        reports[id]=pack(id,opt,measured)
        del measured
        (st.source.data/opt.registry).write_text(json.dumps(reports,indent=2)+'\n')
