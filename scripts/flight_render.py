"""Render the flight model and selected unskinned recesses from its own cameras."""
import bpy,sys,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig
records=os.getenv('PICKS','')
if not records:
    records='01/'+os.getenv('FRAMES',','.join(str(i) for i in range(1,bpy.context.scene.frame_end+1)))
dest=root/os.getenv('DEST','qa/flight')
dest.mkdir(parents=True,exist_ok=True)
for chapter in records.split(';'):
    idx,frames=chapter.split('/')
    s=next(s for s in bpy.data.scenes if s.name.startswith(idx+' '))
    bpy.context.window.scene=s
    rig.configure(s,int(os.getenv('SAMPLES','10')))
    s.render.resolution_x=int(os.getenv('WIDTH','1152'))
    s.render.resolution_y=int(os.getenv('HEIGHT',round(s.render.resolution_x*.575)))
    s.cycles.adaptive_threshold=float(os.getenv('NOISE','.031'))
    s.render.use_persistent_data=True
    if s.name.startswith(('01','02','43','44')):s.view_settings.look='AgX - High Contrast'
    if os.getenv('STATIC')=='1':s.render.use_motion_blur=False
    if frames=='all':frames=','.join(str(j) for j in range(1,s.frame_end+1))
    for i in [int(a) for a in frames.split(',')]:
        s.frame_set(i)
        s.view_settings.exposure=s.camera['exposure']
        pic=dest/(idx+'-'+str(i).zfill(2)+'.png')
        if os.getenv('LIBRARY')=='1':
            pic=dest/(str(int(idx)+int(os.getenv('OFFSET','23')))+' '+s.camera.name.split('•')[-1].strip()+'.png')
        if pic.exists() and os.environ.get('RESUME')=='1':continue
        tmp=pic.with_name('.'+pic.stem+'-partial.png')
        s.render.filepath=str(tmp)
        bpy.ops.render.render(write_still=True)
        tmp.replace(pic)
        print('Flight',i,s.camera.name,flush=True)
    s.render.use_persistent_data=False
