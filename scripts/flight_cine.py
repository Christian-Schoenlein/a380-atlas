"""Render original moving-camera plates from the native departure timeline."""
from pathlib import Path
import bpy,sys,os
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
import formation as n,flight_path as fp,rig
dest=Path(os.environ.get('DEST','qa/flight-cine'))
dest.mkdir(exist_ok=True,parents=True)
frames=list(map(int,os.getenv('FRAMES',','.join(map(str,fp.frames()))).split(',')))
s=next(s for s in bpy.data.scenes if s.name.startswith('50 '))
ctx=bpy.context;ctx.window.scene=s
samples=int(os.getenv('SAMPLES','10'))
rig.configure(s,samples)
s.view_settings.look='AgX - High Contrast'
s.cycles.adaptive_threshold=float(os.environ.get('NOISE','.024'))
s.render.use_persistent_data=True
s.render.use_motion_blur=True;s.render.motion_blur_shutter=.32
s.render.resolution_x=int(os.environ.get('WIDTH','1000'))
s.render.resolution_y=int(os.environ.get('HEIGHT',str(round(s.render.resolution_x*.575))))
s.animation_data_clear()
s.timeline_markers.clear()
points=fp.hull(s)
lenses={}
for lo,hi,cut in fp.ranges():
    if not any(lo<=f<hi for f in frames):continue
    cam=rig.camera(s.collection,'Tracking '+str(lo),(-40,-20,9),(31,0,6))
    cam.rotation_mode='QUATERNION'
    cam.data.sensor_fit='HORIZONTAL';cam.data.clip_start=.14
    for f,eye,q,lens,sx,sy,exposure in fp.path(cut,lo,hi,n.SHOTS,points):
        cam.location=eye;cam.rotation_quaternion=q
        cam.data.lens=lens;cam.data.shift_x=sx;cam.data.shift_y=sy
        for key in ('location','rotation_quaternion'):cam.keyframe_insert(data_path=key,frame=f)
        for key in ('lens','shift_x','shift_y'):cam.data.keyframe_insert(data_path=key,frame=f)
        if lo<=f<hi:lenses[f]=(cam,exposure)
    for o in (cam,cam.data):
        for fc in n.fcurves(o):
            for key in fc.keyframe_points:key.interpolation='LINEAR'
for f in frames:
    out=dest/f'{f:04d}.png'
    if os.getenv('RESUME')=='1'and out.is_file():continue
    camera,ev=lenses[f]
    s.camera=camera;s.frame_set(f);s.view_settings.exposure=ev
    tmp=out.with_name('.'+out.stem+'-building.png')
    s.render.filepath=str(tmp)
    bpy.ops.render.render(write_still=True)
    tmp.replace(out)
    print(f,'of',fp.LENGTH,'on',camera.name,flush=True)
s.render.use_persistent_data=False
