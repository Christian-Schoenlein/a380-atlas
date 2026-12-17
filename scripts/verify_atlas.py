"""File-only checks for the all-in-one model. Exercises every scene after reopening."""
from pathlib import Path
import math,bpy,sys,os,json
import numpy as np
from mathutils import Vector
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import rig
d=bpy.data
full=os.getenv('EXTENSIVE')=='1'
def read(p):return json.loads(Path(p).read_text())
def times(total,step):
    return range(1,total+1) if full else sorted({1,total,*range(1,total+1,step)})
def log(*a):print(*a,flush=True)
def switch(s):
    bpy.context.window.scene=s
    bpy.context.view_layer.update()
    assert s.frame_current==1 and s.camera and s.camera.name in s.objects
    assert s.camera.data.clip_start>0 and s.camera.data.clip_end>100
assert not d.libraries[:] and not any(o.is_missing for o in d.objects)
assert all(i.packed_file for i in d.images if i.users and i.source=='FILE')
assert not any(f.filepath not in ('<builtin>','') and not f.packed_file for f in d.fonts if f.users)
assert not any(t.use_module for t in d.texts)
logs={n.name:n for n in d.texts}
assert {'00   START HERE','01   CAMERA INDEX','02   REFERENCES','03   SEATS','04   MECHANISMS','05   FLIGHT AND CABINS'}<=logs.keys()
assert not any('.blend' in n.as_string() for n in d.texts if n.name!='02   REFERENCES')
sc={int(s.name[:2]):s for s in d.scenes}
expected_scenes=int(os.getenv('EXPECT_SCENES','50' if '12   DEPARTURE'in logs else '49' if '11   COMPLETE RIG' in logs else '48' if '10   WORKSHOP' in logs else '47' if '09   FULL-LENGTH BEDS' in logs else '45' if '08   EXPLODED VIEW' in logs else '44' if '07   LANDING GEAR' in logs else '42'))
all_ids=set(range(1,expected_scenes+1))
log('Reopened',len(d.scenes),'of',expected_scenes,'scenes. Missing',sorted(all_ids-sc.keys()))
assert len(sc)==len(d.scenes) and all_ids==sc.keys(),[s.name for s in d.scenes]
assert bpy.context.scene==sc[1]
layout=next(a for a in d.screens['Layout'].areas if a.type=='VIEW_3D').spaces.active
assert layout.camera==sc[1].camera and layout.camera.name=='Hero'
assert layout.region_3d.view_perspective=='CAMERA' and layout.shading.color_type=='MATERIAL'
log('Offline',d.filepath,len(sc),'scenes',len(d.objects),'objects',len(d.meshes),'meshes',sum(1 for i in d.images if i.packed_file),'packed images')
master=read('output/A380-841.json')
flight=read('output/In flight.json')
night=read('build/night.json')
plan={int(s[:2]):a for s,a in master.items()}|{23+int(s[:2]):a for s,a in flight.items()}|{27:night['cameras']}
table=[]
expected=Counter({'First':8,'Business':78,'Premium Economy':52,'Economy':371})
for k,s in sorted(sc.items()):
    switch(s)
    meshes=[o for o in s.objects if o.type=='MESH']
    count=sum(len(o.data.loops)-2*len(o.data.polygons) for o in meshes)
    cams=sum(o.type=='CAMERA' for o in s.objects)
    lights=sum(o.type=='LIGHT' for o in s.objects)
    if k==1:
        studio={o for c in s.collection.children if c.name.startswith(('Studio','Views')) for o in c.all_objects}
        ship=[o for o in meshes if o not in studio]
        placed=sum(len(o.data.loops)-2*len(o.data.polygons) for o in ship)
        if 42 in sc:
            assert len(ship)>4180 and placed>49000000,(len(ship),placed)
            assert len({m.data for m in ship})>2300
        else:
            assert len(ship)==3426 and placed==40945399,(len(ship),placed)
            assert len({m.data for m in ship})==2228
        log('Aircraft only',len(ship),placed,'triangles outside the stage')
        assert sc[1].objects['71A'].get('seat_id')=='71A'
    if k in (24,25):assert len(meshes)==3424 and count==41091577
    if k in (27,32,36):assert count==night['placed'] and lights==749,(count,lights)
    if k in (1,24,25,27,28,29,30,31,32,33,34,35,36,43,45,46,47,48,49,50):
        places=[o for o in meshes if 'seat_id' in o]
        assert len(set(o['seat_id'] for o in places))==509
        assert Counter(o['travel_class'] for o in places)==expected
    if k in plan:
        markers=sorted(s.timeline_markers,key=lambda m:m.frame)
        assert len(plan[k])==len(markers)==s.frame_end
        for n,(m,known) in enumerate(zip(markers,plan[k]),1):
            s.frame_set(n)
            assert m.frame==n==known['frame'] and s.camera==m.camera and s.camera.name in s.objects
            assert np.isfinite(np.array(m.camera.matrix_world)).all()
            assert abs(s.view_settings.exposure-known['ev'])<.003
            if 'camera' in known:assert m.camera.name==known['camera'],(n,known,m.camera.name)
            else:assert m.camera.name.endswith(known['name']),(n,known['name'],m.camera.name)
        s.frame_set(1)
    table.append(dict(scene=s.name,meshes=len(meshes),triangles=count,cameras=cams,lamps=lights,frames=s.frame_end))
    log(s.name,len(meshes),'meshes',count,'triangles',cams,'cameras',lights,'lights')
