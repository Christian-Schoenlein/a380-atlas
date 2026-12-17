"""Shoot paired eye-level panoramas in the finished airplane, with a level horizon."""
from pathlib import Path
import math,bpy,sys,os
from mathutils import Vector
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'src'))
import rig
s=bpy.data.scenes[0]
assert s.name.startswith('01')
bpy.context.window.scene=s
# Otherwise a scene change at render time re-selects the first marker.
s.timeline_markers.clear()
s.animation_data_clear()
samples=int(os.getenv('SAMPLES','52'));w=int(os.getenv('WIDTH','6144'))
out=base/os.getenv('OUT','build/panoramas')
out.mkdir(exist_ok=True,parents=True)
targets=['Flight deck','Entrance','Saloon','First washroom','Business aisle','Main panorama','Premium aisle','Aft stair','Crew rest','LD3','Seat 71A','Stairs','Welcome','Carts','Trent 970','Wing gear']
keys=os.getenv('PANO','all').split(',')
rig.configure(s,samples)
s.render.resolution_x=w;s.render.resolution_y=w//2
s.cycles.adaptive_threshold=.016
s.cycles.max_bounces=8
s.render.image_settings.compression=11
for key in targets:
    if key not in keys and 'all' not in keys:continue
    dest=out/(key+'.png')
    if dest.exists() and os.getenv('RESUME','1')=='1':continue
    source=s.objects[key]
    camera=source.copy();camera.data=source.data.copy()
    camera.name='Panorama • '+key
    s.collection.objects.link(camera)
    sight=source.rotation_euler.to_quaternion()@Vector((0.,0.,-1.))
    if key=='Seat 71A':
        from seatview import eye
        chair=s.objects['71A']
        pose=eye('71A',chair['travel_class'],chair.matrix_world)
        camera.location=pose['eye']
        sight=Vector(pose['direction'])
    sight.z=0.
    camera.rotation_euler=sight.to_track_quat('-Z','Y').to_euler()
    camera.data.shift_x=0;camera.data.shift_y=0
    camera.data.type='PANO';camera.data.panorama_type='EQUIRECTANGULAR'
    camera.data.clip_start=.006
    bpy.context.view_layer.update()
    s.camera=camera
    s.view_settings.exposure=source.get('exposure',.15)
    s.render.filepath=str(dest)
    print('360',key,tuple(round(x,3) for x in camera.location),w,samples,flush=True)
    bpy.ops.render.render(write_still=True,scene=s.name)
    assert s.camera==camera
    s.camera=source
    bpy.data.objects.remove(camera,do_unlink=True)
print('Panorama series complete',flush=True)
