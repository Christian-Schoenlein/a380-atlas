"""Integrate exterior diffuse lighting in aircraft space after web/apron lighting.
From the repository root, nice -n 12 .venv/bin/python scripts/exterior_bounce.py
"""
from pathlib import Path
import os,json,base64,zlib,subprocess,argparse,hashlib
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
import cv2
cv2.setNumThreads(1)

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
qa=Path('qa/exterior-bounce')
tmp=qa/'work'
target=Path('build/exterior-bounce/Atlas')
photo=Path('build/photometry')
cfg=json.loads((photo/'stages.json').read_text())
dims=np.array([228,248,84])
step=1/3
origin=np.array([-4,-124,-4])/3
brick=4
order=['01','19','22','24','25','27']
parked={'01','19','22'}
def geometry(k):return k if k in parked else '24'
def run(*a):
    subprocess.run(a,check=True)
def texture(name,x):
    assert np.isfinite(x).all()
    np.dstack((x,np.ones(x.shape[:2]))).astype('<f2').tofile(tmp/name)
def unpack(name):
    txt=Path('build/apron-light/Atlas/apron-'+name+'.js').read_text()
    return base64.b64decode(txt.split('"')[3])
def ground(sun,suffix=''):
    # The apron receiver in Cycles was sun-excluded. Recombine its sky and
    # secondary radiance with the separate physical sun-visibility pass.
    side=1024
    a=(np.arange(side,dtype='f')+.5)/side-.5
    x,y=np.meshgrid(36+a*160,a*160)
    def map_at(name,u,v,repeat=False,colour=False):
        data=cv2.imdecode(np.frombuffer(unpack(name),np.uint8),int(colour))
        if colour:data=data[:,:,::-1].copy()
        h,w=data.shape[:2]
        return cv2.remap(data,(u+.5)*w-.5,(.5-v)*h-.5,cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_WRAP if repeat else cv2.BORDER_REPLICATE).astype('f')/255
    sky=map_at('light'+suffix,(x-36)/160,y/160,colour=True)*2
    lit=map_at('sun'+suffix,(x-41)/96,y/96)
    noise=map_at('noise',(x-33)/336,y/336)
    wear=map_at('stand',(x-33)/139,y/139)
    slabs=np.frombuffer(zlib.decompress(unpack('field')),'<f4',54*48,12).reshape(48,54)
    batch=slabs[np.floor((y+.61575)/6.125+24).astype(int),np.floor((x-33)/6.125+27).astype(int)]
    # Average the unresolved higher-frequency concrete texture bands.
    t=np.clip((.585*.575*noise+(1-.585*.575)*noise.mean()-.287)/.455,0,1)
    albedo=np.array([.12214,.12214,.13014])+t[:,:,None]*np.array([.24411,.22939,.18841])
    albedo*=((.27+.73*batch)*(.07+.93*wear))[:,:,None]
    direct=np.array(sun['rgb'])*sun['power']*sun['z'][2]/np.pi
    light=.94*albedo*(sky+lit[:,:,None]*direct)
    texture('apron',light)
    np.dstack((sky,lit)).astype('<f2').tofile(tmp/'stand')
    print('Ground RGB',light.mean(axis=(0,1)),flush=True)
