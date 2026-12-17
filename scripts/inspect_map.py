"""Index the visible face at every point of the large 41.01 cutaway.
No edits to geometry. Align all four GLB libraries to the native Cycles
orthographic camera and verify that the lookup silhouette matches the plate.
"""
from pathlib import Path
import math,sys,os,ctypes as ct,json,subprocess
import numpy as np
from PIL import Image
from gltf_read import File
import argparse,hashlib
root=Path(__file__).resolve().parents[1]
os.chdir(root)
cfg=argparse.ArgumentParser()
cfg.add_argument('--width',type=int,default=24000)
args=cfg.parse_args()
W=args.width;H=round(W*.575)
stamp=Path('build/inspection')
stamp.mkdir(exist_ok=True,parents=True)
src=Path('scripts/inspect_map.cpp')
binary=stamp/'pick.so'
if not binary.exists() or binary.stat().st_mtime<src.stat().st_mtime:
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',str(src),'-o',str(binary)],check=True)
lib=ct.CDLL(str(binary));P=ct.c_void_p
project=lib.project
project.restype=None
project.argtypes=[P,ct.c_int,P,ct.c_int,P,ct.c_int,ct.c_int,P,P,ct.c_uint16]
cat=json.load(open('build/catalogue.json'))['items']
cut=json.load(open('build/anatomy.json'));chapter=cut['scenes']['41']
via=json.load(open('build/web/manifest.json'))
target=via['scenes']['41']['items']
assert len(chapter['items'])==len(target)<65535
files=[File(f) for f in ('output/A380-841.glb','build/cuts.glb','build/rotor.glb','build/anatomy.glb')]
base=len(files[0].meshes)
camera=chapter['cameras'][0]
assert camera['name']=='Nose to tail' and camera['ortho']>0.
view=np.linalg.inv(np.array(camera['world']).reshape(4,4).T)
zoom=W/camera['ortho']
lens=np.array([[zoom,0.,0.,W*(.5-camera['sx'])],[0.,-zoom,0.,H*.5+W*camera['sy']],[0.,0.,1.,384.],[0,0,0,1.]])
camera_matrix=lens@view
ids=np.zeros((H,W),dtype='<u2')
Z=np.zeros((H,W),dtype='f')
out=[];total=0
for position,p in enumerate(chapter['items']):
    q=cut['items'][p]
    if 'base' in q:
        ob=cat[q['base']];idx=ob['mesh']
        kind=0 if idx<base else 1
        if kind:idx-=base
    else:
        ob=q
        if 'study' in q:kind=2;idx=q['study']
        else:kind=3;idx=q['mesh']
    file=files[kind]
    name=ob['name']
    assert via['items'][target[position]]['name']==name
    out.append(name)
    m=np.asarray(ob['matrix']).reshape(4,4).T if 'matrix' in ob else np.eye(4)
    T=np.ascontiguousarray(camera_matrix@m,dtype='f8')
    for primitive in file.meshes[idx]['primitives']:
        xyz=file.get(primitive['attributes']['POSITION'])
        triangles=np.ascontiguousarray(file.get(primitive['indices']),dtype='u4')
        project(triangles.ctypes.data,len(triangles),xyz.ctypes.data,len(xyz),T.ctypes.data,
                W,H,ids.ctypes.data,Z.ctypes.data,position+1)
        total+=len(triangles)//3
assert total==chapter['placed'],(total,chapter['placed'])
del Z
counts=np.zeros(len(out)+1,dtype='i8')
for y in range(0,H,128):counts+=np.bincount(ids[y:y+128].ravel(),minlength=len(counts))
print('Camera',camera['name'],'faces',total,'triangles in',len(out),'placements',flush=True)
print('Pixels',W,H,'visible parts',np.count_nonzero(counts[1:]),'occupied',counts[1:].sum(),flush=True)
ids.tofile(stamp/f'index-{W}.bin')
art=Image.open('output/4K/41 Nose to tail.png').convert('RGB')
width,height=art.size
xx=((np.arange(width)+.5)*W/width).astype('i4').clip(max=W-1)
yy=((np.arange(height)+.5)*H/height).astype('i4').clip(max=H-1)
mini=ids[yy[:,None],xx]
colors=np.random.default_rng(42).integers(58,256,(len(out)+1,3),dtype='u1')
colors[0]=[38,61,79]
Image.fromarray(colors[mini]).resize((1600,920),Image.Resampling.LANCZOS).save('qa/plate-identities.png')
pixels=np.asarray(art,dtype='i2')
bg=np.round(np.median(pixels[:60],axis=(0,1)))
solid=(np.abs(pixels-bg).max(axis=-1)>9)
agree=(solid&(mini>0)).sum()/(solid|(mini>0)).sum()
print('Colour foreground vs geometry mask. Intersection over union',round(agree,5))
assert agree>.92,agree
record={'resolution':[W,H],'triangles':int(total),'partNames':out,'counts':counts[1:].tolist(),
        'occupied':int(counts[1:].sum()),'visible':int(np.count_nonzero(counts[1:])),
        'digest':hashlib.sha256(ids).hexdigest(),'silhouetteAgreement':round(agree,6)}
(stamp/f'index-{W}.json').write_text(json.dumps(record,ensure_ascii=False))
