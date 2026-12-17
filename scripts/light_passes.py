"""Produce full-precision reference light transport passes for verification.

Run with scripts/blender MODEL.blend -P scripts/light_passes.py. Nothing is
saved back to the source file. Validation passes never ship in the viewer.
"""
import bpy,sys,os,json,base64,zlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig

dst=root/os.getenv('CHECK_DIR','build/pass-check')
dst.mkdir(exist_ok=True,parents=True)
steps=os.getenv('CAMERAS','01-37 01-39 01-63 01-48 01-43 01-21 01-32 01-38 01-26 01-44 01-59').split()
catalog=json.loads((root/'build/web/manifest.json').read_text())['scenes']
def seated_catalogue():
    f=root/os.getenv('ATLAS_DIR','output/A380 Atlas')/'Atlas'/'catalogue.js'
    return json.loads(zlib.decompress(base64.b64decode(json.loads(f.read_text().split('=',1)[1]))))

current=None
seats=None
for key in steps:
    parts=key.split('-')
    if len(parts)==3:
        if not seats:seats=seated_catalogue()
        hour,pose,sid=parts
        assert pose in ('bed','sit') and hour in ('airfield','night','cruise','twilight')
        lying=pose=='bed'
        idx=dict(airfield='46' if lying else '01',night='47' if lying else '27',cruise='24',twilight='25')[hour]
        assert not lying or idx in {'46','47'}
        eye=(seats['beds']['eyes'] if lying else seats['eyes'])[sid]
    else:idx,frame=parts
    scene=next(s for s in bpy.data.scenes if s.name.startswith(idx+' '))
    if current!=scene:
        if current:current.render.use_persistent_data=False
        current=scene
        bpy.context.window.scene=scene
        rig.configure(scene,int(os.environ.get('SPP','160')))
        scene.cycles.use_denoising=False
        if 'CLAMP' in os.environ:scene.cycles.sample_clamp_indirect=float(os.environ['CLAMP'])
        scene.cycles.use_adaptive_sampling=False
        w=int(os.environ.get('WIDTH','560'))
        scene.render.resolution_x=w
        scene.render.resolution_y=round(w*.575)
        scene.render.image_settings.media_type='MULTI_LAYER_IMAGE'
        scene.render.image_settings.file_format='OPEN_EXR_MULTILAYER'
        scene.render.image_settings.color_depth='32'
        scene.render.image_settings.exr_codec='ZIP'
        for layer in scene.view_layers:
            for name in ['diffuse_direct','diffuse_indirect','diffuse_color','glossy_direct','glossy_indirect','glossy_color','emit','position','normal','z']:
                setattr(layer,'use_pass_'+name,True)
    pinned=[]
    if len(parts)==3:
        from mathutils import Vector
        scene.frame_set(eye.get('frame',1))
        origin=Vector(eye['eye'])
        scene.camera=rig.camera(scene.collection,'Measurement '+key,origin,
            origin+Vector(eye['direction']),lens=eye['lens'])
        scene.camera.data.clip_start=.009
        # A render re-evaluates the timeline camera, even in a static
        # frame. Temporarily point its markers at the measurement eye.
        for marker in scene.timeline_markers:
            if marker.camera:
                pinned.append((marker,marker.camera))
                marker.camera=scene.camera
    else:
        # Animated chapters have irregular film markers. The still can sit
        # several frames into a shot, after a panel or control reaches its stop.
        camera=next(q for q in catalog[idx]['cameras'] if q['frame']==int(frame))
        native=camera.get('native',int(frame))
        scene.frame_set(native)
        assert scene.camera==next(m.camera for m in scene.timeline_markers if m.frame==camera.get('mark',native))
        assert max(abs(u-v) for u,v in zip(scene.camera.matrix_world.translation,camera['world'][12:15]))<.002
    scene.render.filepath=str(dst/(key+'.exr'))
    print('Checking',key,scene.camera.name,scene.view_settings.exposure,flush=True)
    bpy.ops.render.render(write_still=True,scene=scene.name)
    if pinned:
        assert (origin-scene.camera.matrix_world.translation).length<.0002
        for marker,camera in pinned:marker.camera=camera
