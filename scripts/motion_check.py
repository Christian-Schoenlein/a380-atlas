"""Reopen the articulated companion with auto-execution disabled.
Exercise the linked aircraft, driver expressions, joints and cockpit inputs.
Optionally render demonstration frames in Cycles.
"""
from pathlib import Path
import bpy,sys,numpy as np,math,json,os,collections,time
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import kinematics,rig
s=bpy.context.scene
assert s.name=='A380 • Controls'
assert len(bpy.data.libraries)==1
lib=bpy.data.libraries[0]
assert lib.filepath.startswith('//') and not lib.is_missing,lib.filepath
assert s.frame_current==1 and s.frame_end==1320
assert len(s.timeline_markers)==29
assert not any(i.source=='FILE' and i.users and not i.packed_file for i in bpy.data.images)
assert len([o for o in s.objects if 'seat_id' in o])==509
ctrl=s.objects['A380   |   Controls']
assert ctrl==bpy.context.view_layer.objects.active and ctrl.select_get()
assert len(ctrl.keys())==51,len(ctrl.keys())
demo=s.objects['A380   |   Demonstration']
mov=[ob for ob in s.objects if 'Source object' in ob]
doors=[ob for ob in mov if 'leaf_id' in ob]
arms=[ob for ob in s.objects if 'Carrier' in ob]
fan=[ob for ob in mov if 'swept titanium airfoils' in ob.name]
grips=[ob for ob in mov if 'Thrust lever' in ob.name]
shapes=[o for o in mov if o.type=='MESH' and o.data.shape_keys]
sections=bpy.data.collections['05    Extended wing systems'].all_objects
print('Counts',len(s.objects),len(ctrl.keys()),len(doors),len(arms),len(fan),len(grips),len(shapes),len(sections),flush=True)
assert len(doors)==38 and len(fan)==4 and len(grips)==4 and len(arms)>300 and len(sections)==126
signals=[]
for owner in [*s.objects,*bpy.data.shape_keys,*bpy.data.lights]:
    if owner.animation_data:signals+=list(owner.animation_data.drivers)
def verify_drivers():
    failures=[(c.id_data.name,c.data_path,c.driver.expression) for c in signals if not c.is_valid or not c.driver.is_valid or not c.driver.is_simple_expression]
    if failures:print(failures[:5])
    assert not failures,len(failures)
assert len(signals)>1000
s.frame_set(1)
bpy.context.view_layer.update()
for ob in arms:assert ob.hide_render and ob.hide_viewport,(ob.name,ob.hide_render)
for ob in sections:assert ob.hide_render and ob.hide_viewport,ob.name
verify_drivers()
base={ob:ob.matrix_world.copy() for ob in doors+fan}
cat=json.loads((root/os.getenv('CATALOGUE','build/catalogue.json')).read_text())
rest={cat['items'][i]['name']:cat['items'][i].get('matrix') for i in cat['scenes']['01']['items']}
for ob,m in base.items():
    orig=rest[ob['Source object']]
    expected=np.asarray(orig).reshape(4,4).T if orig else np.eye(4)
    assert np.max(np.abs(np.array(m)-expected))<.0001,ob.name
print(len(signals),'native drivers',len(shapes),'deflected assemblies',flush=True)
def hand(**settings):
    for k,v in settings.items():ctrl[k.replace('_',' ')]=float(v)
    ctrl.update_tag();bpy.context.view_layer.update()
def check_doors():
    for o in doors:
        key=o['leaf_id']
        group='Freight doors' if key.startswith('C') else 'Passenger doors'
        angle=ctrl[key]+ctrl[group]+ctrl['Play example']*(demo[key]+demo[group])
        desired=kinematics.transform(key,angle)@base[o]
        diff=np.abs(np.array(o.matrix_world)-np.array(desired)).max()
        assert diff<.00004,(key,diff,angle,o.matrix_world,desired)