log('Display scenes',sum(len(q) for q in plan.values()),'cameras and exposures checked')
if 37 in sc:
    import rotor_check
    assert len(sc) in (40,42,44,45,47,48,49,50)
    rotor_check.check(sc,full)
if 42 in sc:
    import section_check
    section_check.fitted(sc,full,os.getenv('MEASURE'))
    section_check.clearance(sc[42])
    import spinner_fit
    spinner_fit.check(sc[42],9 if full else 2,True)
if 43 in sc:
    import travel_check
    assert '07   LANDING GEAR' in logs
    travel_check.verify(sc,full)
if 45 in sc:
    import layout_check
    assert '08   EXPLODED VIEW' in logs
    layout_check.check(sc,full)
if 47 in sc:
    from turndown_test import audit
    from berths import plan as sleep_plan,pillow
    assert '09   FULL-LENGTH BEDS' in logs
    for k in (46,47):
        s=sc[k];switch(s)
        o={q['seat_id']:q for q in s.objects if 'Bed axis, metres' in q}
        assert len(o)==86
        assert all(q.data==sc[46].objects['Bed • '+i].data for i,q in o.items())
        assert len(s.timeline_markers)==s.frame_end==102
        specs=list(sleep_plan())
        for n,m in enumerate(sorted(s.timeline_markers,key=lambda m:m.frame),1):
            s.frame_set(n)
            assert m.frame==n and s.camera==m.camera and s.camera.name.endswith(m.name)
            assert abs(s.view_settings.exposure-s.camera['exposure'])<.003
            if n>16:
                bed=specs[n-17]
                eye,aim,lens=pillow(bed)
                assert s.camera['View from']==bed.station and abs(s.camera.data.lens-lens)<1e-5
                assert (Vector(eye)-s.camera.matrix_world.translation).length<.000005
                assert ((Vector(aim)-Vector(eye)).normalized()-s.camera.matrix_world.to_quaternion()@Vector((0,0,-1))).length<.00001
        s.frame_set(1)
        if full:
            folder=os.getenv('BED_AUDIT','qa')
            audit(s,o,True,str(Path(folder)/('Beds '+str(k)+'.json')))
