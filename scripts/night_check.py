"""Verify the linked night controls, test each class and photograph the flight."""
import bpy,sys,os,json,math,collections
from pathlib import Path
import numpy as np
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig
s=bpy.context.scene
assert s.name=='A380 • Night flight'
for l in bpy.data.libraries:
    print('Link',l.filepath,'indirect',l.parent is not None,flush=True)
    assert not l.is_missing
    if not l.parent:assert l.filepath.startswith('//'),l.filepath
assert not any(i.source=='FILE' and i.users and not i.packed_file for i in bpy.data.images)
assert s.frame_current==1 and s.frame_end==len(s.timeline_markers)
master=s.objects['A380   |   Cabin and flight lighting']
assert len(master.keys())==19 and master.select_get()
by_code={o['Place']:o for o in s.objects if o.type=='LIGHT' and 'Station' in o}
seats={o['seat_id']:o for o in s.objects if 'seat_id' in o}
assert len(by_code)==len(seats)==509 and set(by_code)==set(seats)
leds=[o for o in s.objects if o.name.startswith('Lens • ') and o.type=='MESH']
assert len(leds)==525,len(leds)
names=[m.name for m in bpy.data.materials if m.name.startswith('IFE •')]
print('IFE',names)
count_initial=sum(o.data.energy>0 for o in by_code.values())
assert count_initial==30,count_initial
def edit(o,k,v):
    o[k]=float(v)
    o.update_tag()
    bpy.context.view_layer.update()
for key in ('1A','14D','52G','71A','99E'):
    light=by_code[key];lens=s.objects['Lens • '+key];d=light['Dimmer']
    edit(light,'Dimmer',1.)
    assert light.data.energy>.1 and lens.color[3]>.95,(key,light.data.energy,lens.color[3])
    edit(light,'Dimmer',.0)
    assert light.data.energy<.001 and lens.color[3]<.001
    edit(light,'Dimmer',d)
edit(master,'Reading',0.)
assert max(l.data.energy for l in by_code.values())<.0001
edit(master,'Reading',1.)
assert sum(o.data.energy>0 for o in by_code.values())==count_initial
drivers=[]
for data in [*s.objects,*bpy.data.lights,*[x.node_tree for x in [*bpy.data.materials,s.world] if x.node_tree and x.library is None]]:
    if ad:=data.animation_data:
        for f in ad.drivers:
            assert f.driver.is_valid and f.driver.is_simple_expression,(data.name,f.data_path,f.driver.expression)
            drivers.append(f)
print('Dimmer response verified',len(drivers),'drivers',len(s.objects),'objects',len(by_code),'seat lamps',flush=True)
markers=sorted(s.timeline_markers,key=lambda m:m.frame)
for i,m in enumerate(markers,1):
    s.frame_set(i)
    assert m.frame==i and s.camera==m.camera and s.camera.name.endswith(m.name.split(' • ')[-1])
    assert abs(s.view_settings.exposure-s.camera['exposure'])<.001
s.frame_set(1)
print('Verified',len(markers),'views. Aircraft lights',sum(o.type=='LIGHT' for o in s.objects),flush=True)
if os.getenv('MOUNT_CHECK'):
    scene_objs=list(s.objects)
    dp=bpy.context.evaluated_depsgraph_get()
    for k,obj in by_code.items():
        p=obj.matrix_world.translation.copy()
        q=Vector(obj['Aim'])
        ok,_,_,_,ob,_=s.ray_cast(dp,p,(q-p).normalized(),distance=(q-p).length)
        assert not ok,(k,ob.name)
    print('All 509 lamp centres pass against installed geometry.',flush=True)
def setting():
    for item in filter(None,os.getenv('TUNE','').split(',')):
        k,value=item.split('=')
        edit(master,k,float(value))
setting()
frames=os.getenv('FRAMES','')
if frames:
    dest=Path(os.getenv('DEST','qa/night'))
    dest.mkdir(exist_ok=True,parents=True)
    rig.configure(s,int(os.getenv('SAMPLES','16')))
    s.render.resolution_x=int(os.getenv('WIDTH','1000'))
    s.render.resolution_y=int(os.getenv('HEIGHT',round(s.render.resolution_x*.575)))
    s.cycles.adaptive_threshold=float(os.getenv('NOISE','.038'))
    if os.getenv('A380_CPU')=='1':s.cycles.device='CPU'
    s.render.use_persistent_data=True
    for i in (range(1,len(markers)+1) if frames=='all' else map(int,frames.split(','))):
        s.frame_set(i)
        output=dest/(('27 '+s.camera.name.split(' • ')[-1]+'.png') if os.getenv('LIBRARY')=='1' else f'{i:02d}.png')
        if os.getenv('RESUME')=='1' and output.exists():continue
        tmp=output.with_name('.'+output.stem+'-part.png')
        s.render.filepath=str(tmp)
        if os.getenv('EV'):s.view_settings.exposure+=float(os.getenv('EV'))
        bpy.ops.render.render(write_still=True)
        tmp.replace(output)
        print('Night',i,s.camera.name,s.view_settings.exposure,flush=True)
