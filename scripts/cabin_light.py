"""Trace cabin lamps, emissive materials, sky and sun through the flown meshes.

The inputs use the real settled geometry of two cabin arrangements. Multiple
lighting setups can share one acceleration build. Use --part for test crops.
"""
from pathlib import Path
import argparse,sys,os,json,subprocess,math,shutil
import cv2
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1]
os.chdir(root)
cv2.setNumThreads(3)
work=Path('build/cabin-light')
work.mkdir(parents=True,exist_ok=True)
data=Path('build/photometry')
catalog=json.loads(Path('build/web/manifest.json').read_text())
meta=json.loads((data/'stages.json').read_text())
sets=24

def panel():
    file=work/'surfaces.bin'
    with file.open('wb') as f:
        np.uint32(len(catalog['textures'])).tofile(f)
        for k in range(len(catalog['textures'])):
            img=Image.open('build/web/art-'+str(k)+'.webp').convert('RGB')
            img.thumbnail((1024,1024),Image.Resampling.LANCZOS)
            p=np.asarray(img,dtype='f')/255.
            p=np.where(p<=.04045,p/12.92,((p+.055)/1.055)**2.4)
            scaled=cv2.resize(p,(256,256),interpolation=cv2.INTER_AREA)
            np.concatenate([scaled,np.ones((256,256,1),'f')],axis=-1).astype('<f2').tofile(f)

def lamps(shot,studio=False):
    scene=meta['stages'][shot]
    rows=[]
    for key in scene['lights']:
        l=meta['lamps'][key]
        if l['type']=='SUN' or l['power']<=0.:continue
        if not studio and (l['power']>140. or l['p'][0]>59. or abs(l['p'][1])>3.90 or l['p'][2]<2. or l['p'][2]>10.9):continue
        mode={'AREA':1 if l.get('shape')=='DISK' else 0,'SPOT':2,'POINT':3}[l['type']]
        w,h=l.get('size',0.),l.get('height',0.)
        x=np.array(l['x'])*w;y=np.array(l['y'])*h
        power=np.asarray(l['rgb'])*l['power']
        soft=l.get('radius',.017)
        outer=math.cos(l.get('cone',0.)*.5)
        inner=outer+max(.000001,(1.-outer)*l.get('edge',.5))
        half=min(l.get('spread',math.pi),math.pi)*.5
        t=1/math.tan(half)
        f=1/max(.001,1.-half*t)
        rows.append([*l['p'],mode,*x,w,*y,h,*l['z'],soft,*power,max(soft**2,.00003),outer,inner,t,f])
    return np.array(rows,dtype='<f4').reshape(-1,6,4)

def lamp_cells(lights,mandatory=0):
    # Tabulate solid angle estimates at 40-cm intervals along the full cabin.
    # Wider disks/strips use the closest point on their rectangular support.
    # Distance and visibility are evaluated again at the actual path vertex.
    low=np.array([.0,-3.6,2.0])
    step=.40
    shape=(150,18,23)
    samples=np.moveaxis(np.indices(shape[::-1],dtype='f')[::-1],0,-1).reshape(-1,3)
    samples=low+step*(.5+samples)
    dest=np.zeros((len(samples),sets,4),'<f4')
    p,x,y,z,power,cone=lights.transpose(1,0,2)
    width=min(sets,len(lights))
    assert 0<=mandatory<=width
    if width<sets:dest[:,width:,2]=1.
    total=power[:,:3]@np.array([.2126,.7152,.0722])
    s=p[:,3]
    for start in range(0,len(samples),1024):
        pts=samples[start:start+1024]
        q=p[None,:,:3]-pts[:,None,:]
        for ax in (x,y):
            component=np.einsum('ijk,jk->ij',q,ax[:,:3])/(ax[:,3]**2+.0001)
            q-=np.clip(component,-.5,.5)[:,:,None]*ax[None,:,:3]
        ds=np.einsum('ijk,ijk->ij',q,q)
        h=np.einsum('ijk,jk->ij',q,z[:,:3])
        facing=h/np.sqrt(ds+.001)
        weight=np.maximum(.015,np.clip((h+.29)/np.sqrt(ds+.06),0,1))
        spot=np.clip((h+.22)/np.sqrt(ds+.0001),0,1)
        weight[:,s==2]=.25*np.clip(40*(spot[:,s==2]-cone[s==2,0])+.25,.001,1)
        weight[:,s==3]=.25
        imp=(total*weight/np.maximum(ds+.115+.072*x[:,3]*y[:,3],.01))
        # Keep the large studio softboxes in the distribution even beside
        # a bank of small reading lights. Their visibility changes per hit.
        rank=imp.copy() if mandatory else imp
        if mandatory:rank[:,:mandatory]=np.inf
        top=np.argpartition(-rank,min(width,len(lights)-1),axis=1)[:,:width]
        a=np.arange(len(top))[:,None]
        top=top[a,np.argsort(-imp[a,top],axis=1)]
        pdf=np.power(np.maximum(imp[a,top],1.e-10),.826)
        pdf=.985*pdf/pdf.sum(axis=1,keepdims=True)+.015/width
        dest[start:start+len(pts),:width]=np.stack([top,imp[a,top],np.cumsum(pdf,axis=1),pdf],axis=-1)
    return dest,[*shape,0],[*low,1/step]

