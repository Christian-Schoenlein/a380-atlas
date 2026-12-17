"""Build the standalone engine, its four scenes and 30 lenses in Blender."""
from pathlib import Path
import bpy,sys,os,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import trent_display as display,edition,presentation
bpy.ops.wm.read_factory_settings(use_empty=True)
sc,guide,records=display.build(bpy.context.scene)
s=sc[37]
bpy.context.window.scene=s
edition.write('02   REFERENCES',(root/'SOURCES.md').read_text())
presentation.viewports(s,guide)
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            v=a.spaces.active;d=v.region_3d
            v.clip_start=.003
            d.view_location=(3.303,0,-.139)
            d.view_distance=9.9
layer=bpy.context.view_layer
actor=s.objects[display.CTL]
layer.objects.active=actor
actor.select_set(True)
layer.update()
bpy.context.preferences.filepaths.save_version=0
path=root/os.getenv('ROTOR','output/Trent 970.blend')
path.with_suffix('.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(path),relative_remap=False,compress=True)
print('Saved',path,path.stat().st_size,flush=True)
