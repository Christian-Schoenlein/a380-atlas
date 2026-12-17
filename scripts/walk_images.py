"""Render the walk and verify frame poses against the exported camera track."""
from pathlib import Path
import bpy,sys,numpy as np,os,math,json,time
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig
s=bpy.context.scene
assert s.name=='A380 • Cabin walk'
assert len(bpy.data.libraries)==1
assert all(lib.filepath.startswith('//') and not lib.is_missing for lib in bpy.data.libraries)
assert sum(1 for o in s.objects if 'seat_id' in o)==509
poses=np.array(json.loads(Path('build/walk_path.json').read_text())['positions'])
assert len(poses)==s.frame_end
assert not any(i.source=='FILE' and i.users and not i.packed_file for i in bpy.data.images)
marks=sorted((m.frame,m.name) for m in s.timeline_markers)
assert len(marks)==14 and marks[0][0]==1
if os.getenv('VERIFY')=='1':
    Path('build/walk_chapters.json').write_text(json.dumps(marks,ensure_ascii=False,indent=2)+'\n')
def check(j):
    x,y,z,yaw,pitch=poses[j-1]
    s.frame_set(j);cam=s.camera
    assert (cam.matrix_world.translation-Vector((x,y,z))).length<.00001
    forward=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    v=Vector((math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch)))
    assert (forward-v).length<.00001
if os.getenv('VERIFY')=='1':
    for j in range(1,len(poses)+1):check(j)
    print(s.frame_end,'positions and rotations verified against the route.',flush=True)
shots=os.getenv('FRAMES','')
if shots:
    frames=list(map(int,shots.split(',')))
    rig.configure(s,int(os.getenv('SAMPLES','12')))
    s.render.resolution_x=int(os.getenv('WIDTH','1000'))
    s.render.resolution_y=int(os.getenv('HEIGHT',round(s.render.resolution_x*.575)))
    s.cycles.adaptive_threshold=float(os.getenv('NOISE','.038'))
    s.render.use_persistent_data=True
    s.view_settings.exposure=float(os.getenv('EV','1.74'))
    s.cycles.use_animated_seed=False
    out=Path(os.getenv('DEST','qa/walking'))
    out.mkdir(parents=True,exist_ok=True)
    for j in frames:
        pt=out/f'{j:04}.png'
        if pt.is_file() and os.getenv('RESUME')=='1':continue
        check(j)
        tmp=out/f'.{j:04}-part.png'
        s.render.filepath=str(tmp)
        bpy.ops.render.render(write_still=True)
        tmp.replace(pt)
    print('Rendered',len(frames),'frames',flush=True)
