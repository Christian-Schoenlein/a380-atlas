"""Produce an orthographic render at every stop in the linked section camera.
Specify STOPS with comma separated X millimetres. Does not resave the camera.
"""
from pathlib import Path
import bpy,sys,os,json,math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig
ctx=bpy.context
s=ctx.scene
a=s.objects['A380   |   Section']
cam=s.camera
folder=Path('build/stations')
index=json.loads((folder/'index.json').read_text())
dest=Path(os.environ.get('DEST',folder/'renders'));dest.mkdir(exist_ok=True,parents=True)
samples=int(os.environ.get('SAMPLES','28'))
pxm=int(os.environ.get('PX_METRE','108'))
assert pxm%2==0
rig.configure(s,samples)
s.render.film_transparent=True
s.render.image_settings.color_mode='RGBA'
s.cycles.adaptive_threshold=float(os.environ.get('NOISE','.016'))
wanted={int(i)for i in os.getenv('STOPS','').split(',') if i}
assert wanted<={q['mm']for q in index['stations']}
for j,row in enumerate(index['stations'],1):
    mm=row['mm']
    if wanted and mm not in wanted:continue
    destpath=dest/f'{mm:05d}.png'
    if os.getenv('RESUME','1')=='1'and destpath.is_file():continue
    width,height=row['width'],row['height']
    centre=row['base']+.5*height
    w,h=round(width*pxm),round(height*pxm)
    s.render.resolution_x=w;s.render.resolution_y=h
    a['Width (m)']=width;a['Height (m)']=centre
    a.update_tag();s.frame_set(j);ctx.view_layer.update()
    assert abs(cam.matrix_world.translation.x+cam.data.clip_start-mm*.001)<.00001
    assert abs(cam.data.clip_end-cam.data.clip_start-index['depth'])<.00001
    for u,v in [(0,0),(.49,.46),(-.49,-.40)]:
        point=Vector((mm*.001+.01,-u*width,centre+v*height))
        ndc=world_to_camera_view(s,cam,point)
        assert abs(ndc.x-.5-u)<.000003 and abs(ndc.y-.5-v)<.000003,(j,ndc,u,v,cam.data.ortho_scale)
    tmp=dest/f'.{mm:05d}-working.png'
    rig.render(s,cam,tmp,w,h,samples,.20)
    tmp.replace(destpath)
    print(f'{j:03d} / 267   {mm} mm   {w} by {h}',flush=True)
print('All requested stations rendered',flush=True)
