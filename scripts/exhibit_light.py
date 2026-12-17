"""Generate the light fields for the static display rooms. Run from repo root
after web geometry and Blender light_stages. The complete bake is
nice -n 12 .venv/bin/python scripts/exhibit_light.py
"""
from pathlib import Path
import os,json,argparse,subprocess,hashlib,math,zlib,base64,shutil
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from exhibit_light_gloss import rotors,pack_rotors,N
import cv2
cv2.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
os.chdir(root)
qa=Path('qa/exhibit-light')
work=qa/'work'
target=Path('build/exhibit-light/Atlas')
photo=Path('build/photometry')
cfg=json.loads((photo/'stages.json').read_bytes())
palette=np.array(json.loads(Path('build/web/manifest.json').read_bytes())['finishes'],'<f4')
stages=[f'{i:02}' for i in [*range(3,19),20,21,23,26,*range(37,42),44]]
# Initial metre estimates. The native baker adapts each to a probe budget
# using the actual surface area and volume occupied by the geometry.
steps=dict(zip(stages,[.32,.23,.14,.15,.13,.32,.16,.045,.066,.074,.065,.09,.07,.17,.069,.083,.11,.34,.15,.12,.038,.03,.044,.048,.34,.079]))
stages.append('45')
steps['45']=.56
for pose in ('39-open','44-up'):
    stages.append(pose)
    steps[pose]=steps[pose[:2]]
def run(*args):
    subprocess.run(args,check=True)
def prepare(tmp,key):
    bounds=json.loads((tmp/'bounds.json').read_text())
    assert bounds['key']==key
    np.asarray([steps[key],*bounds['lo'],*bounds['hi']],'<f4').tofile(tmp/'layout')
    np.column_stack((palette[:,:3],palette[:,4],palette[:,8:11],palette[:,5])).astype('<f4').tofile(tmp/'paint')
    stage=cfg['stages'][key.split('-')[0]]
    sky=cfg['sky'][stage['world']]
    source=photo/sky['file']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==sky['sha256']
    image=cv2.resize(cv2.imread(str(source),-1),(1024,512),interpolation=cv2.INTER_AREA)
    np.dstack((image[:,:,::-1],np.ones(image.shape[:2]))).astype('<f2').tofile(tmp/'sky')
    lamps=[cfg['lamps'][a]for a in stage['lights']]
    assert all(l['type'] in ('SUN','AREA')for l in lamps)
    sun=next((l for l in lamps if l['type']=='SUN'),None)
    areas=[l for l in lamps if l['type']=='AREA' and l['power']>140]
    other=[l for l in lamps if l['type']=='AREA' and 0<l['power']<=140]
    assert 1<=len(areas)<=6 or key.startswith('44') and len(areas)==10
    rig=np.zeros((4,4),'<f4')
    if sun:
        rig[0]=[*sun['z'],math.sin(sun['angle']*.5)]
        rig[1,:3]=np.asarray(sun['rgb'])*sun['power']
    rig[2]=[sky.get('r',[0,0,0])[2],sky['strength'],float(bool(stage['stage'])),0]
    rig[3]=[len(areas),len(areas+other),0,0]
    rig.tofile(tmp/'rig')
    light=[]
    for l in areas+other:
        w,h=l['size'],l['height']
        half=min(np.pi,l['spread'])*.5
        t=1/math.tan(half)
        light.append([*l['p'],int(l['shape']=='DISK'),*np.multiply(l['x'],w),t,
                      *np.multiply(l['y'],h),1/max(.001,1-half*t),*l['z'],0,
                      *np.multiply(l['rgb'],l['power']),1/(np.pi*w*h)])
    np.asarray(light,'<f4').tofile(tmp/'lamps')
# Supplement thin or enclosed geometry with a local lattice. The lower
# rudder uses its own sloping coordinates to keep the narrow edges sharp.
boxes={'03':([16.,-2.,2.55],[76,38,27],.11),
       '16':([10.25,62.59,-.42],[138,70,21],.042)}
