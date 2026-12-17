"""Transcode local surface lighting into narrow ray columns.

Photos and cameras are deliberately absent. A zone is a 3 m station of one
deck. Geometry, normal and confidence are shared by all four skies. Each
lighting block only stores irradiance for the lit side of each surface.
"""
import json,argparse,time,zlib,sys
from pathlib import Path
import numpy as np
from surface_light import surface,work,data,fields
from web_light import publish
from cabin_light import catalog,lamps

def baked(tag,shot):
    f=surface/(tag+'-'+shot+'.hdr')
    m=json.loads((surface/(tag+'.json')).read_text()).get('channels',4)
    return np.memmap(f,mode='r',dtype='<f2').reshape(-1,m)

def asset(folder,key,parts):
    b=zlib.compress(b''.join(np.ascontiguousarray(p,'B').tobytes() for p in parts),5)
    name='cabin-detail-'+key
    publish(folder,name,b)
    return len(b)

def denoise(raw,rays,lengths,w,h,rate,passes,scale):
    import ctypes as c,subprocess
    src=Path('scripts/surface_filter.cpp')
    darwin=sys.platform=='darwin'
    lib=surface/('filter.dylib' if darwin else 'filter.so')
    if not lib.exists() or lib.stat().st_mtime<src.stat().st_mtime:
        shared=['clang++','-fblocks','-dynamiclib'] if darwin else ['g++','-fopenmp','-fPIC','-shared']
        subprocess.run([*shared,'-O3','-Wall','-std=c++20',str(src),'-o',str(lib)],check=True)
    f=c.CDLL(str(lib)).filterSurface
    out=np.empty((len(raw),3),dtype='f')
    a,b,d=np.ascontiguousarray(lengths,dtype='<u4'),np.ascontiguousarray(raw,dtype='f'),np.ascontiguousarray(rays,dtype='f')
    assert d.shape[1]==8
    addr=lambda t:t.ctypes.data_as(c.c_void_p)
    result=f(len(raw),w,h,len(lengths)//2,c.c_float(rate),addr(a),addr(b),addr(d),passes,c.c_float(scale),addr(out))
    assert result==0 and np.isfinite(out).all()
    return out

def colour_gain(pts,bounce,natural,calibrated=False):
    # The published Cycles rig clamps indirect paths. Compare the same
    # diffuse passes with and without that limit (scripts/light_passes.py).
    # In a closed, pale washroom this difference is large. Apply the
    # measured attenuation in its physical footprint only, preserving
    # direct lamp, window and sky energy and every other deck.
    correction=np.full(len(pts),.9 if calibrated else .95,dtype='f')
    p=pts[:,:3]+pts[:,4:7]*.018
    lo=p.min(0);hi=p.max(0)
    if calibrated and lo[0]<5.4 and hi[0]>4.46:
        # Pale, enclosed crew accommodation around the cockpit corridor.
        # The long glossy paths in the calibrated integrator are subject
        # to the same indirect clamp as the light washroom interiors.
        x,y,z=p.T
        berth=((y>.455)&(z>5.9)&(z<7.923))|((y>-.95)&(y<1.17)&(z>7.96)&(z<8.78))
        compartment=(x>4.46)&(x<5.4)
        # The ceiling strips and a nearby downlight dominate the crown.
        # Preserve their direct paths. The two rooms scatter differently
        # on the portion of the path that has already bounced.
        correction[compartment&berth]=.796
        correction[compartment&berth&(z>7.96)]=.844
        # The port room shares the corridor but uses its own compact
        # vanity rather than a standard passenger floor-pan component.
        correction[compartment&(y<-.455)&(z>5.9)&(z<7.923)]=.66
    for idx in catalog['scenes']['01']['items']:
        obj=catalog['items'][idx]
        props=obj.get('props',{})
        if props.get('component')!='Floor pan' or not props.get('lavatory'):continue
        xf=np.asarray(obj['matrix'],dtype='f').reshape(4,4).T
        a,b=np.array(catalog['meshes'][obj['mesh']]['b'],'f').reshape(2,3)
        b[2]=2.24
        half=np.abs(xf[:3,:3])@(.5*(b-a))
        center=xf[:3,:3]@(.5*(b+a))+xf[:3,3]
        if (hi<center-half).any() or (lo>center+half).any():continue
        m=np.all(np.abs(p-center)<half,axis=1)
        first=props.get('layout')=='First'
        correction[m]=(.62 if first else .33) if calibrated else (.665 if first else .43)
    return natural+np.maximum(0.,bounce-natural)*correction[:,None]

def fixtures(shot):
    f=lamps(shot)
    # First coordinates have absolute millimetre precision. The other
    # three texels contain two edge vectors and normalized light color.
    d=np.zeros((len(f),4,4),'f')
    assert len(f)<=255
    d[:,0,:3]=(f[:,0,:3]+[0.,5.,0.])*1024
    d[:,0,3]=f[:,0,3]
    scale=np.where(f[:,0,3]==1.,np.sqrt(np.pi)*.25,.5)
    d[:,1,:3]=32768+8192.*f[:,1,:3]*scale[:,None]
    d[:,2,:3]=32768+8192.*f[:,2,:3]*scale[:,None]
    d[:,1,3]=f[:,3,3]*8192.
    rgb=f[:,4,:3]
    lum=np.maximum(.00001,rgb@[.2126,.7152,.0722])
    d[:,3,:3]=rgb*8192./lum[:,None]
    area=4*scale**2*f[:,1,3]*f[:,2,3]
    area=np.maximum(area,np.pi*f[:,3,3]**2)
    d[:,3,3]=np.log2(1+lum/np.maximum(np.pi*area,.0001))*2048
    return np.clip(np.rint(d),0,65535).astype('<u2').ravel().tolist()

def pack(o):
    target=Path(o.folder)
    target.mkdir(parents=True,exist_ok=True)
    src=surface/o.tag
    spec=json.loads(src.with_suffix('.json').read_text())
    indices=np.fromfile(src.with_suffix('.idx'),dtype='<i4')
    assert len(indices)==spec['n']
    cfg,raw,access=fields(spec['field'])
    beds=cfg['config'].startswith('bed')
    boarding=cfg['config'].startswith(('transfer','boarding'))
    day='19' if boarding else '46' if beds else '01'
    name='portal' if boarding else 'bed' if beds else 'upright'
    daylight=baked(o.tag,day)
    skies={shot:baked(o.tag,shot) for shot in o.shots.split(',')}
    assert len(indices)==len(daylight) and all(len(indices)==len(f) for f in skies.values())
    rate=cfg['rate']
    assert rate%5==0
    h=rate*3+2
    w=round(7.2*rate)
    dims=np.array([h,w,h],'i')
    X,Y,Z=cfg['dims']
    baseY=Y*Z
    baseZ=baseY+X*Z
    table=int(h*w*2+h*h)
    zstarts=[2.15,5,7.8]
    layout=dict(schema=2,rate=rate,cols=table,sz=dims.tolist(),starts=zstarts)
    path=data/o.registry
    registry=json.loads(path.read_text()) if path.is_file() else {}
    config=registry.setdefault(name,{})
    if config.get('geometry')!=layout:config.clear()
    config.update(geometry=layout)
    for shot in skies:
        key='bed'+shot if beds and shot in ('24','25') else shot
        config.setdefault('lights',{})[key]=fixtures(shot)
    zones=([int(k) for k in o.zones.split(',')] if o.zones else spec['zones'] or list(range(60)))
    xb=raw[indices,0]
    zb=raw[indices,2]
    allBytes=0
    for zone in zones:
        s=zone%20;deck=zone//20
        origin=np.array([s*3-1/rate,-3.6,zstarts[deck]-1/rate],dtype='f')
        pad=1/rate+.002
        keep=(xb>s*3-pad)&(xb<(s+1)*3+pad)&(zb>zstarts[deck]-pad)&(zb<([5,7.8,10.8][deck]+pad))
        at=np.flatnonzero(keep)
        n=len(at)
        if not n:continue
        # A low threshold clips structurally inaccessible cavities. Don't
        # delete deep shadows just because the ceiling is dim.
        dayValues=daylight[at].astype('f')
        lit=(dayValues[:,1]>.000021)&(dayValues[:,3]<.45)
        if lit.sum()<500:continue
        at=at[lit]
        ii=indices[at]
        pts=raw[ii]
        hit=pts[:,:3]-pts[:,4:7]*.00084
        side=pts[:,3]
        d=(side>=baseY).astype('i')+(side>=baseZ)
        u=(d+1)%3
        v=(d+2)%3
        p=hit-origin
        row=np.arange(len(at))
        grid=np.rint(p*rate-.5).astype('i')
        i=grid[row,u]
        j=grid[row,v]
        depth=np.rint(p[row,d]*8192).astype('i')
        valid=(i>=0)&(i<dims[u])&(j>=0)&(j<dims[v])&(depth>0)&(depth<65535)
        nrm=pts[:,4:7]
        plus=(nrm[row,d]>0)
        index=np.array([0,h*w,h*w+h*h],'i')[d]+i+dims[u]*j
        column=index*2+plus
        order=np.flatnonzero(valid)
        # The raster already provides sorted depths, except where precision
        # changes near a tangent. Stable column sorting preserves this order.
        order=order[np.argsort((column[order].astype('i8')<<16)+depth[order],kind='stable')]
        lengths=np.bincount(column[order],minlength=table*2)
        assert lengths.max()<256 and len(lengths)==table*2
        k=len(order)
        hkey=name+'-'+str(zone)
        res=config.setdefault(str(zone),{})
        res['count']=k
        res['max']=int(lengths.max())
        normal=np.clip(np.rint(nrm*147+128),0,255).astype('B')
        # Low-pass confidence on the back of drawn sheets and apertures.
        validRays=access[ii].astype('f')
        weight=np.minimum(1.,.50+validRays[:,0]*.072+validRays[:,3]*.1)
        weight*=np.clip((.46-dayValues[lit,3])*5.0,0,1)
        value=depth[order]
        res['geom']=asset(target,hkey,[lengths[::2],lengths[1::2],value,value>>8,normal[row,u][order],normal[row,v][order],np.rint(weight[order]*31)])
        size=res['geom']
        for shot,source in skies.items():
            samples=source[at[order]].astype('f')
            assert samples.shape[-1]==16
            direct=samples[:,4:7]
            nearby=pts[order]
            samples[:,:3]=direct+colour_gain(nearby,samples[:,:3]-direct,np.minimum(samples[:,12:15],samples[:,:3]-direct),spec.get('transport')=='calibrated')
            if o.passes>0:
                rays=denoise(nearby,samples[:,:8],lengths,w,h,rate,o.passes,o.noise)
            else:rays=samples[:,:3]
            log=np.clip(np.rint(np.log2(1+rays*2048)*(255./14.)),0,255).astype('B')
            key='bed'+shot if beds and shot in ('24','25') else shot
            labels=samples[:,[8,10]].astype('B')
            power=np.clip(np.rint(np.log2(1+samples[:,[9,11]]*4096)*(255./17.)),0,255).astype('B')
            labels[power==0]=0
            res[key]=asset(target,key+'-'+str(zone),[*log.T,labels[:,0],power[:,0],labels[:,1],power[:,1]])
            size+=res[key]
        allBytes+=size
        print('%s %02d   %d/%d contacts, %.2f MiB encoded, max depth %d'%(name,zone,k,n,size/1048576,res['max']),flush=True)
    path.write_text(json.dumps(registry,indent=2))
    print(o.tag,'total %.2f MiB'%(allBytes/1048576),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',required=True)
    p.add_argument('--folder',default=str(work/'Atlas'),help='Keep optical trials separate from the current assets')
    p.add_argument('--shots',default='01')
    p.add_argument('--registry',default='surface.json',help='Use a separate bank manifest for concurrent packaging')
    p.add_argument('--zones',default='')
    p.add_argument('--passes',type=int,default=3)
    p.add_argument('--noise',type=float,default=1.)
    pack(p.parse_args())
