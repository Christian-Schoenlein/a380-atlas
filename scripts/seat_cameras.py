"""Lightweight companion .blend. Every position shares the published master."""
from pathlib import Path
import bpy,sys,os,json,math
from mathutils import Vector
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'src'))
import rig,studio
from seatview import eye
out=base/'output'
original=out/'A380-841.blend'
companion=out/os.getenv('COMPANION','Seat views.blend')
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='A380 • 509 seat views'
rig.configure(s,80)
s.view_settings.exposure=1.74
s.render.resolution_x=2560;s.render.resolution_y=1472
s.render.use_persistent_data=True
s.render.filepath='//Seat renders/'
s.frame_start=1;s.frame_end=509
catalogue=json.loads((base/'build/catalogue.json').read_text())
names={catalogue['items'][i]['path'][0] for i in catalogue['scenes']['01']['items']}
names.update(['Studio • Sun & sky','Studio • Apron','Main • Cabin lighting','Upper • Cabin lighting'])
with bpy.data.libraries.load(str(original),link=True) as (available,linked):
    assert names.issubset(set(available.collections)),names-set(available.collections)
    linked.collections=sorted(names)
    assert 'Studio • High cloud' in available.worlds,available.worlds
    linked.worlds=['Studio • High cloud']
for c in linked.collections:s.collection.children.link(c)
s.world=linked.worlds[0]
bpy.context.view_layer.update()
cards=[o for o in s.objects if 'seat_id' in o]
assert len(cards)==509
cards.sort(key=lambda o:(int(o.name[:-1]),o.name[-1]))
cams=studio.collection('Seat cameras')
folders={}
sheet=bpy.data.texts.new('SEAT INDEX')
sheet.write('D-AIMK    /    509 seat views\n\n')
sheet.write('Keep Seat views.blend next to A380-841.blend. The aircraft is linked from that file.\n')
sheet.write('Use left and right arrow keys to visit a seat. F12 renders it. Each frame has one camera.\n')
sheet.write('Seated eye heights and viewing angles are illustrative. No passenger is present.\n\n')
index={}
for f,seat in enumerate(cards,1):
    ident=seat['seat_id']
    cabin=seat['travel_class']
    pose=eye(ident,cabin,seat.matrix_world)
    folder=pose['deck']+' • '+cabin
    if folder not in folders:folders[folder]=studio.collection(folder,cams)
    location=Vector(pose['eye'])
    target=location+Vector(pose['direction'])
    camera=rig.camera(folders[folder],'Seat '+ident,location,target,lens=pose['lens'])
    camera.data.clip_start=.009;camera.data.display_size=.04
    camera['Seated at']=ident
    camera['Travel class']=cabin
    camera['Eye height']=round(location.z-seat.location.z,3)
    mark=s.timeline_markers.new(ident,frame=f);mark.camera=camera
    index[ident]=dict(pose,frame=f)
    if f==1:s.camera=camera
    sheet.write(f'{f:3}     {ident:<4}   {pose["deck"]:<5}    {cabin}\n')
s.frame_set(1)
s['Seat count']=len(cards)
s['Camera index']='Text Editor > SEAT INDEX'
s['Aircraft']='//A380-841.blend'
s['Eye height reference']='Assumed seated adult. Seat positions are drawing-based estimates.'
for screen in bpy.data.screens:
    for area in screen.areas:
        a=area.spaces.active
        if area.type=='TEXT_EDITOR':
            a.text=sheet;a.show_line_numbers=False
        if area.type!='VIEW_3D':continue
        a.shading.type='SOLID';a.shading.color_type='MATERIAL';a.shading.light='STUDIO'
        a.shading.studio_light='paint.sl';a.shading.show_cavity=True;a.shading.cavity_type='BOTH'
        a.shading.show_object_outline=False
        a.overlay.show_overlays=False
        a.clip_start=.009;a.clip_end=1600
        a.camera=s.camera;a.use_local_camera=False
        a.region_3d.view_perspective='CAMERA'
        a.region_3d.view_camera_zoom=16.
        a.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
        a.region_3d.view_location=s.camera.location
s.render.use_persistent_data=True
bpy.context.view_layer.update()
assert len(bpy.data.libraries)==1
for lib in bpy.data.libraries:lib.filepath='//'+original.name
assert s.camera.name=='Seat 1A'
companion.with_suffix('.json').write_text(json.dumps(index,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(companion),relative_remap=False,compress=True)
print('SAVED',companion,len(index),'cameras',len(s.objects),'objects',companion.stat().st_size,'bytes',flush=True)