def extra(tmp,key,samples):
    if key=='37':
        rotors().tofile(tmp/'seeds')
        run(work/'bake',tmp,key,'128','0',str(N))
    elif key in boxes:
        origin,(dx,dy,dz),step=boxes[key]
        p=np.zeros((dz,dy,dx,4),'f')
        p[...,:3]=np.indices((dz,dy,dx))[::-1].transpose(1,2,3,0)*step+origin
        if key=='16':
            z,x,y=p[...,:3].transpose(3,0,1,2).copy()
            p[...,:3]=np.stack((x+.538*(z-10.46),y,z),axis=-1)
        p.tofile(tmp/'dense')
        run(work/'bake',tmp,key,str(samples),'0','0')
def encode(data,key):
    assert np.isfinite(data).all()
    assert data[:,[0,1,2,3,7,21,22,23,24,25,26,27]].min()>=-1.e-6
    assert np.max(data[:,[3,21,22,23,24,25,26,27]])<1.002
    # Keep the direction coefficients relative to local radiance, and
    # use a square root to resolve the darkest enclosed cavities.
    lum=np.maximum(.0001,data[:,:3]@np.array([.2126,.7152,.0722],dtype='f'))
    unit=data.copy()
    unit[:,4:13]/=lum[:,None]
    unit[:,4:13]=.5+.25*unit[:,4:13]
    unit[:,13:21]=.5+unit[:,13:21]
    unit[:,[0,1,2,7]]=np.sqrt(data[:,[0,1,2,7]]/4)
    # Do not let a sample inside opaque metal stain its exterior neighbour.
    # Trust illuminated cavity samples even when their sky fraction is zero.
    weight=np.clip(7*data[:,3]+10*lum,.08,1.)
    # Sun and sixth lamp share a slot except on the full cutaway, where the
    # viewer already resolves it with a directional shadow map.
    if key not in ('37','38','39','39-open','40','41'):unit[:,27]=unit[:,21]
    unit[:,21]=1.
    unit*=weight[:,None]
    pixels=np.rint(np.clip(unit*255,0,255)).astype('u1')
    return pixels,lum
def lattice(tmp,key,source):
    d,h,w=source.shape[:3]
    _,(dx,dy,dz),_=boxes[key]
    pixels,_=encode(np.fromfile(tmp/'detail','<f4').reshape(-1,28),key)
    atlas=np.zeros((max(d,dz*7),h+dy,max(w,dx),4),'B')
    atlas[:d,:h,:w]=source
    atlas[:dz*7,h:,:dx]=pixels.reshape(dz,dy,dx,7,4).transpose(3,0,1,2,4).reshape(7*dz,dy,dx,4)
    return atlas