def prepare(key,count):
    stage=cfg['stages'][key]
    sky=cfg['sky'][stage['world']]
    lamps=[cfg['lamps'][k] for k in stage['lights']]
    sun,=[l for l in lamps if l['type']=='SUN']
    areas=[l for l in lamps if l['type']=='AREA' and l['power']>140]
    rotation=sky.get('r',[0,0,0])[2]
    rig=[sun['z'],np.array(sun['rgb'])*sun['power'],[rotation,sky['strength'],float(key in parked)]]
    if key in parked:
        assert len(areas)==2
        ground(sun)
    else:assert not areas
    for a in areas:
        assert a['shape']=='RECTANGLE' and abs(a['spread']-np.pi)<1e-5
        rig.extend([a['p'],np.array(a['x'])*a['size'],np.array(a['y'])*a['height'],a['z'],np.array(a['rgb'])*a['power']])
    buf=np.zeros((13,4),'<f4')
    buf[:len(rig),:3]=rig
    buf.tofile(tmp/(key+'.rig'))
    src=photo/sky['file']
    assert hashlib.sha256(src.read_bytes()).hexdigest()==sky['sha256']
    image=cv2.resize(cv2.imread(str(src),-1),(1024,512),interpolation=cv2.INTER_AREA)[:,:,::-1].copy()
    texture(key+'.sky',image)
    i=np.arange(count)
    azimuth=i*np.pi*(3-np.sqrt(5))
    z=1-(2*i+1)/count
    radial=np.sqrt(1-z*z)
    buf=np.zeros((count,8),'<f4')
    buf[:,:3]=np.column_stack((radial*np.cos(azimuth),radial*np.sin(azimuth),z))
    u=(.5-(azimuth+rotation)/(2*np.pi))%1
    v=np.arccos(z)/np.pi
    buf[:,4:7]=cv2.remap(image,(u*1024-.5).astype('f'),(v*512-.5).astype('f'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP).reshape(count,3)*sky['strength']
    # Cross-check against the full HDR quadrature used by the viewer.
    # A single broadcast texel has the right shape but no directionality.
    if count>=4096:
        polar=(np.arange(512)+.5)*(np.pi/512)
        lon=(.5-(np.arange(1024)+.5)/1024)*(2*np.pi)-rotation
        weight=np.sin(polar)
        weight/=weight.sum()
        rows=image.mean(axis=1,dtype='f8')
        radialRGB=np.einsum('i,ijk->jk',weight*np.sin(polar),image)/1024
        expected=np.stack((weight@rows,2*np.cos(lon)@radialRGB,
                           2*np.sin(lon)@radialRGB,2*(weight*np.cos(polar))@rows))*sky['strength']
        rgb=buf[:,4:7]
        actual=np.vstack((rgb.mean(axis=0),buf[:,:3].T@rgb*(2/count)))
        error=np.max(np.abs(actual-expected)/expected[0])
        assert error<.065,(key,'sky quadrature mismatch',error)
    buf.tofile(tmp/(key+'.directions'))

def trace(keys,count,reuse):
    tmp.mkdir(parents=True,exist_ok=True)
    np.array([step,*dims,*origin],'<f4').tofile(tmp/'layout')
    poses=sorted({geometry(k) for k in keys})
    if not reuse:run('node','viewer/exterior-bounce-geometry.mjs',tmp,*poses)
    run('xcrun','clang++','-std=c++20','-fobjc-arc','-O3','-Wall','-framework','Foundation','-framework','Metal','scripts/exterior_bounce.mm','-o',tmp/'bake')
    for k in keys:prepare(k,count)
    if set(keys).isdisjoint(parked):ground(next(l for k,l in cfg['lamps'].items() if k in cfg['stages']['01']['lights'] and l['type']=='SUN'))
    for group in poses:
        subset=[k for k in keys if geometry(k)==group]
        if subset:run(tmp/'bake',tmp,group,str(count),*subset)

def package(k):
    points=np.fromfile(tmp/(geometry(k)+'.points'),'<f4').reshape(-1,4)
    data=np.fromfile(tmp/(k+'.light'),'<f4').reshape(-1,20)
    assert len(data)==len(points) and np.isfinite(data).all()
    # Weight by escape fraction to keep trilinear samples immediately
    # inside thin metal from bleeding across the outer skin.
    data[:,19]=np.clip(data[:,3]*6,.05,1)
    data[:,:19]*=data[:,19:20]
    scale=np.maximum(1e-8,1.04*np.quantile(np.abs(data),.99992,axis=0)).astype('<f4')
    scale[[3,18,19]]=1
    code=data/scale
    code[:,4:18]=(128+127*code[:,4:18])/255
    code=np.clip(np.rint(code*255),0,255).astype('u1')
    # One indirection and five trilinear taps per fragment. A tile has
    # 4^3 cells with shared boundary nodes duplicated exactly at its edges.
    dz,dy,dx=dims[::-1]
    bz,by,bx=dims[::-1]//brick
    grid=np.zeros((dz+1,dy+1,dx+1),'i4')
    xyz=points[:,3].astype('i4')
    iz,iy,ix=np.unravel_index(xyz,(dz,dy,dx))
    grid[iz,iy,ix]=np.arange(1,len(code)+1)
    windows=np.lib.stride_tricks.sliding_window_view(grid,(5,5,5))[::4,::4,::4]
    active=np.nonzero(np.any(windows,axis=(-1,-2,-3)))
    ids=windows[active]
    n=len(ids)
    side=40
    rows=(n+side*side-1)//(side*side)
    atlas=np.zeros((bz+rows*25,side*5,side*5,4),'u1')
    assert max(atlas.shape)<=256
    tz,ty,tx=np.unravel_index(np.arange(n),(rows,side,side))
    atlas[active]=np.stack((tx,ty,tz,np.full(n,255)),axis=1)
    lut=np.zeros((len(data)+1,20),'u1')
    lut[0,4:18]=128;lut[1:]=code
    t=atlas[bz:].reshape(rows,5,5,side,5,side,5,4).transpose(0,3,5,1,2,4,6,7)
    for layer in range(5):t[tz,ty,tx,layer]=lut[ids,4*layer:4*layer+4]
    header=np.asarray([*atlas.shape[:3][::-1],bz,*origin,step,*dims/brick,1.,*scale],'<f4')
    assert header.size==32
    # Deinterleaved streams compress smoothly varying coefficients better.
    payload=header.tobytes()+atlas.transpose(3,0,1,2).tobytes()
    packed=zlib.compress(payload,6)
    key='bounce-'+k
    text='window.aircraftBlock("'+key+'","'+base64.b64encode(packed).decode()+'")'
    target.mkdir(parents=True,exist_ok=True)
    file=target/(key+'.js')
    stage=tmp/(key+'.js')
    stage.write_text(text)
    stage.replace(file)
    print(k,'probes',len(data),'tiles',n,'decoded',atlas.nbytes,'encoded',len(text),'scale',scale[:3],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--samples',type=int,default=4096)
    parser.add_argument('--keep',action='store_true')
    parser.add_argument('--repack',action='store_true')
    parser.add_argument('--shots',nargs='+',choices=order,default=order)
    args=parser.parse_args()
    if not 1<=args.samples<32767:parser.error("sample count outside OpenCV remap dimensions")
    if not args.repack:trace(args.shots,args.samples,False)
    for k in args.shots:package(k)
    if not args.keep:
        for path in tmp.iterdir():
            if path.name in ('layout','apron','bake') or (path.stem in order and path.suffix in ('.points','.geo','.idx','.rig','.sky','.directions','.light')):
                path.unlink()
