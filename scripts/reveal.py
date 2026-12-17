"""Photograph the intact aircraft in perfect registration with the cutaway.
Each pair uses one camera object with identical intrinsics and lens shifts.
"""
from pathlib import Path
import bpy,sys,os,json
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig
d=bpy.data
sc={int(s.name[:2]):s for s in d.scenes}
master=sc[1]
open_scene=sc[41]
full=d.scenes.new('Aligned exterior')
full.world=open_scene.world
# Share the actual 41 lights, including the three broad section softboxes.
for c in master.collection.children:
    if c.name.startswith(('Studio','Views')):continue
    full.collection.children.link(c)
stage=d.collections.new('Sweeps • Lights and cameras')
full.collection.children.link(stage)
for o in open_scene.objects:
    if o.type in ('LIGHT','CAMERA') and o.name not in full.objects:
        stage.objects.link(o)
bpy.context.window.scene=full
full.frame_set(1)
bpy.context.view_layer.update()
objects=[o for o in full.objects if o.type=='MESH']
triangles=sum(len(o.data.loops)-2*len(o.data.polygons)for o in objects)
assert (len(objects),triangles)==(4250,50214903),(len(objects),triangles)
print('Closed airframe',len(objects),triangles,flush=True)
rig.configure(full,int(os.getenv('SAMPLES','58')))
full.cycles.adaptive_threshold=float(os.getenv('NOISE','.012'))
w=int(os.getenv('WIDTH','3840'))
full.render.resolution_x=w
full.render.resolution_y=round(w*.575)
full.render.use_persistent_data=True
folder=Path(os.getenv('DEST','build/reveal'));folder.mkdir(exist_ok=True,parents=True)
frames=[int(i)for i in os.getenv('FRAMES',','.join(str(i)for i in range(1,12))).split(',')]
matching=json.loads(Path('build/anatomy.json').read_text())['scenes']['41']['cameras']
for i in frames:
    open_scene.frame_set(i)
    full.camera=open_scene.camera
    assert full.camera.name.startswith(f'41.{i:02} ')
    full.view_settings.exposure=full.camera['exposure']
    # The reference EV is the one used by flight_render.py. Blender does
    # not evaluate an inactive scene's animated colour management reliably.
    ref=matching[i-1]
    assert abs(ref['ev']-full.view_settings.exposure)<.00001
    assert np.allclose(np.array(full.camera.matrix_world).T.ravel(),ref['world'],atol=.00001)
    assert abs(ref['sx']-full.camera.data.shift_x)<.00001 and abs(ref['sy']-full.camera.data.shift_y)<.00001
    item=folder/f'{i:02}.png'
    if os.getenv('RESUME','0')=='1' and item.exists():continue
    working=item.with_name('.'+item.name)
    full.render.filepath=str(working)
    bpy.ops.render.render(write_still=True,scene=full.name)
    working.replace(item)
    print('Closed pair',i,full.camera.name,item.stat().st_size,flush=True)
