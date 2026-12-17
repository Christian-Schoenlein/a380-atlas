"""Build the in-flight companion with a relative link to the parked model."""
from pathlib import Path
import bpy,sys,os,json,math
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import studio,rig,airborne
from studio import collection,paint
original=(root/os.getenv('ORIGINAL','output/A380-841.blend')).resolve()
output=original.parent/os.getenv('FLIGHT_FILE','In flight.blend')
catalogue=json.loads((root/os.getenv('CATALOGUE','build/catalogue.json')).read_text())
items=catalogue['items']
main=catalogue['scenes']['01']
names={items[i]['path'][0] for i in main['items']}
names.update(['Main • Cabin lighting','Upper • Cabin lighting'])
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='01   Cruise'
s.unit_settings.system='METRIC'
s.render.filepath='//Flight/'
rig.configure(s,54)
with bpy.data.libraries.load(str(original),link=True) as (available,linked):
    assert names.issubset(set(available.collections)),names-set(available.collections)
    linked.collections=sorted(names)
    linked.worlds=['Studio • High cloud']
s.world=linked.worlds[0]
for c in linked.collections:s.collection.children.link(c)
bpy.context.view_layer.update()
source={o.name:o for c in linked.collections for o in c.all_objects}
print('Linked',len(source),'aircraft parts',flush=True)
vehicle,nose,main=airborne.build(source,linked.collections)
for c in linked.collections:s.collection.children.unlink(c)
bpy.context.view_layer.update()
print('Built in flight',len(s.objects),flush=True)
import air_study
book=air_study.showcase(s,vehicle,nose,main)
for img in bpy.data.images:
    if img.source=='FILE' and img.users and not img.library and not img.packed_file:img.pack()
for screen in bpy.data.screens:
    for area in screen.areas:
        a=area.spaces.active
        if area.type=='TEXT_EDITOR':a.text=book;a.show_line_numbers=False
        if area.type!='VIEW_3D':continue
        a.shading.type='SOLID';a.shading.color_type='MATERIAL';a.shading.light='STUDIO'
        a.shading.studio_light='paint.sl';a.shading.show_cavity=True;a.shading.cavity_type='BOTH'
        a.shading.show_object_outline=False
        a.overlay.show_overlays=False
        a.clip_start=.009;a.clip_end=1600
        a.camera=s.camera;a.use_local_camera=False
        a.region_3d.view_perspective='CAMERA'
        a.region_3d.view_camera_zoom=14.
        a.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
        a.region_3d.view_location=(35,0,8)
        a.region_3d.view_distance=64
bpy.context.view_layer.update()
if os.getenv('FLIGHT_SAVE','1')=='1':
    for lib in bpy.data.libraries:lib.filepath='//'+os.path.relpath(original,output.parent)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),relative_remap=False,compress=True)
    print('SAVED',output,len(s.objects),'objects',output.stat().st_size,'bytes',flush=True)
