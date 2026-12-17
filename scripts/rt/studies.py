"""Directional surface lighting for mechanical assemblies in the A380 viewer.

Keep the broad SH field for surfaces in motion or seen from behind. Each
static study refines that field from the same world, sources and geometry.
All directions and positions are aircraft-local, independent of the lens.
"""
from pathlib import Path
import argparse,sys,os,json,subprocess,zlib
import cv2
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cabin_light as source
from web_light import publish

work=source.work
out=work/'studies'
batch=1250000

def geometry(key):
    if key=='02':
        # The two light stages use the very same aircraft arrangement.
        # Only the floor and sources change.
        assert set(source.catalog['scenes']['02']['items'])==set(source.catalog['scenes']['01']['items'])
        key='01'
    name=work/('study-'+key)
    geo=name.with_suffix('.geo')
    if not geo.exists() or not name.with_suffix('.bounds').exists():
        subprocess.run(['node','viewer/cabin-geometry.mjs','--study='+key],check=True)
    lo,hi=np.array(json.loads(name.with_suffix('.bounds').read_text()))
    return geo,lo,hi

def raster(geo,raw,start,dims,rate,indexed=False):
    exe=work/'study-raster'
    src=Path('scripts/cabin_surface.cpp')
    if not exe.exists() or exe.stat().st_mtime<max(src.stat().st_mtime,Path('scripts/rt/triple.hpp').stat().st_mtime):
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-Wall','-Wextra','-std=c++20',str(src),'-o',str(exe)],check=True)
    subprocess.run([str(exe),str(geo),'-',str(raw),str(rate),'--box',*map(str,start),*map(str,dims)]+(['--indexed'] if indexed else []),check=True)

def boxes(shot):
    names=source.meta['stages'][shot]['lights']
    lamps=source.meta['lamps']
    return np.array([lamps[k]['power']>140. or k.startswith('Baggage transfer light')
                    for k in names if lamps[k]['type']!='SUN' and lamps[k]['power']>0.])

def setup(key):
    shot=key.split('-')[0]
    scene=source.meta['stages'][shot]
    lamps=[source.meta['lamps'][a] for a in scene['lights']]
    lights=source.lamps(shot,studio=True)
    primary=boxes(shot)
    number=primary.sum()
    assert 1<=number<=6 and (lights[primary,0,3]==0).all()
    lights=np.concatenate([lights[primary],lights[~primary]])
    world=source.meta['sky'][scene['world']]
    sun=next((it for it in lamps if it['type']=='SUN'),dict(z=[0.,0.,1.],angle=0.,power=0.,rgb=[0.]*3))
    rgb=np.asarray(sun['rgb'])*sun['power']
    config=np.array([[*sun['z'],sun['angle']],[*rgb,sun['power']],
        [world.get('r',[0,0,0])[2],world['strength'],0,0],[1,1,1,0],[0,0,0,1],
        [0]*4,[12,0,0,0],[number,int(len(lights)>number),0,0]],'<f4')
    if scene['stage'] and key not in ('19-doors','02'):
        assert shot=='03'
        # Match the seamless pearl cyclorama in the broad exhibit field.
        config[2,3]=1
        config[5,:3]=np.array([.66,.745,.83])*world['strength']
    sky=cv2.imread(str(source.data/world['file']),-1)
    sky=cv2.resize(sky,(1024,512),interpolation=cv2.INTER_AREA)[:,:,::-1]
    sky=np.concatenate([sky,np.ones((512,1024,1),'f')],axis=2).astype('<f2')
    if len(lights)>number:
        cells,config[3],config[4]=source.lamp_cells(lights,mandatory=number)
        return config,lights,cells,sky
    cells=np.zeros((1,24,4),'<f4')
    cell=cells[0]
    cell[:len(lights),0]=np.arange(len(lights))
    cell[:len(lights),1]=1.
    cell[:len(lights),3]=1./len(lights)
    cell[:,2]=cell[:,3].cumsum()
    cell[len(lights)-1:,2]=1.
    return config,lights,cells,sky

