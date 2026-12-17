"""Link the airborne model and fit the articulated mechanisms to that airframe."""
from pathlib import Path
from collections import Counter
import sys,os,importlib,json
import numpy as np
import bpy
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import airborne,studio,rig,presentation,gear_views,exhibition

aircraft=root/'output/In flight.blend'
target=(root/os.getenv('UNDERCARRIAGE','output/Landing gear.blend')).resolve()
rigs={'N':('nose_travel','NU • '),'W':('wing_travel','WU–'),'B':('body_travel','BU–')}
chosen=os.getenv('TRAVEL','NWB')
modules={tag:importlib.import_module(rigs[tag][0]) for tag in chosen}
assert set(modules)==set(rigs) or target.parent==root/'build'
bpy.ops.wm.read_factory_settings(use_empty=True)
data=bpy.data
context=bpy.context
installed=context.scene
gear_views.prepare(installed,43)
with data.libraries.load(str(aircraft),link=True) as (available,linked):
    wanted=('01    Aircraft • Cruise','02    Nose gear • Forward fold','03    Main gear • Wheels up','Daylight • High altitude')
    assert set(wanted)<=set(available.collections),set(wanted)-set(available.collections)
    linked.collections=list(wanted)
    assert 'Cruise • Cruise' in available.worlds,available.worlds
    linked.worlds=['Cruise • Cruise']
installed.world=linked.worlds[0]
original=linked.collections[:3]
lights=linked.collections[3]
for c in linked.collections:installed.collection.children.link(c)
installed.frame_set(1)
context.view_layer.update()
source={o.name:o for c in original for o in c.all_objects}
obs=[n for n in source if source[n].type=='MESH']
assert len(obs)==3424,len(obs)
print('Original',len(source),'objects',len(obs),'meshes',flush=True)
studio.paint()
gears={}
skipped=set()
for k,(mod,prefix) in rigs.items():
    c=bpy.data.collections.new('43  '+mod.split('_')[0].title()+' gear')
    installed.collection.children.link(c)
    c.color_tag={'N':'COLOR_03','W':'COLOR_04','B':'COLOR_06'}[k]
    gears[k]=c
    if k in modules:
        m=modules[k]
        m.build(source,c)
        removed={n for n in obs if m.replace(n)}
        assert removed and all(n.startswith(prefix) for n in removed),removed
        skipped|=removed
    for n in obs:
        if n.startswith(prefix) and n not in skipped:
            c.objects.link(source[n])
    body=[o for o in c.all_objects if o.type=='MESH']
    assert body
    for o in body:
        if not o.library:o['Gear system']=k
    print(k,len(body),'gear meshes',sum(len(o.data.loop_triangles) for o in body),'triangles',flush=True)
    context.window.scene=installed
    installed.frame_set(1)
    context.view_layer.update()
for c in original:installed.collection.children.unlink(c)
# Use local copies solely for the fixed structures intersected by the sweep.
modified={}
for name in obs:
    if name.startswith(tuple(p for mod,p in rigs.values())):continue
    ob=source[name]
    if not any(hasattr(m,'cuts') for m in modules.values()):continue
    regions=[]
    for m in modules.values():
        if hasattr(m,'cuts'):regions.extend(m.cuts(name) or [])
    if not regions:continue
    corners=np.asarray(ob.bound_box,dtype='f')
    matrix=np.asarray(ob.matrix_world,dtype='f')
    pts=corners@matrix[:3,:3].T+matrix[:3,3]
    low=pts.min(0);high=pts.max(0)
    regions=[r for r in regions if airborne.overlap(low,high,*map(np.asarray,r[1:3]))]
    if not regions:continue
    mesh=ob.data.copy()
    mesh.name='Gear clearance • '+mesh.name
    airborne.carve(mesh,ob.matrix_world,regions)
    if not len(mesh.polygons):
        modified[ob]=None;data.meshes.remove(mesh)
    else:
        copy=ob.copy();copy.data=mesh
        copy.name='Travel • '+name
        copy['Well source']=name
        modified[ob]=copy
    print('Recess',name,len(regions),flush=True)

def install(c,parent):
    if all(o not in modified for o in c.all_objects):
        parent.children.link(c);return
    branch=studio.collection(c.name,parent)
    branch.color_tag=c.color_tag
    for ob in c.objects:
        item=modified.get(ob,ob)
        if item:branch.objects.link(item)
    for sub in c.children:install(sub,branch)
install(original[0],installed.collection)
context.window.scene=installed
installed.frame_set(1);context.view_layer.update()
bench=gear_views.prepare(data.scenes.new('44'),44)
for k,folder in gears.items():
    # Keep just the suspension and retraction trains on the bench. Scene 43
    # keeps the door mechanisms and all pressure liners in place.
    cut=studio.collection(folder.name.replace('43 ','44 ',1),bench.collection)
    cut.color_tag=folder.color_tag
    for o in folder.all_objects:
        if gear_views.uncovered(o,k):cut.objects.link(o)
bench.world=exhibition.stage_world(installed.world,'Gear • Shop',(.03,.055,.089),.096)
sc={43:installed,44:bench}
rows={}
for k,s in sc.items():
    context.window.scene=s
    s.frame_set(1)
    context.view_layer.update()
    s['Assembly']='Three linked gear systems'
    rows[k]=gear_views.lenses(s,k)
    meshes=[o for o in s.objects if o.type=='MESH']
    labels=Counter(o['Gear tyre'] for o in meshes if 'Gear tyre' in o)
    for key in modules:assert labels[key]==dict(N=2,W=8,B=12)[key],labels
    if k==44:assert not [o for o in meshes if 'Gear leaf' in o]
    print(s.name,len(meshes),'meshes',len(rows[k]),'lenses',labels,flush=True)
context.window.scene=installed
handbook=gear_views.handbook(sc,True)
presentation.viewports(installed,handbook)
for image in data.images:
    if image.users and image.source=='FILE' and not image.library and not image.packed_file:image.pack()
for lib in data.libraries:
    assert not lib.is_missing
target.with_suffix('.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
if os.getenv('GEAR_SAVE','1')=='1':
    context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),relative_remap=True,compress=True)
    print('SAVED',target,target.stat().st_size,flush=True)
