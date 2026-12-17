"""Validate all 2,036 seat camera bindings and render a named subset in four skies.

Run with scripts/blender MASTER.blend -P scripts/seat_optics.py. Use SEAT_PROOFS
for the output directory and SEAT_IDS for a comma-separated list. Optional
REFRESH_MASTER writes a NEW file with the selected optics updated from the
seatview script. It refuses to move a camera or replace an existing master.
"""
from pathlib import Path
import bpy,json,os,sys,math
from mathutils import Vector

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from seatview import eye
import rig

scenes={int(t.name[:2]):t for t in bpy.data.scenes}
assert len(scenes)==50 and not bpy.data.libraries
ctx=bpy.context
original=Path(bpy.data.filepath).resolve()
refresh=os.getenv('REFRESH_MASTER')
dest=Path(os.getenv('SEAT_PROOFS','qa/camera-proof')).resolve()
dest.mkdir(exist_ok=True,parents=True)
picks=os.getenv('SEAT_IDS','76D,76E,76F,76G').split(',')
assert len(picks)==len(set(picks)) and picks
assert ctx.scene==scenes[1]
ctx.view_layer.update()
cards={o['seat_id']:o for o in scenes[1].objects if 'seat_id' in o}
assert len(cards)==509 and set(picks)<=cards.keys()
poses={k:eye(k,o['travel_class'],o.matrix_world) for k,o in cards.items()}
cameras={}
targets={}
sequences={}
for n in range(29,33):
    s=scenes[n]
    markers=sorted(s.timeline_markers,key=lambda m:m.frame)
    assert len(markers)==509 and {m.name for m in markers}==set(cards)
    assert [m.frame for m in markers]==list(range(1,510))
    targets[n]={m.name:m for m in markers if m.name in picks}
    sequences[n]=[m.name for m in markers]
    for m in markers:
        c=m.camera
        ident=m.name
        assert c['Seated at']==ident and c.type=='CAMERA' and c.parent is None
        assert len(c.constraints)==0 and c.animation_data is None
        if c in cameras:
            assert cameras[c]==ident
        cameras[c]=ident
assert all(v==sequences[29] for v in sequences.values())
summary=dict(seats=len(poses),bindings=4*len(poses),camera_objects=len(cameras),
             environments=[scenes[n].name for n in targets],views={},max_position_error_mm=0.,
             max_direction_error=0.,max_lens_error_mm=0.)
for c,ident in cameras.items():
    pose=poses[ident]
    location=Vector(pose['eye'])
    look=Vector(pose['direction'])
    lens=pose['lens']
    dist=(c.location-location).length
    assert dist<1e-5 and abs(c.data.sensor_width-36)<1e-6
    before=c.location.copy()
    if refresh and ident in picks:
        target=location+look
        c.rotation_euler=(target-location).to_track_quat('-Z','Y').to_euler()
        c.data.lens=lens
    assert c.location==before
    actual=c.rotation_euler.to_quaternion()@Vector((0,0,-1))
    err=(actual-look).length
    focal=abs(c.data.lens-lens)
    assert err<1e-5 and focal<.0001,(c.name,ident,actual,look,err,focal)
    summary['max_position_error_mm']=max(summary['max_position_error_mm'],dist*1000)
    summary['max_direction_error']=max(summary['max_direction_error'],err)
    summary['max_lens_error_mm']=max(summary['max_lens_error_mm'],focal)
    if ident in picks:summary['views'][ident]=dict(pose,frame=targets[29][ident].frame)
assert set(summary['views'])==set(picks)
if refresh:
    target=Path(refresh).resolve()
    assert target!=original and target.parent.is_dir() and not target.exists()
    assert target.suffix=='.blend'
    ctx.preferences.filepaths.save_version=0
    ctx.view_layer.update()
    assert ctx.scene==scenes[1] and ctx.scene.frame_current==1
    assert {'FINISHED'}==bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,copy=True)
    print('New master',target,target.stat().st_size,flush=True)
else:
    (dest/'Cameras.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print('Checked seat cameras',summary['bindings'],summary['camera_objects'],flush=True)
    for n in range(29,33):
        if str(n) not in os.getenv('SEAT_SCENES','29,30,31,32').split(','):continue
        s=scenes[n]
        ctx.window.scene=s
        rig.configure(s,int(os.getenv('SEAT_SAMPLES','32')))
        s.cycles.adaptive_threshold=.016
        s.view_settings.exposure=[1.74,1.68,1.97,2.77][n-29]
        if n in (30,31):s.view_settings.look='AgX - High Contrast'
        s.render.resolution_x=1600
        s.render.resolution_y=920
        s.render.resolution_percentage=100
        s.render.image_settings.file_format='JPEG'
        s.render.image_settings.quality=96
        s.render.use_persistent_data=True
        for ident in picks:
            m=targets[n][ident]
            out=dest/f'{n:02d}-{ident}.jpg'
            s.frame_set(m.frame)
            ctx.view_layer.update()
            assert s.camera==m.camera and s.camera['Seated at']==ident
            actual=s.camera.matrix_world
            assert (actual.translation-Vector(poses[ident]['eye'])).length<1e-5
            assert (actual.to_quaternion()@Vector((0,0,-1))-Vector(poses[ident]['direction'])).length<1e-5
            if out.exists():
                assert out.read_bytes()[-2:]==bytes([255,217])
                continue
            s.render.filepath=str(out)
            assert {'FINISHED'}==bpy.ops.render.render(write_still=True,scene=s.name)
        s.render.use_persistent_data=False
print('Camera pass complete',flush=True)