def calculate(geo,base,points,scene,settings):
    # The scene is built once. Bounded dispatches let the GPU alternate
    # with a passenger deck batch or a hardware WebGL test in progress.
    tasks=[]
    for i in range(0,len(points),batch):
        job=base.with_name(base.name+'-'+str(i))
        block=points[i:i+batch]
        with job.with_suffix('.rig').open('wb') as f:
            np.array([len(block),len(scene[1]),len(scene[2]),24,*settings],'<u4').tofile(f)
            for arr in (*scene,block):arr.tofile(f)
        tasks.append(str(job.relative_to(work)))
    source.trace(geo,tasks)
    result=[]
    for item in tasks:
        file=(work/item).with_suffix('.samples')
        value=np.fromfile(file,'<f4').reshape(-1,20)
        # The sky coverage recorder reserves sixteen words for packed bits.
        assert np.isfinite(value[:,:4] if settings[-1]==10 else value).all()
        result.append(value)
        file.unlink()
        (work/item).with_suffix('.rig').unlink()
    return np.concatenate(result)

def studio_floor():
    # The downward half of the sky comes from the actual floor lighting.
    # Cycles writes these orthographic probes looking down, with local X
    # looking west and local Y looking south.
    import OpenEXR
    folder=Path('qa/plinth-light/bakes')
    def plate(name,scale,points):
        p=OpenEXR.File(str(folder/('02-'+name+'.exr')))
        rgb=next(c.pixels for c in p.channels().values() if c.pixels.ndim==3 and c.pixels.shape[2]>=3)[:,:,:3]
        side=len(rgb)
        return cv2.remap(rgb[:,::-1].astype('f'),(points/scale+.5)*side-.5,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    row,col=(np.indices((1024,1024),dtype='f')+.5)*(160/1024)-80
    xy=np.stack((col+1.,row),axis=2)
    soft=plate('zenith',320.,xy)
    fine=plate('detail',128.,xy)
    alpha=np.clip((np.max(abs(xy),axis=2,keepdims=True)-55.)/8.,0.,1.)
    radiance=np.dstack((fine+(soft-fine)*alpha,np.ones((1024,1024),'f')))
    assert np.isfinite(radiance).all()
    return radiance.astype('<f2')

def bake(key,rate,opt):
    geo,lo,hi=geometry(key)
    start=np.floor((lo-.035)*rate)/rate
    dims=np.ceil((hi+.035-start)*rate).astype(int)
    assert np.dot(dims,np.roll(dims,1))<2**24
    base=out/('strip-'+key+'-'+str(rate)+'-'+str(opt.samples)+'-'+str(opt.direct)+'-'+str(opt.bounces))
    capture=base.with_suffix('.npy')
    if not capture.exists() or opt.fresh:
        raw=base.with_suffix('.raw')
        raster(geo,raw,start,dims,rate)
        points=np.fromfile(raw,'<f4').reshape(-1,8)
        scene=setup(key)
        if key=='02':
            scout=calculate(geo,base,points,scene,[96,0,1,3])
            keep=scout[:,0]>0
        else:
            scout=calculate(geo,base,points,scene,[64,1,0,3])
            keep=(scout[:,0]>=.015)|(scout[:,1]>=.06)|(scout[:,2]>.036)
        print(key,'retained',keep.sum(),'of',len(points),'projections at',rate,'per metre',flush=True)
        points=points[keep]
        del keep,scout
        raw.unlink()
        kind=6
        if key=='02':
            assert np.dot(dims,np.roll(dims,1))+3*len(points)<=4096**2,(rate,len(points))
            scene+=(studio_floor(),)
            kind=7
        if key=='19-doors':
            # The lights include both external softboxes, the baggage lamp
            # and the full cabin fixture bank. Secondary rays see the apron.
            import worklight
            floor=work/'pavement'/'19'
            floor.mkdir(exist_ok=True,parents=True)
            scene+=worklight.lighting(None,'19',floor)[-1:]
            kind=7
        values=calculate(geo,base,points,scene,[opt.samples,opt.bounces,opt.direct,kind])
        assert len(values)==len(points)
        np.save(capture,np.column_stack([points,values]))
    values=np.load(capture,mmap_mode='r')
    return pack(key,start,dims,rate,values[:,:8],values[:,8:],opt)

def pack(key,start,dims,rate,points,value,opt,sources=None):
    x,y,z=dims.tolist()
    columns=y*z+z*x+x*y
    n=len(points)
    col=np.rint(points[:,3]).astype('i')
    axis=np.searchsorted([y*z,y*z+z*x],col,side='right')
    function=np.arange(n)
    normal=points[:,4:7]
    side=(normal[function,axis]>0.).astype('i')
    counts=np.bincount(2*col+side,minlength=columns*2)
    assert counts.size==columns*2 and counts.max()<65536 and counts.sum()==n
    # Sorting by depth was done by the rasterizer. Stable partition it
    # into + and - lists, so a sheet never passes light to its back face.
    order=np.argsort(2*col+side,kind='stable')
    if sources is None:sources=int(boxes(key.split('-')[0]).sum())
    assert 0<sources<=6
    assert columns+((18+2*sources+7)//8)*n<=4096**2,(key,rate,n,columns)
    data=np.zeros((n,18+2*sources),'B')
    depth=(points[function,axis]-normal[function,axis]*.00044-start[axis])*rate/dims[axis]
    assert depth.min()>0 and depth.max()<1
    data[:,:2]=np.rint(depth*65535).astype('<u2').view('B').reshape(-1,2)
    xy=normal[function[:,None],(axis[:,None]+np.arange(1,3))%3]
    assert np.abs(xy).max()<.86
    data[:,2:4]=np.rint(xy*147+128).astype('B')
    def energy(rgb):
        codes=np.clip(np.rint(np.log2(np.maximum(0,rgb)*2048+1)*(255/15)),0,255).astype('B')
        codes[:,0]-=codes[:,1];codes[:,2]-=codes[:,1]
        return codes
    data[:,4:7]=energy(value[:,:3])
    data[:,7]=np.rint(np.clip(value[:,18],0,1)*255)
    data[:,8:11]=energy(value[:,4:7])
    lobes=value[:,[8,9,10,11,7]]
    data[:,11:16]=np.clip(np.rint(lobes*55+128),0,255)
    data[:,16]=np.rint(np.clip(value[:,3],0,1)*255)
    masks=value[:,12:12+sources]
    assert masks.min()>=0 and masks.max()<=65535
    data[:,18:]=masks.astype('<u2').view('B')
    count_bytes=1 if counts.max()<256 else 2
    raw=counts.astype('B' if count_bytes==1 else '<u2').tobytes()+data[order].T.tobytes()
    target=Path(opt.folder)
    target.mkdir(exist_ok=True,parents=True)
    file=publish(target,'exhibit-detail-'+key,zlib.compress(raw,5))
    info=dict(sources=sources,countBytes=count_bytes,grid=dims.tolist(),origin=start.tolist(),rate=rate,n=n,samples=opt.samples,
        direct=opt.direct,bounces=opt.bounces,**file)
    print(key,'surface',info,flush=True)
    return info

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--jobs',required=True,help='Study key and sites per metre, e.g. 39-open:80,11:54')
    args.add_argument('--samples',type=int,default=2048)
    args.add_argument('--direct',type=int,default=320)
    args.add_argument('--bounces',type=int,default=5)
    args.add_argument('--folder',default='build/exhibit-light/Atlas')
    args.add_argument('--registry',default='studies.json')
    args.add_argument('--fresh',action='store_true')
    opt=args.parse_args()
    os.environ['A380_LIGHT_TRANSPORT']='study'
    if not (work/'surfaces.bin').exists():source.panel()
    out.mkdir(exist_ok=True)
    path=source.data/opt.registry
    assert opt.samples>0 and opt.direct>0
    for job in opt.jobs.split(','):
        key,rate=job.split(':')
        result=bake(key,int(rate),opt)
        meta=json.loads(path.read_text()) if path.exists() else {}
        meta[key]=result
        path.write_text(json.dumps(meta,indent=2)+'\n')
