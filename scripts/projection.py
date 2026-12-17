"""Silhouette masks from the actual aircraft mesh, without the studio floor."""
from pathlib import Path
import bpy,sys,os
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
import rig
s=bpy.context.scene
standalone=any(x.name.startswith('42   ') for x in bpy.data.scenes)
if standalone:
    s=next(x for x in bpy.data.scenes if x.name.startswith('01   '))
    bpy.context.window.scene=s
    s.frame_set(1)
    s.timeline_markers.clear()
    s.animation_data_clear()
rig.configure(s,2)
s.cycles.device='CPU'
for c in s.collection.children:
    if standalone:
        c.hide_render=c.name.startswith(('Studio','Views'))
    elif not c.name.startswith(('01   ','03   ','04   ','05   ','06   ','Engines','Landing gear','Exterior','Airbus','View')):c.hide_render=True
d=root/os.environ.get('MASKS','qa/drawing')
d.mkdir(parents=True,exist_ok=True)
for group in ([] if standalone else bpy.data.collections):
    if group.name.startswith(('Studio •','Views •','01   ','03   ','04   ','05   ','06   ','Engines','Landing gear','Exterior','Airbus','Viewpoints')):
        group.hide_render=group.name.startswith('Studio')
for ob in s.objects:
    if ob.type=='LIGHT':ob.hide_render=True
bpy.context.view_layer.material_override=mat('Silhouette','ffffff',emit=1)
s.render.film_transparent=True
s.render.image_settings.color_mode='RGBA'
s.render.use_persistent_data=True
s.cycles.use_denoising=False;s.cycles.max_bounces=0
s.render.filter_size=.45
s.render.use_motion_blur=False
ppm=int(os.getenv('PPM','44'))
(d/'scale.txt').write_text(str(ppm))
angles={'Profile':((36.4,-142.,12.05),(36.4,0.,12.05)),
        'Front':((-130.,0,12.05),(36.,0,12.05)),
        'Plan':((36.4,-.0001,158.),(36.4,0.,0.))}
if standalone:
    active=[o for c in s.collection.children if not c.hide_render for o in c.all_objects if o.type=='MESH']
    assert len(set(active))==4250
    print('Using',len(set(active)),'aircraft mesh placements at',ppm,'px per metre',flush=True)
for key,width,height in [('Profile',79,28),('Front',85,28),('Plan',86,84)]:
    cam=rig.camera(s.collection,'Outline • '+key,*angles[key],w=width) if standalone else bpy.data.objects[key]
    cam.data.ortho_scale=width
    rig.render(s,cam,d/(key+'.png'),width*ppm,height*ppm,2)