def rig(shot,sites,out,samples,bounces,direct,kind=0,cap=None,lights_in_reflections=0.):
    s=meta['stages'][shot]
    world=meta['sky'][s['world']]
    day=shot in ['01','46','19','42','48']
    night=shot in ['27','47']
    sun=next(meta['lamps'][k] for k in s['lights']if meta['lamps'][k]['type']=='SUN')
    image=cv2.imread(str(data/world['file']),-1)
    sky=cv2.resize(image,(1024,512),interpolation=cv2.INTER_AREA)[:,:,::-1]
    sky=np.concatenate([sky,np.ones((512,1024,1),'f')],axis=2).astype('<f2')
    del image
    lights=lamps(shot)
    cells,dims,low=lamp_cells(lights)
    sensor=[world.get('r',[0,0,0])[2],world['strength'],1 if night else 0,1 if day else 0]
    power=np.array(sun['rgb'])*sun['power']
    cfg=np.array([[*sun['z'],sun['angle']],[*power,sun['power']],sensor,dims,low,[.349,.353,.36,0],
                  [cap or (16 if kind==1 else 4 if night else 8),lights_in_reflections,0,0],[0]*4],np.float32)
    assert np.isfinite(lights).all() and len(lights)>sets and np.allclose(cells[:,-1,2],1.)
    with (work/(out+'.rig')).open('wb') as f:
        np.array([len(sites),len(lights),len(cells),sets,samples,bounces,direct,kind],dtype='<u4').tofile(f)
        for a in (cfg,lights,cells,sky,sites):a.tofile(f)

def bounds(part):
    return {'cabin':((.8,-3.6,2.25),(58.4,3.6,10.75)),'beds':((5.6,-3.16,7.88),(57.6,3.16,10.61)),
      'pilot':((1.4,-2.05,5.55),(6.23,2.05,8.26)),'economy':((19,-3.5,5.14),(25.1,3.5,7.73)),
      'first':((11.,-2.95,8.14),(16.7,2.95,10.43)),'crew':((15,-3.,2.34),(25,3.,5.18))}[part]

def grid(part,step,offset=0):
    lo,hi=map(np.asarray,bounds(part))
    size=np.ceil((hi-lo)/step).astype(int)
    origin=lo+step*.5
    k,j,i=np.indices(tuple(size[::-1]),dtype='f')
    px=origin[0]+step*i;py=origin[1]+step*j;pz=origin[2]+step*k
    mask=(np.abs(py)<3.54)&(pz<10.67)&(pz>2.32)&(px>1.17)&(px<58.26)
    mask&=(pz<8.16)|(abs(py)<3.03)
    mask&=(pz<9.72)|(abs(py)<2.78)
    mask&=(px>5.)|((abs(py)<2.5)&(pz<9.2)&(pz>5.34))
    mask&=(px>6.70)|(pz>5.24)
    mask&=(pz<8.18)|(px>5.71)|((px>4.34)&(pz<9.2)&(abs(py)<1.86))
    mask&=(px<55.37)|(pz<8.22)|(abs(py)<1.82)
    mask&=(pz>5.13)|((px>6.72)&(px<55.2)&(abs(py)<3.07))
    mask&=(pz>5.13)|(px<25.1)|(px>32.2)
    indices=np.flatnonzero(mask)
    pts=np.zeros((len(indices),8),dtype='<f4')
    for ch,p in enumerate((px,py,pz)):pts[:,ch]=p[mask]
    pts[:,3]=indices
    return (dict(origin=origin.tolist(),step=step,size=size.tolist(),part=part),pts)

def compile():
    cmd=['clang++','-O3','-std=c++20','-fobjc-arc','-framework','Metal','-framework','Foundation',
         'scripts/cabin_light.mm','-o',str(work/'trace')]
    subprocess.run(cmd,check=True)
def source(beds=False,fresh=False,boarding=False):
    key='boarding' if boarding else 'beds' if beds else 'cabin'
    geo=work/(key+'.geo')
    if not geo.exists()or fresh:subprocess.run(['node','viewer/cabin-geometry.mjs']+(['--boarding'] if boarding else ['--beds'] if beds else []),check=True)
    if not (work/'surfaces.bin').exists()or fresh:panel()
    return geo

def trace(geo,tasks):
    if sys.platform.startswith('linux'):
        from rt.build import build_rt
        if os.environ.get('A380_LIGHT_TRANSPORT') in ('calibrated','study'):
            from rt.standards import prepare
            prepare(Path(geo))
        exe=build_rt(work)
    else:
        exe=work/'trace'
        if not exe.exists() or exe.stat().st_mtime<Path('scripts/cabin_light.mm').stat().st_mtime:compile()
    subprocess.run([str(exe),str(geo),str(work/'surfaces.bin')]+[str(work/k) for k in tasks],check=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--shots',default='01,27')
    p.add_argument('--part',default='cabin')
    p.add_argument('--step',type=float,default=.125)
    p.add_argument('--samples',type=int,default=128)
    p.add_argument('--bounces',type=int,default=3)
    p.add_argument('--direct',type=int,default=12)
    p.add_argument('--fresh',action='store_true')
    p.add_argument('--tag',default='test')
    opt=p.parse_args()
    geo=source(opt.part=='beds',opt.fresh,opt.shots=='19')
    layout,pts=grid(opt.part,opt.step)
    layout.update(n=len(pts),samples=opt.samples,bounces=opt.bounces,direct=opt.direct)
    tasks=[]
    for shot in opt.shots.split(','):
        key=opt.tag+'-'+shot
        print('Lighting',key,layout,flush=True)
        rig(shot,pts,key,opt.samples,opt.bounces,opt.direct)
        (work/(key+'.json')).write_text(json.dumps(dict(**layout,scene=shot),indent=2))
        tasks.append(key)
    trace(geo,tasks)
