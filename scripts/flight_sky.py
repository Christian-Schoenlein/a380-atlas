"""Make Blender-ready, linear HDRIs and matching LDR skies for the viewer."""
from pathlib import Path
import numpy as np,subprocess,sys,os,math
import cv2
root=Path(__file__).resolve().parents[1]
os.chdir(root)
width=int(os.getenv('SIZE','8192'));passes=int(os.getenv('PASSES','4'))
threads=int(os.getenv('THREADS','5'))
name=os.getenv('LIGHT','cruise')
kind={'cruise':0,'twilight':1,'night':2}[name]
scratch=Path('build/'+name+'.rgb')
out=Path(os.getenv('LIGHTS','build/skies'))
out.mkdir(parents=True,exist_ok=True)
if not os.environ.get('RAW'):
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-ffast-math','-std=c++17','scripts/clouds.cpp','-o','build/clouds'],check=True)
    subprocess.run(['nice','-n','12','build/clouds',str(width),str(passes),str(threads),str(kind),str(scratch)],check=True)
else:scratch=Path(os.environ['RAW'])
rgb=np.memmap(scratch,dtype=np.float32,mode='r',shape=(width//2,width,3))
assert np.isfinite(rgb).all() and rgb.min()>=0
print('Probe size',rgb.shape,'RGB mean',rgb.mean(axis=(0,1)),'peak',rgb.max(),flush=True)
hdr=out/(name+'.hdr')
assert cv2.imwrite(str(hdr),rgb[:,:,::-1])
def display(v):
    x=v*(.748,1.07,3.8)[kind]
    color=np.clip(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14),0,1)
    return (np.power(color,1/2.2)*255+.5).astype('uint8')[:,:,::-1]
probes=[]
for i,(az,alt,focal) in enumerate([(55,-13,55),(2,-5,40),(167,-52,60),(-135,9,38),(-115,-20,35)]):
    az=math.radians(az);alt=math.radians(alt)
    forward=np.array((math.cos(az)*math.cos(alt),math.sin(az)*math.cos(alt),math.sin(alt)))
    right=np.cross(forward,[0,0,1]);right/=np.linalg.norm(right)
    up=np.cross(right,forward)
    y,x=np.mgrid[0:552,0:960]
    directions=forward+(x[...,None]-480)*36/(960*focal)*right+(276-y[...,None])*36/(960*focal)*up
    X,Y,Z=[a.reshape(x.shape) for a in directions.reshape(-1,3).T]
    u=((.5-np.arctan2(Y,X)/(2*np.pi))*width-.5).astype('f')
    v=((.5-np.arctan2(Z,np.hypot(X,Y))/np.pi)*width*.5-.5).astype('f')
    im=cv2.remap(rgb,u,v,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    rgb8=display(im)
    cv2.imwrite(f'qa/{name}{i}.jpg',rgb8,[cv2.IMWRITE_JPEG_QUALITY,96])
small=min(width,4096)
preview=display(cv2.resize(rgb,(small,small//2),interpolation=cv2.INTER_AREA))
cv2.imwrite('build/'+name+'.jpg',preview,[cv2.IMWRITE_JPEG_QUALITY,95])
print(hdr,hdr.stat().st_size,flush=True)
if not os.environ.get('RAW'):scratch.unlink()