if 48 in sc:
    import workshop,workshop_fit,viewdepth
    assert '10   WORKSHOP' in logs
    s=sc[48]
    switch(s)
    groups=json.loads(s[workshop.KEYS])
    assert groups.keys()==workshop.TITLES.keys()
    ctrl=s.objects[workshop.CTL];bus=s.objects[workshop.BUS]
    assert ctrl.select_get() and bpy.context.view_layer.objects.active==ctrl
    assert len(bus.keys())==16 and ctrl['Play']==1.
    absent=set(json.loads(s['Workshop / removed']))
    assert not absent.intersection(s.objects.keys())
    assert all(o.name in s.objects for o in sc[1].objects if o.type=='MESH' and o.name not in absent)
    assert s.frame_end==workshop.PERIOD*len(s.timeline_markers) and s.render.fps==24
    assert sc[1].camera.data.clip_start>5.
    w=sorted(s.timeline_markers,key=lambda m:m.frame)
    assert w[0].frame==1 and {m.camera['System']for m in w}=={'all',*groups}
    for i,m in enumerate(w):
        assert m.frame==1+i*workshop.PERIOD
        for offset in (0,48,96,144,191):
            s.frame_set(m.frame+offset)
            assert m.camera==s.camera and abs(m.camera['exposure']-s.view_settings.exposure)<.00025
            assert np.isfinite(np.array(m.camera.matrix_world)).all()
    s.frame_set(1)
    if full:
        os.environ['STRICT']='1'
        workshop_fit.run(s)
    else:
        for i,k in enumerate(bus.keys()):ctrl[k]=(i+1)/len(bus.keys())
        ctrl['Play']=0.;ctrl.update_tag();bpy.context.view_layer.update()
        assert max(abs(bus[k]-ctrl[k])for k in bus.keys())<.00001
        for k in bus.keys():ctrl[k]=1.
        ctrl['Play']=1.;ctrl.update_tag();bpy.context.view_layer.update()
    assert s.frame_current==1 and ctrl['Play']==1.
    log('Workshop checked',len(w),'lenses,',len(bus.keys()),'native controls')
if 49 in sc:
    import airliner_check
    assert '11   COMPLETE RIG' in logs
    airliner_check.check(sc,full)
if 50 in sc:
    import formation_fit
    assert '12   DEPARTURE'in logs
    formation_fit.check(sc,full)
seats=read('output/Seat views.json')
for k in range(29,33):
    s=sc[k];switch(s);assert len(s.timeline_markers)==s.frame_end==509
    stop=set(times(509,14))
    for m in s.timeline_markers:
        eye=seats[m.name]
        assert eye['frame']==m.frame and m.camera['Seated at']==m.name
        assert np.linalg.norm(np.array(m.camera.matrix_world.translation)-eye['eye'])<1e-5
        forward=m.camera.matrix_world.to_quaternion()@Vector((0,0,-1))
        assert np.linalg.norm(np.array(forward)-eye['direction'])<1e-5
        if m.frame in stop:
            s.frame_set(m.frame)
            assert s.camera==m.camera and abs(s.camera.data.lens-eye['lens'])<.001
    s.frame_set(1)
    log(s.name,'509 camera positions and',len(stop),'evaluated markers')
walk=read('build/walk_path.json')['positions']
for k in range(33,37):
    s=sc[k];switch(s)
    assert len(s.timeline_markers)==14 and s.frame_end==len(walk)==2301
    assert s.camera==sc[33].camera and s.render.fps==24
    frames=times(len(walk),37)
    for j in frames:
        s.frame_set(j)
        x,y,z,yaw,pitch=walk[j-1]
        cam=s.camera.matrix_world
        assert (cam.translation-Vector((x,y,z))).length<.00001
        v=Vector((math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch)))
        assert (cam.to_quaternion()@Vector((0,0,-1))-v).length<.00001
    s.frame_set(1)
    log(s.name,len(frames),'positions and directions')
s=sc[27];switch(s)
dark=s.objects['A380   |   Cabin and flight lighting']
assert len(dark.keys())==19 and dark.select_get() and bpy.context.view_layer.objects.active==dark
bulbs={o['Place']:o for o in s.objects if o.type=='LIGHT' and 'Station' in o}
assert len(bulbs)==509
def change(key,value):
    dark[key]=float(value);dark.update_tag();bpy.context.view_layer.update()
