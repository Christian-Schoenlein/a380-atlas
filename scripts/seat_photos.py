"""Shoot forward from specific seats using the linked cabin and seat markers."""
from pathlib import Path
import bpy,sys,os,json,time
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'src'))
import rig
s=bpy.context.scene
assert s.name=='A380 • 509 seat views'
data=json.loads((base/'output/Seat views.json').read_text())
assert len(s.timeline_markers)==len(data)==509
folder=base/'output/Sightlines'
folder.mkdir(exist_ok=True,parents=True)
keys=os.environ['PLACES'].split(',')
rig.configure(s,int(os.getenv('SAMPLES','20')))
s.view_settings.exposure=1.74
s.cycles.adaptive_threshold=.024
s.render.resolution_x=1600
s.render.resolution_y=920
s.render.image_settings.file_format='JPEG'
s.render.image_settings.quality=95
s.render.use_persistent_data=True
s.render.use_file_extension=True
for place in keys:
    info=data[place]
    s.frame_set(info['frame'])
    assert s.camera.name=='Seat '+place
    dest=folder/(place+'.jpg')
    if dest.exists() and os.getenv('REDO')!='1':continue
    work=folder/('.'+place+'-part.jpg')
    s.render.filepath=str(work)
    start=time.monotonic()
    bpy.ops.render.render(write_still=True,scene=s.name)
    assert s.camera.name=='Seat '+place
    work.replace(dest)
    print(f'Eye   {place:>3}   frame {s.frame_current:03d}   {time.monotonic()-start:6.2f}s   {dest.stat().st_size} bytes',flush=True)
print('Shot',len(keys),'sightlines',flush=True)

