"""Render marked views in the open .blend. SHOTS is a comma list of name or scene/frame."""
import bpy,sys,os,json
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'src'))
import rig
def render():
    directory=base/os.environ.get('OUT','qa/test')
    directory.mkdir(exist_ok=True,parents=True)
    names=os.environ.get('SHOTS','').split(',')
    w=int(os.environ.get('WIDTH','1152'))
    samples=int(os.environ.get('SAMPLES','10'))
    todo=[]
    for s in sorted(bpy.data.scenes,key=lambda x:x.name):
        for m in sorted(s.timeline_markers,key=lambda m:m.frame):
            tag=s.name[:2]
            key=tag+'/'+str(m.frame)
            name=m.camera.name
            if 'all' not in names and name not in names and key not in names and tag+'/*' not in names:continue
            if tag=='02' and name in names and key not in names and tag+'/*' not in names and 'all' not in names:continue
            out=directory/((tag+' ' if os.environ.get('PREFIX','yes')=='yes' else '')+name+'.png')
            if os.environ.get('RESUME')=='1' and out.exists():continue
            todo.append((s,m,out))
    print('Tour views to render',len(todo),flush=True)
    assert todo or os.environ.get('RESUME')=='1',names
    current=None
    for s,m,out in todo:
        if s!=current:
            if current:current.render.use_persistent_data=False
            current=s
            bpy.context.window.scene=s
            rig.configure(s,samples)
            s.cycles.adaptive_threshold=float(os.environ.get('NOISE','.023'))
            s.render.resolution_x=w;s.render.resolution_y=int(os.environ.get('HEIGHT',str(round(w*.575))))
            s.cycles.use_denoising=True
            if os.getenv('ALPHA'):s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA'
        s.frame_set(m.frame)
        assert s.camera==m.camera,(s.name,m.frame,m.camera.name,s.camera.name)
        assert abs(s.view_settings.exposure-m.camera.get('exposure',.15))<.003,(s.name,s.view_settings.exposure)
        s.render.filepath=str(out)
        bpy.ops.render.render(write_still=True,scene=s.name)
        print('RENDER',out.name,flush=True)
if __name__=='__main__':render()