assert sum(o.data.energy>0 for o in bulbs.values())==30
change('Reading',0)
assert max(o.data.energy for o in bulbs.values())<.0001
change('Reading',1)
assert sum(o.data.energy>0 for o in bulbs.values())==30
assert bulbs['71A'].data.energy>0 and s.objects['Lens • 71A'].color[3]>.95
s=sc[28];switch(s)
master=s.objects['A380   |   Controls']
assert len(master.keys())==51 and master.select_get() and bpy.context.view_layer.objects.active==master
assert s.frame_end==1320 and s.render.fps==24 and len(s.timeline_markers)==29
assert len(s.objects)==8583
lookups=Path('build/atlas-aliases.json')
if lookups.exists() and not os.getenv('IGNORE_IDS'):
    alias=read(lookups)['28']
    truth=np.load('build/poses.npz')
    seq=truth['frames']
    names=truth['names'].tolist()
    targets=[s.objects[alias.get(n,n)] for n in names]
    assert len(targets)==3570
    stops=set(times(s.frame_end,31))|{q.frame for q in s.timeline_markers}
    mask=truth['show'];world=truth['world'];weights=truth['weights']
    keys=[(i,o.data.shape_keys.key_blocks[1:]) for i,o in enumerate(targets) if o.data.shape_keys]
    worst=0.
    for j in sorted(stops):
        index=int(np.where(seq==j)[0][0])
        s.frame_set(j)
        on=np.array([not o.hide_render for o in targets])
        assert (mask[index]==on).all(),(j,np.where(mask[index]!=on)[0][:8])
        actual=np.stack([np.asarray(o.matrix_world) for o in targets])
        diff=np.abs(actual-world[index]).max(axis=(1,2))
        # Blender freezes hidden components at the last frame visited.
        # Check every visibility bit and compare transforms when evaluated.
        diff[~on]=0.
        assert np.max(diff)<.0001,(j,names[np.argmax(diff)],np.max(diff))
        worst=max(worst,float(np.max(diff)))
        for ii,shape in keys:
            if not on[ii]:continue
            assert np.max(np.abs(np.array([u.value for u in shape])-weights[index,ii,:len(shape)]))<.00001,(ii,j)
    log('Control correspondence',len(stops),'poses ×',len(targets),'parts. Maximum matrix error',worst)
else:
    for m in s.timeline_markers:
        s.frame_set(m.frame)
        assert s.camera==m.camera
s.frame_set(1)
drivers=[]
blocks=[*d.objects,*d.lights,*d.shape_keys,*[m.node_tree for m in [*d.materials,*d.worlds] if m.node_tree]]
for obj in blocks:
    if obj.animation_data:
        for f in obj.animation_data.drivers:
            assert f.driver.is_simple_expression and f.driver.is_valid,(obj.name,f.data_path,f.driver.expression)
            drivers.append(f)
log('Confirmed',len(drivers),'native simple driver expressions')
assert len(drivers)>=6334+1322
if os.getenv('AUDIT'):
    Path(os.getenv('AUDIT')).write_text(json.dumps(table,indent=2,ensure_ascii=False)+'\n')
if os.getenv('PROOF'):
    dest=Path(os.environ.get('DEST','qa/atlas'))
    dest.mkdir(parents=True,exist_ok=True)
    for shot in os.getenv('PROOF').split(','):
        index,frame=map(int,shot.split('-'))
        s=sc[index]
        bpy.context.window.scene=s
        rig.configure(s,int(os.getenv('SAMPLES','12')))
        if 37<=index<=40:s.view_settings.exposure=-.08
        if index in (24,25,30,31,34,35):s.view_settings.look='AgX - High Contrast'
        if 29<=index<=36:s.view_settings.exposure=[1.74,1.68,1.97,2.77][(index-29)%4]
        s.render.resolution_x=int(os.getenv('WIDTH','1000'))
        s.render.resolution_y=round(s.render.resolution_x*.575)
        s.render.use_persistent_data=False
        s.render.filepath=str(dest/(shot+'.png'));s.frame_set(frame)
        bpy.ops.render.render(write_still=True)
bpy.context.window.scene=sc[1]
log('All consolidated-file tests passed.')
