"""Exercise Blender's own UI renderer and save only its test-window framebuffer."""
from pathlib import Path
import bpy,sys,runpy,os,traceback
os.nice(10)
folder=Path(os.environ['SCREEN_DIR'])
base=Path(__file__).resolve().parents[1]
test=Path(os.getenv('INSPECTOR',base/'inspector/A380_Inspector.py')).resolve()
assert not bpy.app.background and Path(bpy.data.filepath).name in ('A380-Complete.blend','A380.blend')
assert str(folder.resolve())==os.environ['SCREEN_DIR']
assert os.environ['BLENDER_USER_CONFIG']==str(folder/'config')
for key in ('show_splash','use_save_prompt'):
    if hasattr(bpy.context.preferences.view,key):setattr(bpy.context.preferences.view,key,False)
print('Section display',[(field.identifier,field.is_readonly)for field in bpy.types.RegionView3D.bl_rna.properties if 'clip' in field.identifier],flush=True)
if os.environ.get('DEPTH')=='1':
    sys.path.insert(0,str(base/'src'))
    import viewdepth
    viewdepth.configure({int(s.name[:2]):s for s in bpy.data.scenes})
steps=iter(['before','overview','section','deck','nose','restore','repeat','motion','flight','night']+
           (['access']if len(bpy.data.scenes)>=48 else [])+(['rig']if len(bpy.data.scenes)>=49 else [])+(['departure']if len(bpy.data.scenes)>=50 else [])+['done'])
def run():
    where=next(steps)
    try:
        w=bpy.context.window_manager.windows[0]
        area=next(a for a in w.screen.areas if a.type=='VIEW_3D')
        region=next(r for r in area.regions if r.type=='UI')
        with bpy.context.temp_override(window=w,area=area):
            if where=='done':
                (folder/'OK').write_text('Inspector UI checked in '+bpy.app.version_string)
                bpy.ops.wm.quit_blender()
                return
            if where in ('overview','section','deck','nose','restore','repeat'):
                # Keep the diagnostic camera, frame and overlay state fixed.
                # All actions affect only this temporary test window.
                if w.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
                if w.scene.frame_current!=1:w.scene.frame_set(1)
                area.spaces.active.overlay.show_overlays=False
                assert w.scene.name.startswith('01 ')
                assert w.scene.camera.name=='Hero'
            area.tag_redraw()
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP',iterations=2)
            pic=folder/(where+'.png')
            assert bpy.ops.screen.screenshot(filepath=str(pic))=={'FINISHED'}
            assert pic.is_file()and pic.stat().st_size>10000
            print('Compared',where,w.scene.name,'region',region.width,region.height,
                getattr(region,'active_panel_category','absent'),pic.stat().st_size,flush=True)
            if where=='before':runpy.run_path(str(test),run_name='__main__')
            if where=='overview':
                nav=bpy.context.window_manager.a380_inspector
                print('Clip operator',bpy.ops.view3d.clip_border.get_rna_type().properties.keys(),flush=True)
                nav.section=True
            if where in ('section','deck'):
                v=area.spaces.active.region_3d
                print('Clipped?',v.use_clip_planes,tuple(v.clip_planes[0]),flush=True)
                assert v.use_clip_planes
            if where=='section':
                nav=bpy.context.window_manager.a380_inspector
                nav.axis='Z';nav.keep_far=False;nav.station=.415
            if where=='deck':
                nav=bpy.context.window_manager.a380_inspector
                nav.axis='X';nav.station=.18
            if where=='nose':
                nav=bpy.context.window_manager.a380_inspector
                nav.section=False
            if where=='restore':
                nav=bpy.context.window_manager.a380_inspector
                nav.axis='Y';nav.keep_far=True;nav.station=.5;nav.section=True
            if where=='repeat':bpy.ops.a380.go(scene_id=28,frame=417)
            if where=='motion':bpy.ops.a380.go(scene_id=41,frame=5)
            if where=='flight':
                bpy.context.window_manager.a380_inspector.code='1A'
                bpy.context.window_manager.a380_inspector.light='3'
                bpy.ops.a380.place(lying=True)
            if where=='night' and len(bpy.data.scenes)>=48:
                bpy.ops.a380.go(scene_id=48,frame=385)
                bpy.ops.a380.drive(enabled=False)
            if where=='access' and len(bpy.data.scenes)>=49:
                bpy.ops.a380.go(scene_id=49,frame=1689)
            if where=='rig' and len(bpy.data.scenes)>=50:
                bpy.ops.a380.go(scene_id=50,frame=25)
                bpy.ops.a380.drive(enabled=True)
        return 2.75 if where=='before' else 1.65
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        bpy.ops.wm.quit_blender()
        return
bpy.app.timers.register(run,first_interval=2.)