def pack(tmp,key):
    step,x,y,z,*origin=np.fromfile(tmp/'grid','<f4')
    dx,dy,dz=map(int,(x,y,z))
    points=np.fromfile(tmp/'scene.points','<f4').reshape(-1,4)
    data=np.fromfile(tmp/'field','<f4').reshape(-1,28)
    assert len(data)==len(points) and np.isfinite(data).all()
    pixels,lum=encode(data,key)
    index=np.zeros((dz+1,dy+1,dx+1),'i4')
    vz,vy,vx=np.unravel_index(points[:,3].astype('i4'),(dz,dy,dx))
    index[vz,vy,vx]=np.arange(1,len(data)+1)
    # Share a layer of boundary nodes exactly between touching bricks.
    windows=np.lib.stride_tricks.sliding_window_view(index,(5,5,5))[::4,::4,::4]
    active=np.nonzero(np.any(windows,axis=(-1,-2,-3)))
    ids=windows[active]
    n=len(ids)
    side=max(36,math.ceil(max(dx,dy)/20))
    while dz//4+35*math.ceil(n/side**2)>256:side+=1
    assert side<=51,(key,side,n)
    rows=math.ceil(n/side**2)
    atlas=np.zeros((dz//4+rows*35,side*5,side*5,4),'u1')
    tz,ty,tx=np.unravel_index(np.arange(n),(rows,side,side))
    atlas[active]=np.stack((tx,ty,tz,np.full(n,255)),axis=1)
    lut=np.zeros((len(data)+1,28),'u1');lut[1:]=pixels
    tiles=atlas[dz//4:].reshape(rows,7,5,side,5,side,5,4).transpose(0,3,5,1,2,4,6,7)
    # The denser fields omit duplicated faces on disk. A tile on the
    # positive side supplies all shared endpoints during runtime decoding.
    compact=key in boxes or key in ('37','45')
    if compact:
        used=np.zeros(windows.shape[:3],bool)
        used[active]=True
        for axis in range(3):
            adjacent=np.roll(used,-1,axis)
            edge=[slice(None)]*3
            edge[axis]=-1
            adjacent[tuple(edge)]=False
            ids[(adjacent[active],*edge)]=0
    for layer in range(7):tiles[tz,ty,tx,layer]=lut[ids,4*layer:4*layer+4]
    if key in boxes:atlas=lattice(tmp,key,atlas)
    if key=='37':atlas=pack_rotors(tmp,atlas)
    assert max(atlas.shape)<=256
    header=np.asarray([*atlas.shape[:3][::-1],dz//4,*origin,step,dx//4,dy//4,dz//4,-int(key) if compact else 1.],'<f4')
    raw=header.tobytes()+atlas.transpose(3,0,1,2).tobytes()
    packed=zlib.compress(raw,6)
    name='exhibit-'+key
    text='window.aircraftBlock("'+name+'","'+base64.b64encode(packed).decode()+'")'
    target.mkdir(parents=True,exist_ok=True)
    file=target/(name+'.js')
    stage=tmp/(name+'.js')
    stage.write_text(text);stage.replace(file)
    rec=dict(step=float(step),dims=[dx,dy,dz],origin=[float(x)for x in origin],probes=len(points),tiles=n,
             bytes=len(text),gpuBytes=atlas.nbytes,escape=float(data[:,3].mean()),energy=float(lum.mean()))
    if key in boxes:rec['latticeProbes']=math.prod(boxes[key][1])
    if key=='37':rec['directionalProbes']=len(rotors())
    (qa/(name+'.json')).write_text(json.dumps(rec,indent=2))
    print(key,rec,flush=True)
def compile_shader():
    work.mkdir(parents=True,exist_ok=True)
    run('xcrun','clang++','-std=c++20','-fobjc-arc','-O3','-Wall','-framework','Foundation','-framework','Metal','scripts/exhibit_light.mm','-o',work/'bake')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('keys',nargs='*')
    parser.add_argument('--keep',action='store_true')
    parser.add_argument('--reuse',action='store_true')
    parser.add_argument('--repack',action='store_true')
    parser.add_argument('--samples',type=int,default=768)
    parser.add_argument('--probes',type=int,default=162000)
    opt=parser.parse_args()
    if opt.samples<=0 or opt.probes<=0:parser.error("sample and probe counts must be positive")
    if not opt.repack:compile_shader()
    for key in opt.keys or stages:
        assert key in stages
        tmp=work/key
        tmp.mkdir(parents=True,exist_ok=True)
        if not opt.repack:
            if not opt.reuse:run('node','viewer/exhibit-light-geometry.mjs',tmp,key)
            prepare(tmp,key)
            # Budget is per rig. Split both gear poses, and give the
            # narrow annuli and long structural sections a denser band.
            density={'03':1.39,'11':1.38,'12':1.37,'16':1.31,
                     '37':1.24,'38':1.44,'39-open':1.2,'44':.62,'44-up':.62,'45':1.62}
            budget=round(opt.probes*density.get(key,1.))
            run(work/'bake',tmp,key,str(opt.samples),str(budget))
            extra(tmp,key,opt.samples)
        pack(tmp,key)
        if not opt.keep:shutil.rmtree(tmp)
    if not opt.keep:(work/'bake').unlink(missing_ok=True)
