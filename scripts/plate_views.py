"""Calibrated, transparent orthographic projections for the printed atlas.
All widths and heights are in metres, all output is rendered from the model.
"""
from pathlib import Path
import bpy,sys,os,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig
dest=root/'build/sheets';dest.mkdir(parents=True,exist_ok=True)
views=[
 (5,'Upper',(29.,-.001,119.),(29.,0.,7.90),60,9,136,.34),
 (6,'Main',(29.,-.001,119.),(29.,0.,5.15),60,9,136,.34),
 (7,'Lower',(29.,-.001,119.),(29.,0.,3.994),60,9,136,.31),
 (3,'Open',(36.4,-142.,12.05),(36.4,0.,12.05),76,26,106,.29),
 (20,'Stations',(-45.,0,6.53),(1.,0,6.53),34,11,190,.47),
 (21,'Profile',(36.4,-142.,12.05),(36.4,0.,12.05),79,28,64,.25),
 (21,'Front',(-130.,0,12.05),(36.,0,12.05),85,28,64,.25),
 (21,'Plan',(36.4,-.0001,158.),(36.4,0.,0.),86,84,53,.25)]
manifest={}
selected=os.getenv('PRINTS','all').split(',')
active=None
for which,name,eye,target,w,h,k,ev in views:
    file=dest/(name+'.png')
    manifest[name]=dict(scene=which,eye=eye,centre=target,width=w,height=h,pxm=k)
    if 'all' not in selected and name not in selected:continue
    if file.exists() and os.getenv('RESUME','1')=='1':continue
    scene=next(s for s in bpy.data.scenes if s.name.startswith(f'{which:02} '))
    if active!=scene:
        if active:active.render.use_persistent_data=False
        bpy.context.window.scene=scene
        active=scene
        scene.timeline_markers.clear()
        scene.animation_data_clear()
        rig.configure(scene,32)
        scene.cycles.adaptive_threshold=.016
        scene.render.film_transparent=True
        scene.render.image_settings.color_mode='RGBA'
    cam=rig.camera(scene.collection,'Plate '+name,eye,target,w=w)
    print('Printing',name,w*k,h*k,flush=True)
    rig.render(scene,cam,file,w*k,h*k,32,ev)
    assert scene.camera==cam
(dest/'register.json').write_text(json.dumps(manifest,indent=2))
print('Plates complete')
