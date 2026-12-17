"""Slice scene 01 directly from Blender using the membership tags in scene 45.

The x coordinate is measured aft in metres from the tip. Use original seat
origins, frame stations and added samples spanning nose, tail and powerplants.
The browser receives only compressed intersections, indexed by source object.
"""
from pathlib import Path
import math,sys,os,ctypes as ct,json,subprocess,zlib,hashlib
import numpy as np
import bpy
root=Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root/'src'))
from separation import define,FAMILIES

dest=Path(os.environ.get('LINES_FOLDER','build/native-cuts'))
dest.mkdir(parents=True,exist_ok=True)
src=Path('scripts/station_lines.cpp')
libfile=dest/'intersect.so'
if not libfile.exists()or libfile.stat().st_mtime<src.stat().st_mtime:
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',
                    str(src),'-o',str(libfile)],check=True)
lib=ct.CDLL(str(libfile.resolve()))
I,P=ct.c_int,ct.c_void_p
for k,returns,args in [('begin_sections',None,[P,I,ct.c_double]),('add_faces',None,[P,I,P,P,I,I]),
                         ('segments',I,[I,P]),('copy_lines',None,[I,P])]:
    fn=getattr(lib,k)
    fn.argtypes=args
    fn.restype=returns
groups=list(define().values())
items=[]
slots={}
def at(mm):
    return slots.setdefault(mm,dict(mm=mm))
scenes={int(s.name[:2]):s for s in bpy.data.scenes}
master=scenes[1]
bpy.context.window.scene=master
master.frame_set(1)
bpy.context.view_layer.update()
order=sorted((o for o in scenes[45].objects if 'Source part'in o),key=lambda ob:(ob.parent['Assembly ID'],ob['Assembly offset']))
for ref in order:
    ob=master.objects[ref['Source part']]
    assert ob.type=='MESH'and ob.data==ref.data and not ob.modifiers,ob.name
    group=ref.parent['Assembly ID']
    pose=np.asarray(ob.matrix_world,dtype=np.float64,order='C')
    name=ob.name
    if 'station_mm'in ob:
        mm=ob['station_mm']-7330
        fr=str(ob.get('frame',ob.get('flight_frame')))
        assert at(mm).setdefault('frame',fr)==fr and fr!='None'
    if 'seat_id'in ob:
        mm=round(pose[0,3]*1000)
        seat=ob['seat_id']
        at(mm).setdefault('seats',[]).append(seat)
        name=seat+' · '+ob['travel_class']
    items.append((name,group,ob.data,pose))
assert len(items)==4250 and max(g for n,g,id,t in items)==59
assert sum('frame'in d for d in slots.values())==94
assert sum(len(d.get('seats',()))for d in slots.values())==509
for mm in [55,253,480,761,1030,1240,2380,2810,4700,7540,10480,12450,17625,24064,
           30650,33160,38170,44850,49605,54100,55780,58910,61290,67100,69460,70150,71010,71535,72100,72618]:
    at(mm)
for mm in range(57395,72301,590):
    if min(abs(mm-f)for f in slots)>.18*1000:at(mm)
ordered=[slots[q]for q in sorted(slots)]
xs=np.array([p['mm']*.001 for p in ordered],dtype='d')
depth=2.3
template=json.loads(Path('assets/station_stops.json').read_text())
assert len(ordered)==len(template['stations']) and depth==template['depth']
for live,stored in zip(ordered,template['stations']):
    assert live['mm']==stored['mm'] and live.get('frame')==stored.get('frame')
    assert set(live.get('seats',()))==set(stored.get('seats',()))
    if 'seats'in live:live['seats']=stored['seats']
lib.begin_sections(xs.ctypes.data,len(xs),depth)
print('Indexing',len(items),'mesh placements at',len(xs),'planes',flush=True)
total=0
for i,(name,group,mesh,t)in enumerate(items):
    xyz=np.empty((len(mesh.vertices),3),dtype='f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    triangles=np.empty(len(mesh.loop_triangles)*3,dtype='i4')
    mesh.loop_triangles.foreach_get('vertices',triangles)
    lib.add_faces(xyz.ctypes.data,len(xyz),t.ctypes.data,triangles.ctypes.data,len(triangles),i)
    total+=len(triangles)//3
    if not i%500:print(i,total,flush=True)
assert total==50214903
count=size=0
allparts=set()
bounds=np.zeros(3,dtype='d')
for j,rec in enumerate(ordered):
    length=lib.segments(j,bounds.ctypes.data)
    assert length and bounds[0]>0,(length,bounds,rec)
    reach,z0,z1=bounds
    rec['width']=round(max(11.,math.ceil((reach+.13)*4)*.5),4)
    rec['height']=max(12,math.ceil(z1+.47))
    rec['base']=-.24
    assert z0>rec['base']
    raw=np.empty((length,5),dtype='<i4')
    lib.copy_lines(j,raw.ctypes.data)
    assert (raw[:,0][1:]>=raw[:,0][:-1]).all()
    assert abs(raw[:,1::2]).max()<=3987620 and raw[:,2::2].max()<=2410010 and raw[:,2::2].min()>=-2
    keys=list(map(int,np.unique(raw[:,0])))
    allparts.update(keys)
    for seat in rec.get('seats',()):
        assert any(items[q][0].startswith(seat+' · ')for q in keys),(rec,seat)
    rec['segments']=length
    rec['objects']=len(keys)
    # Delta rows and byte shuffle preserve 0.01 mm resolution, even at the tips.
    delta=raw.copy()
    np.subtract(raw[1:],raw[:-1],out=delta[1:])
    binary=np.ascontiguousarray(delta.view('u1').T).tobytes()
    compressed=zlib.compress(binary,6)
    (dest/('%05d.z'%rec['mm'])).write_bytes(compressed)
    rec['hash']=hashlib.sha256(raw.tobytes()).hexdigest()
    count+=length;size+=len(compressed)
catalogue=dict(units_per_m=100000,stations=ordered,groups=[[g['title'],g['family']]for g in groups],families=list(FAMILIES),
            parts=[[n,g]for n,g,k,t in items],depth=depth,triangles=total,segments=count,visible=len(allparts))
(dest/'index.json').write_text(json.dumps(catalogue,ensure_ascii=False,indent=2))
# Register the plate extents once. Pixel rendering and section vectors stay
# independent so a finer vector encoding can reuse checked Cycles images.
plate_folder=Path('build/stations')
plate_folder.mkdir(parents=True,exist_ok=True)
crop=plate_folder/'index.json'
fields=('mm','width','height','base')
spec=[{k:row[k]for k in fields}for row in ordered]
if crop.exists():
    old=json.loads(crop.read_text())
    assert spec==[{k:row[k]for k in fields}for row in old['stations']] and old['depth']==depth
else:
    crop.write_text(json.dumps(dict(depth=depth,stations=spec),indent=2))
print('Planes',len(xs),'segments',count,'compressed bytes',size,'distinct parts',len(allparts))
print('Peak',max(q['segments']for q in ordered),'minimum',min(q['segments'] for q in ordered))
print('At 108 px per metre',round(sum(d['width']*d['height']*108**2 for d in ordered)/1.e6),'megapixels')
