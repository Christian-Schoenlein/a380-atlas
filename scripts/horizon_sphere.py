"""Reproject the same fictional apron used for the Cycles gallery into the viewer."""
import bpy,sys
from pathlib import Path
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base/'src'))
import rig,studio,apron
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
rig.configure(s,12)
apron.environment(s);apron.apron()
v=studio.collection('View')
c=rig.camera(v,'Horizon',(27,0,6.84),(-30,0,6.84),lens=32)
c.data.type='PANO';c.data.panorama_type='EQUIRECTANGULAR'
s.camera=c;s.render.resolution_x=5120;s.render.resolution_y=2560
s.render.image_settings.file_format='JPEG'
s.render.image_settings.quality=94
s.view_settings.exposure=.29
s.render.filepath=str(base/'build/airfield.jpg')
bpy.ops.render.render(write_still=True)
