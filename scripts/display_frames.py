"""Cycles output of the mechanical study. A static lens is scaled by the rail."""
import os,sys,json,bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig
rail=json.loads((root/'build/display-rail.json').read_text())
s=next(s for s in bpy.data.scenes if s.name.startswith('45   '))
bpy.context.window.scene=s
rig.configure(s,int(os.getenv('SAMPLES','20')))
s.render.resolution_x=int(os.getenv('WIDTH','1920'))
s.render.resolution_y=round(s.render.resolution_x*.575)
s.render.use_motion_blur=False
s.cycles.adaptive_threshold=float(os.getenv('NOISE','.022'))
s.render.use_persistent_data=True
dest=root/os.getenv('DEST','build/display-frames')
dest.mkdir(parents=True,exist_ok=True)
for f in map(int,os.getenv('FRAMES','17,56,96,135,176').split(',')):
    s.frame_set(f)
    c=s.camera
    c.data.ortho_scale,c.data.shift_x,c.data.shift_y=rail[str(f)]
    out=dest/f'{f:04d}.png'
    tmp=dest/f'.{f:04d}-working.png'
    s.render.filepath=str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(out)
    print('Pose',f,round(c.data.ortho_scale,5),flush=True)
