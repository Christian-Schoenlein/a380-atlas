"""Fresh Blender import and independent geometric checks for Departure.glb."""
from pathlib import Path
import bpy,math,sys,os,json
import numpy as np
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
from gltf_read import File
import air_study,rig
study=os.getenv('FLY_DATA','build/flight50')
meta=json.loads(Path(study+'.json').read_text())
raw=np.load(study+'.npz')
file=Path(os.getenv('FLY_GLB','output/Portable/Departure.glb')).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
ctx=bpy.context;s=ctx.scene;s.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(file),import_pack_images=True)
ctx.view_layer.update()
shots=sorted([o for o in s.objects if o.type=='CAMERA'],key=lambda o:o.name)
meshes=[o for o in s.objects if o.type=='MESH']
classes=Counter(o['travel_class'] for o in meshes if 'seat_id'in o)
tri=sum(len(o.data.loop_triangles) for o in meshes)
print('Loaded',len(meshes),'placements',tri,'triangles',len(shots),'cameras',len(bpy.data.actions),'actions.',classes,flush=True)
assert classes=={'Economy':371,'Premium Economy':52,'Business':78,'First':8}
assert len(shots)==14 and len(bpy.data.actions)==1
records=meta['items']
indices=[j for j,n in enumerate(records) if 'mesh'in n]
assert len(indices)==len(meshes) and tri==sum(records[j]['triangles']for j in indices)
names=[records[i]['name']for i in indices]
missing=[n for n in names if n not in s.objects]
assert not missing,(len(missing),missing[:4])
ob=[s.objects[n]for n in names]
model=File(file)
node={n['name']:n for n in model.doc['nodes']if 'mesh'in n}
zup=np.array([[1.,0.,0.,0.],[0.,0.,-1.,0.],[0.,1.,0.,0.],[0.,0.,0.,1.]])
def extent(v):return np.array([v.min(0),v.max(0)])
def read(vertices):
    v=np.empty((len(vertices),3),dtype='f')
    vertices.foreach_get('co',v.ravel())
    return v
confirmed=set();peak=0.;keys=0;dynamic=[]
ref=raw['weights']
datums=0
for i,o in zip(indices,ob):
    item=node[o.name]
    data=item['mesh']
    if data in confirmed:continue
    confirmed.add(data)
    blocks=model.meshes[data]['primitives']
    src=np.concatenate([model.get(p['attributes']['POSITION'])for p in blocks])
    coords=read(o.data.vertices)
    d=np.abs(extent(src@zup[:3,:3].T)-extent(coords)).max()
    peak=max(peak,float(d))
    assert d<.00002,(o.name,d)
    if 'shapes'in records[i]:
        a,n=records[i]['shapes']
        basis=ref[:,a:a+n].astype('d')
        lo=basis.min(0).clip(max=0)
        hi=basis.max(0).clip(min=0)
        bias=np.where(abs(lo)>hi,hi,lo)
        steps=np.where(abs(lo)>hi,lo-hi,hi-lo)
        extra=int(np.any(bias))
        datums+=extra
        assert len(o.data.shape_keys.key_blocks)==n+1+extra
        dynamic.append((o,a,n,steps,bias,extra))
        keys+=n
assert len(confirmed)==len(model.meshes) and keys==meta['keyTotals'][-1]
print('Meshes',len(confirmed),'maximum local extent error',peak,'shape channels',keys,flush=True)
checks=raw['checks'];expected=raw['truth'][:,indices];hidden=raw['invisible'][:,indices]
count=values=0;worst=ws=0.;bad=''
for j,f in enumerate(checks):
    s.frame_set(int(f)-1)
    mat=np.array([o.matrix_world for o in ob])@zup
    off=np.abs(np.linalg.det(mat[:,:3,:3]))<1.e-10
    assert np.array_equal(off,hidden[j]),(f,np.flatnonzero(off!=hidden[j])[:5])
    d=np.abs(mat-expected[j]).max((1,2))
    d[off]=0.
    count+=int((~off).sum())
    if d.max()>worst:
        worst=float(d.max());bad=names[d.argmax()]+' at '+str(f)
    for o,a,n,steps,bias,extra in dynamic:
        value=np.array([b.value for b in o.data.shape_keys.key_blocks[1:]])
        assert value.min()>=-.00001 and value.max()<=1.00001
        if extra:assert abs(value[-1]-1)<.00001,o.name
        e=np.abs(value[:n]*steps+bias-ref[f-1,a:a+n]).max()
        if e>ws:ws=float(e);keypart=o.name
        values+=n
print('Imported',count,'transforms, peak',worst,bad,values,'weights, peak',ws,flush=True)
assert worst<.00015 and ws<.0001,(bad,ws,keypart if ws else '')
report=dict(meshes=len(confirmed),placements=len(indices),cameras=len(shots),animation_count=len(bpy.data.actions),triangles=tri,
    seat_classes=dict(classes),local_extent_error=peak,frames=len(checks),transform_count=count,transform_error=worst,
    maximum_at=bad,weight_count=values,weight_error=ws,datum_targets=datums)
Path(study+'-import.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
if os.getenv('PROOF'):
    dest=Path(os.getenv('IMPORT_VIEWS','qa/flight-glb'));dest.mkdir(parents=True,exist_ok=True)
    air_study.daylight(s);rig.configure(s,9);s.view_settings.look='AgX - High Contrast'
    s.render.use_persistent_data=True
    for i in [1,3,4,7,9,13,14]:
        shot=meta['cameras'][i-1];cam=shots[i-1]
        cam.data.clip_start=.025;cam.data.clip_end=1600
        assert cam.name.endswith(shot['name'])
        s.frame_set(shot['native']-1)
        rig.render(s,cam,dest/f'{i:02}.png',width=900,samples=8,exposure=shot['ev'])
    s.render.use_persistent_data=False
print('Departure reimport passed.',flush=True)
