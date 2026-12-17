"""Render overlapping sections of the same orthographic view, with local ray denoising."""
import json,os,sys,bpy,math
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig
tasks=json.loads(os.environ['CUT_BATCH'])
s=next(s for s in bpy.data.scenes if s.name.startswith(tasks['scene']+' '))
bpy.context.window.scene=s
s.frame_set(tasks['frame'])
rig.configure(s,tasks['samples'])
s.view_settings.exposure=s.camera['exposure']
s.cycles.adaptive_threshold=tasks['noise']
s.render.resolution_percentage=100
s.render.use_persistent_data=True
data=s.camera.data
assert data.type=='ORTHO' and data.sensor_fit in ('HORIZONTAL','AUTO')
W,H=tasks['width'],tasks['height']
scale,ox,oy=data.ortho_scale,data.shift_x,data.shift_y
print('Camera',s.camera.name,scale,ox,oy,'EV',s.view_settings.exposure,flush=True)
for rec in tasks['tiles']:
    left,top,right,bottom=rec['bounds']
    file=root/rec['file']
    if file.exists():continue
    tmp=file.parent/('.'+file.stem+'-render.png')
    w,h=right-left,bottom-top
    assert w>h
    s.render.resolution_x=w;s.render.resolution_y=h
    data.ortho_scale=scale*w/W
    data.shift_x=(ox*W+(left+right-W)/2)/w
    data.shift_y=(oy*W+(H-top-bottom)/2)/w
    assert abs(data.ortho_scale - scale*w/W)<.00001
    print('Tile',rec['file'],rec['bounds'],'camera width',round(data.ortho_scale,6),
          round(data.shift_x,6),round(data.shift_y,6),flush=True)
    s.render.filepath=str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(file)
print('Tile batch finished',flush=True)