def prove():
    for f in [1,28,66,79,99,120,128,142,163,199,236,255,301,338,372,414,455,474,501,528,562,588,628,657,692,744,753,785,821,841,873,889,927,948,967,981,1008,1026,1072,1111,1166,1212,1245,1285,1320]:
        s.frame_set(f)
        verify_drivers()
        assert s.camera==max((m for m in s.timeline_markers if m.frame<=f),key=lambda m:m.frame).camera
        assert abs(s.view_settings.exposure-s.camera['exposure'])<.0001
        check_doors()
        meals=[o for o in s.objects if 'Service set' in o]
        assert len(meals)==14
        if f in (1026,1072,1111):assert all(not o.hide_render for o in meals)
        if f==1 or f>=1166:assert all(o.hide_render for o in meals)
        if f==474:
            assert all(not ob.hide_render and not ob.hide_viewport for ob in sections)
            assert all(abs(x.data.shape_keys.key_blocks[1].value)<.00001 for x in sections if x.data.shape_keys)
        if f==338:
            assert max(abs(k.value) for ob in shapes if 'Aileron 1' in ob.name for k in ob.data.shape_keys.key_blocks)>.19
        if f==255:
            for ob in fan:
                now=ob.matrix_world
                assert (now.translation-base[ob].translation).length<.0001
                assert np.max(np.abs(np.array(now)-np.array(base[ob])))>.001
        print(f,s.camera.name,round(demo['High lift'],2),round(demo['Spoilers'],2),flush=True)
    s.frame_set(1)
    hand(Play_example=0,Passenger_doors=.334,Freight_doors=.62,M1L=.24,C3=.33,High_lift=.735,Spoilers=.165,Thrust=.9,Steering=-1,Rudder=-.864,Elevator=.64,Ailerons=-.91,Fan_3=.25)
    verify_drivers();check_doors()
    assert abs(s.objects['Shaft • E3'].rotation_euler.x-math.pi*.5)<.0001
    assert abs(s.objects['Shaft • E1'].rotation_euler.x)<.0001
    assert all(not o.hide_render for o in arms)
    assert all(not o.hide_render for o in sections)
    for o in sections:
        key=o.data.shape_keys
        if key and sum(k.value for k in key.key_blocks[1:])<.001:raise AssertionError(o.name)
    view=bpy.context.evaluated_depsgraph_get()
    for ob in [*arms,*sections,*shapes]:
        e=ob.evaluated_get(view)
        assert np.isfinite(np.array(e.matrix_world)).all()
        assert np.isfinite(np.array(e.bound_box)).all()
    for k in list(ctrl.keys()):ctrl[k]=1. if k=='Play example' else 0.
    ctrl.update_tag();s.frame_set(1)
    verify_drivers();check_doors()
    print('Independent inputs and demonstration verified',flush=True)

if os.environ.get('CHECK','1')!='0':prove()
target=os.environ.get('FRAMES','')
if target:
    dest=root/os.getenv('DEST','qa/rig')
    dest.mkdir(parents=True,exist_ok=True)
    rig.configure(s,int(os.getenv('SAMPLES','10')))
    s.render.resolution_x=int(os.getenv('WIDTH','1000'))
    s.render.resolution_y=int(os.getenv('HEIGHT',round(s.render.resolution_x*.575)))
    s.cycles.adaptive_threshold=float(os.getenv('NOISE','.033'))
    s.render.image_settings.file_format='PNG'
    s.render.use_persistent_data=True
    dolly=os.getenv('CAMERA_MOVES','0')=='1'
    lenses={m.camera:m.camera.data.lens for m in s.timeline_markers}
    s.cycles.use_animated_seed=False
    for f in [int(a) for a in target.split(',')]:
        pic=dest/(str(f).zfill(4)+'.png')
        if pic.exists() and os.environ.get('RESUME')=='1':continue
        s.frame_set(f)
        if dolly:
            # Give the establishing shots and meal still lifes a quiet push-in.
            a=max(m.frame for m in s.timeline_markers if m.frame<=f)
            b=min([m.frame for m in s.timeline_markers if m.frame>f]+[s.frame_end+1])-1
            zoom={1:.056,720:-.046,1009:.096,1058:-.088,1103:.093,1150:.043,1230:.037}.get(a,0)
            fraction=(f-a)/max(1,b-a)
            s.camera.data.lens=lenses[s.camera]*(1+zoom*(fraction-.37))
        s.render.filepath=str(pic)
        bpy.ops.render.render(write_still=True)
        print('PROOF',f,s.camera.name,flush=True)
