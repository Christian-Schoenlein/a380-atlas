"""Bake an irradiance and mean light direction volume for the offline viewer.

The principal sources use Blender's area dimensions and mounted directions.
This is a low-frequency preview. The full Cycles photographs use the original
spot cones and shadow rays against the actual cabin, rather than this volume.
"""
from pathlib import Path
import math,sys,os,ctypes as ct,json,subprocess
import numpy as np
from PIL import Image,ImageOps
from scipy.ndimage import gaussian_filter
from gltf_read import File
import time,io
root=Path(__file__).resolve().parents[1]
os.chdir(root)
index=json.loads(Path('build/catalogue.json').read_text())
objects=index['items'];ids=index['scenes']['01']['items']
src=Path('scripts/field.cpp');binary=Path('build/field.so')
if not binary.exists() or binary.stat().st_mtime<src.stat().st_mtime:
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',str(src),'-o',str(binary)],check=True)
lib=ct.CDLL(str(binary));ptr=ct.c_void_p
vox=lib.voxelize;illum=lib.illum;isfull=lib.occupied
vox.argtypes=[ptr,ptr,ct.c_int];illum.argtypes=[ptr,ptr,ct.c_int];isfull.argtypes=[ptr]
vox.restype=illum.restype=isfull.restype=None
Z,Y,X=75,90,720
H=.08;origin=np.array([-.2,-3.6,4.8])
def geometry():
    g=File('output/A380-841.glb')
    count=0
    lo=origin;hi=lo+H*np.array([X,Y,Z])
    for i in ids:
        o=objects[i];T=np.array(o.get('matrix',np.eye(4)),dtype='f').reshape(4,4).T
        for p in g.meshes[o['mesh']]['primitives']:
            a=g.acc[p['attributes']['POSITION']]
            lower,upper=a['min'],a['max']
            g0=T[:3,:3]*np.asarray(lower)
            h=T[:3,:3]*np.asarray(upper)
            if np.any((np.minimum(g0,h).sum(axis=1)+T[:3,3])>hi) or np.any((np.maximum(g0,h).sum(axis=1)+T[:3,3])<lo):continue
            pts=np.ascontiguousarray(g.get(p['attributes']['POSITION'])@T[:3,:3].T+T[:3,3],dtype='f')
            triangles=np.ascontiguousarray(g.get(p['indices']),dtype='u4')
            vox(pts.ctypes.data,triangles.ctypes.data,triangles.size)
            count+=triangles.size//3
    cells=np.zeros((Z,Y,X),'u1')
    isfull(cells.ctypes.data)
    print(f'{count:,} triangles to {cells.size*8:,} voxels. Surface density {cells.mean()/8:.2%}',flush=True)
    mask=np.uint8(np.clip(cells[16]*47,0,255))
    Image.fromarray(mask).resize((2160,270)).save('qa/field-mask.png')
    return cells

def gather(cells):
    lights=json.loads(Path('build/night.json').read_text())['lights']
    light=np.zeros((Z,Y,X,7),'f')
    samples=0
    c=np.array([.219,.681,.1])
    for o in lights:
        pos=np.array(o['p']);colour=np.array(o['rgb']);t=o['type']
        if pos[2]<4.72 or pos[2]>10.57 or abs(pos[1])>3.32 or pos[0]>56.89 or o['power']<=0:continue
        axis=np.array(o['aim']);radius=.056;outer=0.;inner=1.
        length=2.18
        if t=='SPOT':
            inner=math.cos(o['half']*(1-o['edge']*.78))
            outer=math.cos(o['half'])
            if 'target' in o:length=np.linalg.norm(pos-o['target'])+.538
        locations=[pos]
        if t=='AREA':
            w=o['size'];h=o['height']
            u=np.array(o['across']);v=np.cross(axis,u)
            nx=max(1,min(19,math.ceil(w/.28)))
            ny=max(1,min(9,math.ceil(h/.257)))
            locations=[pos+u*w*((i+.5)/nx-.5)+v*h*((j+.5)/ny-.5) for i in range(nx) for j in range(ny)]
            radius=max(.073,(w/nx+h/ny)*.38)
            length=3.23
        if t=='SCREEN':
            radius=.172;length=1.19
        unitPower=o['power']/(math.pi*math.pi*(1 if t in ['AREA','SCREEN'] else 4))
        for p in locations:
            flux=unitPower*colour/len(locations)
            info=np.array([*p,*axis,*flux,radius,length,outer,inner],dtype='f')
            illum(light.ctypes.data,info.ctypes.data,['POINT','SPOT','AREA','SCREEN'].index(t))
            samples+=1
    print('Evaluated',samples,'sources',flush=True)
    return light

def finish(cells,light):
    # Filter out the cells enclosed in an opaque volume before getting
    # a rough low-frequency term for light reflected across a single row.
    openness=np.maximum(0,(6.-cells.astype('f'))/6.)
    def blur(a,s):return gaussian_filter(a,(s,)*3+((0,) if a.ndim==4 else ()),truncate=2.6)
    def norm(a,s):return blur(a*openness[...,None],s)/(blur(openness,s)[...,None]+.006)
    raw=np.clip(light[:,:,:,:3],0,1.3)
    direct=norm(raw,.64)
    bounce=norm(np.minimum(direct,.19),3.7)
    rgb=direct*.852+bounce*.512
    v=blur(light[:,:,:,3:],.78)
    direction=v[...,:3]/(v[...,3:]+.0018)
    rgb=np.round(255*np.clip(np.log2(1+rgb*220)/8,0,1)).astype('u1')
    direction=np.round(127.5+np.clip(direction,-1,1)*126).astype('u1')
    for fname,slices in [('light',rgb),('axis',direction)]:
        sheet=np.zeros((19,90,4,720,3),'u1')
        for z,sl in enumerate(slices):sheet[z//4,:,z%4,:,:]=sl
        atlas=Image.fromarray(sheet.reshape(19*90,720*4,3))
        atlas.save('build/night-'+fname+'.webp',method=4,quality=95 if fname=='light' else 91)
        print(fname,atlas.size,'bytes',Path('build/night-'+fname+'.webp').stat().st_size)
        if fname=='light':
            image=np.concatenate([slices[i] for i in (15,23,26,47,51,58)],axis=0)
            Image.fromarray(np.uint8(np.clip(image.astype(float)*2.1,0,255))).save('qa/lightmap.png')
if __name__=='__main__':
    cells=geometry()
    if not os.getenv('MASK_ONLY'):finish(cells,gather(cells))
