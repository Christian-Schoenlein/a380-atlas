"""Render the clean twilight cover with room for desktop and vertical crops."""
import os,sys,bpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig
ctx=bpy.context
s=next(s for s in bpy.data.scenes if s.name.startswith('25 '))
ctx.window.scene=s
rig.configure(s,int(os.getenv('SAMPLES','64')))
s.frame_set(21)
assert 'Above the clouds' in s.camera.name
s.view_settings.exposure=s.camera['exposure']
d=s.camera.data
assert d.type=='PERSP'
# Camera shifts are fractions of the horizontal sensor width.
d.sensor_fit='HORIZONTAL'
q=.748
d.lens*=q;d.shift_x=q*d.shift_x-.126;d.shift_y=q*d.shift_y
s.cycles.adaptive_threshold=float(os.environ.get('NOISE','.012'))
w=int(os.getenv('WIDTH','4096'))
s.render.resolution_x=w;s.render.resolution_y=round(w*7/8)
target=root/os.getenv('COVER','build/Twilight.png')
tmp=target.with_name('.'+target.stem+'-frame.png')
s.render.filepath=str(tmp)
bpy.ops.render.render(write_still=True)
tmp.replace(target)
print(target,w,s.render.resolution_y,d.lens,d.shift_x,d.shift_y,flush=True)
