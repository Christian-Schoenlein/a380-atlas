"""Silhouette, depth and visibility proof of an exploded layout before photography."""
import os,sys,ctypes as ct,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageColor
from gltf_read import File
import argparse
root=Path(__file__).resolve().parents[1]
os.chdir(root);sys.path.insert(0,str(root/'src'))
from separation import parts,assignments,factor,FAMILIES

p=argparse.ArgumentParser()
p.add_argument('--angle',nargs=3,type=float,default=[-.67,-1,.58])
p.add_argument('--amount',type=float,default=1.)
p.add_argument('--name',default='explore')
p.add_argument('--scale',type=float,default=16)
p.add_argument('--show',default='')
p.add_argument('--cache',action='store_true')
args=p.parse_args()
source=Path('scripts/inspect_map.cpp')
out=Path('build/inspection')
out.mkdir(exist_ok=True,parents=True)
dll=out/'pick.so'
if not dll.exists() or dll.stat().st_mtime<source.stat().st_mtime:
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',str(source),'-o',str(dll)],check=True)
lib=ct.CDLL(str(dll));P=ct.c_void_p
project=lib.project;project.restype=None;project.argtypes=[P,ct.c_int,P,ct.c_int,P,ct.c_int,ct.c_int,P,P,ct.c_uint16]
files=[File(f) for f in ('output/A380-841.glb','build/cuts.glb','build/rotor.glb','build/anatomy.glb')]
base=len(files[0].meshes)
a=parts();g,idx=assignments(a)
def unit(v):return v/np.linalg.norm(v)
look=unit(np.array(args.angle))
U=unit(np.cross([0.,0.,1.],look));V=np.cross(look,U)
scale=args.scale
w=h=int(238*scale);W=H=w
center=np.array([35.,0,7.])
T=np.eye(4);T[:3,:3]=np.stack([scale*U,-scale*V,look]);T[:3,3]=[W*.5,H*.5,300]-T[:3,:3]@center
colors=['#f2eddb','#c0b59b','#aa8c54','#c48448','#69afbc','#9fd4db','#8c8be1','#98ddae','#99c3cb','#f296a3','#e7b5bb',
        '#fcf2d5','#bcb7a5','#c6a85b','#c69555','#4ea4af','#78c5d5','#a193dc','#98ddae','#99c3cb','#f296a3','#e7b5bb',
        '#ffb556','#66d0cd','#fecb66','#c38e52','#ac6a43','#ac6a43','#d2d2d2','#beb9f1','#c4e0ff','#80b791','#c6f5bf','#ff9263','#ff9263',
        '#98d494','#c7d322','#eea339','#e67677','#eb8fa1','#98ddae','#8983ed','#ffa731','#ee9586','#ee9586',
        '#eec689','#f0af79','#eec689','#f0af79','#eec689','#f0af79','#eec689','#f0af79']
colors+=['#cee9bc','#6f9481','#84986a','#f7dcb9','#f7dcb9','#f7dcb9','#f7dcb9']
assert len(colors)==len(g)
final=np.zeros((H,W),np.uint16);front=np.zeros((H,W),'f');sizes=np.zeros(len(g)+1,dtype='i')
pixels={}
checks=0
for k,row in enumerate(g):
    if args.show and row['code'] not in args.show.split(','):continue
    disp=factor(row,args.amount)*np.array(row['delta'])
    cache=out/('split-v2-'+str(k)+'-'+','.join(map(str,args.angle))+'-'+str(scale)+'.npz')
    if args.cache and cache.is_file():
        f=np.load(cache)
        x,y,z=f['x'],f['y'],f['z']
    else:
        ids=np.zeros_like(final);ds=np.zeros_like(front)
        for o,j in zip(a,idx):
            if k!=j:continue
            if 'study' in o:kind=2;mi=o['study']
            elif o['path'][0]=='Engines' and (o['path'][1].startswith('Fitted • ') or 'Engine' in o):kind=3;mi=o['mesh']
            else:
                mi=o['mesh'];kind=0 if mi<base else 1
                if kind:mi-=base
            mesh=files[kind];m=np.asarray(o.get('matrix',np.eye(4).ravel())).reshape(4,4).T
            trans=np.ascontiguousarray(T@m,dtype='f8')
            for prim in mesh.meshes[mi]['primitives']:
                xyz=mesh.get(prim['attributes']['POSITION'])
                tri=np.ascontiguousarray(mesh.get(prim['indices']),dtype='u4')
                project(tri.ctypes.data,len(tri),xyz.ctypes.data,len(xyz),trans.ctypes.data,W,H,ids.ctypes.data,ds.ctypes.data,k+1)
                checks+=len(tri)//3
        y,x=np.nonzero(ids);z=ds[y,x];x=x.astype('i4');y=y.astype('i4')
        if args.cache:np.savez(cache,x=x,y=y,z=z)
    dx,dy,dz=T[:3,:3]@disp
    x=x+int(round(dx));y=y+int(round(dy));z=z+dz
    assert np.all((x>=0)&(x<W)&(y>=0)&(y<H)),row['code']
    sizes[k+1]=len(z)
    if len(z):pixels[row['code']]=(np.asarray([x.min(),y.min()]),np.asarray([x.max(),y.max()]))
    closer=z>front[y,x]
    x=x[closer];y=y[closer]
    front[y,x]=z[closer];final[y,x]=k+1
if not args.show and not args.cache:assert checks==50214903,checks
hits=np.bincount(final.ravel(),minlength=len(g)+1)
seen=np.round(hits[1:]/np.maximum(1,sizes[1:])*100).astype(int)
visible=sorted([(pct,r['code']) for i,(pct,r) in enumerate(zip(seen,g)) if sizes[i+1]])
print('Below 40%',', '.join(k+' '+str(pct) for pct,k in visible if pct<40))
print('Fraction',round(hits[1:].sum()/sizes[1:].sum(),3))
pal=np.asarray([ImageColor.getrgb(c) for c in ['#24394d',*colors]],dtype='u1')
Y,X=np.nonzero(final)
bb=[X.min(),Y.min(),X.max()+1,Y.max()+1]
span=np.array(bb[2:])-bb[:2];width=max(span[0],span[1]/.575)/.917
mid=(np.array(bb[2:])+bb[:2])*.5
origin=center+U*(mid[0]-W/2)/scale-V*(mid[1]-H/2)/scale
print('Frame',origin.round(3),round(width/scale,3),'m')
cut=np.array([width*.5,width*.575*.5])
b=np.r_[mid-cut,mid+cut].round().astype(int)
if os.environ.get('BBOX'):
    for k,i in pixels.items():
        co=np.round((np.stack(i)-b[:2])*740/width).astype(int).ravel()
        print(k,*co)
pic=Image.fromarray(pal[final]).crop(tuple(b))
pic.thumbnail((1310,755),Image.Resampling.LANCZOS)
pic.save('qa/layout-'+args.name+'.png')
