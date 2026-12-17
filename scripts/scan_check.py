"""Reopen the section camera and check its saved links and optical calibration."""
import bpy,sys,os,json,math,random
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
root=Path(__file__).resolve().parents[1]
os.chdir(root)
ctx=bpy.context
s=ctx.scene
path=Path(bpy.data.filepath)
lib,=bpy.data.libraries
expect=Path(os.environ['SCAN_MASTER']) if 'SCAN_MASTER'in os.environ else path.parent/'A380.blend'
assert lib.filepath.startswith('//')and Path(bpy.path.abspath(lib.filepath)).samefile(expect),lib.filepath
assert not any(o.is_missing for o in s.objects)
objects=[o for o in s.objects if o.type=='MESH'and o.library]
assert len(objects)==4250
faces=sum(len(o.data.loops)-2*len(o.data.polygons)for o in objects)
assert faces==50214903
seats={o['seat_id']:o for o in objects if 'seat_id'in o}
assert len(seats)==509
frames={str(o.get('frame',o.get('flight_frame'))):o['station_mm']-7330 for o in objects if 'station_mm'in o}
assert len(frames)==94
a=s.objects['A380   |   Section']
cam=s.camera
board=s.objects['Display backing • removable']
light=s.objects['Section light %+.2d'%0]
stops=json.loads(Path('assets/station_stops.json').read_text())['stations']
assert len(stops)==s.frame_end==267
assert ctx.view_layer.objects.active==a and a.select_get()
assert s.frame_current==81
assert len(bpy.data.scenes)==1
for datablock in (cam,cam.data,board,board.data.shape_keys,cam.parent):
    for f in datablock.animation_data.drivers:
        assert f.driver.is_simple_expression and f.is_valid,(datablock.name,f.data_path)
def check(x,d,w=15.4,y=0,z=5.76,screen=True):
    global largest
    p=cam.matrix_world.translation.copy()
    pts=[abs(p.x+cam.data.clip_start-x),abs(p.x+cam.data.clip_end-x-d),
       abs(p.y+y),abs(p.z-z),abs(cam.data.ortho_scale-w),abs(light.matrix_world.translation.x-x-.006)]
    expected=(x+d<=70.35 and screen)
    assert bool(board.hide_render)!=expected and bool(board.hide_viewport)!=expected,(x,d,expected,board.hide_render)
    if expected:
        bound=x+max(.008,d-.021)
        pts.append(abs(board.matrix_world.translation.x-bound))
        pts.append(abs(board.data.shape_keys.eval_time/40-bound))
    q=world_to_camera_view(s,cam,Vector((x+.01,-y-w*.125,z+w*.15)))
    assert abs(q.x-.625)<.00003 and abs(q.y-.6875)<.00003,(x,d,w,q)
    largest=max(largest,max(pts))
    assert max(pts)<.00002,(x,d,w,pts)
largest=0
seen=set()
for j,rec in enumerate(stops,1):
    s.frame_set(j)
    x=rec['mm']*.001
    check(x,2.3)
    for code in rec.get('seats',()):
        assert abs(seats[code].matrix_world.translation.x-x)<=.000501
        assert code not in seen;seen.add(code)
    if 'frame'in rec:assert frames.pop(rec['frame'])==rec['mm']
assert seen==set(seats)and not frames
print('All camera stations',len(stops),'all seats',len(seen),'all 94 numbered stations',flush=True)
rng=random.Random(31081)
a['Timeline']=0.
for i in range(122):
    x=rng.uniform(0,72.73)
    d=rng.uniform(.012,20) if i else .012
    w=rng.uniform(.5,86)
    y=rng.uniform(-39,39)
    z=rng.uniform(0,25)
    screen=i%6!=0
    a['Station (m)']=x;a['Depth (m)']=d
    a['Width (m)']=w;a['Height (m)']=z;a['Offset (m)']=y
    a['Backing']=float(screen)
    a.update_tag();ctx.view_layer.update()
    check(x,d,w,y,z,screen)
report=dict(source=lib.filepath,aircraft_objects=len(objects),aircraft_triangles=faces,linked_seats=len(seen),
            frame_locations=94,positions=len(stops),manual_settings=122,max_abs_calibration_error_m=largest)
print(report,flush=True)
if os.getenv('STATION_REPORT'):
    Path(os.getenv('STATION_REPORT')).write_text(json.dumps(report,indent=2)+'\n')
