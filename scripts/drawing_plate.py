"""Calibrated transparent sheets from scene 01, kept separate from print layouts.

The three exterior views use the exact camera transforms of projection.py.
A second side exposure at the same scale opens the cabin. No changes are
saved back to the aircraft.
"""
import bpy,json,os,sys,math
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert len(sc)==50
dest=Path(os.environ.get('DRAW_DIR','build/table'));dest.mkdir(exist_ok=True,parents=True)
samples=int(os.environ.get('SAMPLES','40'))
requested=os.environ.get('SHEETS','').split(',')
# Use the section's studio illumination on both plates.
base=bpy.data.scenes.new('Exterior plate')
base.world=sc[41].world
for c in sc[1].collection.children:
    if c.name.startswith(('Studio','Views')):continue
    base.collection.children.link(c)
stage=bpy.data.collections.new('Drawing lights');base.collection.children.link(stage)
for o in sc[41].objects:
    if o.type=='LIGHT'and o.name not in base.objects:stage.objects.link(o)
ctx.window.scene=base;base.frame_set(1);ctx.view_layer.update()
objects=[o for o in base.objects if o.type=='MESH']
triangles=sum(len(o.data.loops)-2*len(o.data.polygons)for o in objects)
assert(len(objects),triangles)==(4250,50214903)
print('Exterior plate',len(objects),triangles,flush=True)
lines={
 'Profile':(base,(36.4,-142.,12.05),(36.4,0.,12.05),79,28,96,.17),
 'Front':(base,(-130.,0,12.05),(36.,0,12.05),85,28,96,.17),
 'Plan':(base,(36.4,-.0001,158.),(36.4,0.,0.),86,84,72,.17),
 'Section':(sc[3],(36.4,-142.,12.05),(36.4,0.,12.05),79,28,96,.32),
 'Systems':(sc[41],(36.4,-142.,12.05),(36.4,0.,12.05),79,28,96,.17)}
poses={};active=None
for key,(s,eye,centre,w,h,ppm,ev) in lines.items():
    ppm=int(os.environ.get('PPM',ppm))
    poses[key]=dict(width=w,height=h,pxm=ppm,eye=eye,centre=centre)
    file=dest/(key+'.png')
    if requested!=['']and key not in requested:continue
    if file.exists() and os.environ.get('RESUME','1')=='1':continue
    if active!=s:
        if active:active.render.use_persistent_data=False
        ctx.window.scene=s
        active=s
        s.timeline_markers.clear()
        s.animation_data_clear()
        rig.configure(s,samples)
        s.cycles.adaptive_threshold=float(os.environ.get('NOISE','.013'))
        s.render.film_transparent=True
        s.render.image_settings.color_mode='RGBA'
    cam=rig.camera(s.collection,'Table • '+key,eye,centre,w=w)
    # Force horizontal aperture even if the millimetre grid changes downstream.
    cam.data.sensor_fit='HORIZONTAL';cam.data.clip_start=5.
    if key=='Plan':cam.rotation_euler=(0,0,0);cam.location=(36.4,0.,158.)
    s.camera=cam;s.render.resolution_x=w*ppm;s.render.resolution_y=h*ppm
    ctx.view_layer.update()
    anchor=Vector(centre)
    horizontal=Vector((0,-1.,0.))if key=='Front'else Vector((1.,0.,0.))
    vertical=Vector((0.,1.,0.))if key=='Plan'else Vector((0.,0.,1.))
    for a,b in [(0,0),(.38,.4),(-.49,-.48)]:
        q=world_to_camera_view(s,cam,anchor+horizontal*w*a+vertical*h*b)
        assert abs(.5+a-q.x)<.000003 and abs(.5+b-q.y)<.000003,(key,a,b,q)
    tmp=dest/('.'+key+'-working.png')
    print('Making',key,w*ppm,h*ppm,'px',flush=True)
    rig.render(s,cam,tmp,w*ppm,h*ppm,samples,ev)
    tmp.replace(file)
    print('Registered',key,file.stat().st_size,flush=True)
(dest/'register.json').write_text(json.dumps(poses,indent=2))
print('All requested plates ready.',flush=True)
