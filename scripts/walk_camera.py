"""One continuous 24 fps camera move on the fitted main and upper decks."""
from pathlib import Path
import bpy,sys,numpy as np,os,math,json
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import studio,rig
target=Path(os.getenv('WALK_FILE','output/Cabin walk.blend')).resolve()
original=(root/'output/A380-841.blend').resolve()
path=json.loads(Path('build/walk_path.json').read_text())
poses=np.array(path['positions'])
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='A380 • Cabin walk'
rig.configure(s,54)
s.render.fps=path['fps']
s.render.resolution_x=1920;s.render.resolution_y=1104
s.render.use_persistent_data=True
s.render.filepath='//Walk/'
s.view_settings.exposure=1.74
s.frame_start=1;s.frame_end=len(poses)
s.sync_mode='FRAME_DROP'
catalogue=json.loads(Path('build/catalogue.json').read_text())
names={catalogue['items'][i]['path'][0] for i in catalogue['scenes']['01']['items']}
names.update(['Studio • Sun & sky','Studio • Apron','Main • Cabin lighting','Upper • Cabin lighting'])
with bpy.data.libraries.load(str(original),link=True) as (available,linked):
    assert names.issubset(set(available.collections)),names-set(available.collections)
    linked.collections=sorted(names)
    linked.worlds=['Studio • High cloud']
for c in linked.collections:s.collection.children.link(c)
s.world=linked.worlds[0]
c=studio.collection('00   •   Walking camera')
cam=rig.camera(c,'A380 • Cabin walk',poses[0,:3],(7.,0,6.6),16.7)
cam.data.clip_start=.014;cam.data.display_size=.065
s.camera=cam
for j,(x,y,z,az,pitch) in enumerate(poses,1):
    cam.location=(x,y,z)
    cam.rotation_euler=(math.pi/2+pitch,0.,az-math.pi/2)
    cam.keyframe_insert(data_path='location',frame=j)
    cam.keyframe_insert(data_path='rotation_euler',frame=j)
cam['Path']='Main deck forward lobby → forward stairs → upper deck → rear stairs → main deck'
cam['Height']='1.546 m nominal eye height on level cabin floor'
cam['Frame rate']=path['fps']
doc=bpy.data.texts.new('00   THE CABIN WALK')
doc.write("""A 3 8 0   /   8 4 1                                D – A I M K
CABIN WALK

This camera travels through both decks in one unbroken shot. Keep the
master file A380-841.blend in the same folder. Press Space for playback,
drag the timeline to scrub, or use F12 to render any frame. The camera
is the only animated object. The aircraft is linked at its original scale.
The eye height is an assumed viewpoint 1.546 m above the cabin floor.
The real-time Walk mode in Explore A380.html also accepts keyboard,
touch and mouse input.

FRAME     LOCATION
""")
points=[('Main deck boarding',0,6.7),('Forward staircase',1,6.78),('First Class',2,11.27),
        ('Forward galley',2,18.43),('Business Class',2,24.5),('Upper mid-cabin lobby',2,38.94),
        ('Upper Economy',2,49.94),('Rear staircase',3,54.89),('Main deck aft lobby',4,54.87),
        ('Economy Class',4,52.73),('Over the wing',4,32.66),('Crew rest entrance',4,19.5),
        ('Premium Economy',4,15.28),('Forward lobby',4,7.36)]
for i,(label,scope,x) in enumerate(points):
    sec=np.where(np.array(path['sections'])==scope)[0]
    j=1+(sec[0] if i in (0,1,2,7,8) else sec[np.argmin(np.abs(poses[sec,0]-x))])
    s.timeline_markers.new(label,frame=int(j))
    doc.write(f'{j:04}      {label}\n')
s.frame_set(1)
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        a=area.spaces.active
        if area.type=='TEXT_EDITOR':a.text=doc;a.show_line_numbers=False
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
assert len(bpy.data.libraries)==1
for lib in bpy.data.libraries:lib.filepath='//'+os.path.relpath(original,target.parent)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(target),relative_remap=False,compress=True)
print('SAVED',target,len(poses),'frames',len(s.objects),'objects',target.stat().st_size,'bytes',flush=True)
