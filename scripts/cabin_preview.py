"""Fast local travel proof on the native seat and bin meshes."""
import os,sys,re,bpy
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path[:0]=[str(src.parent/'src')]
import seats,cabin_motion,studio,ceiling
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
studio.paint();seats.build();ceiling.build()
bpy.context.view_layer.update()
source={o.name:o for o in s.objects}
ctrl=bpy.data.objects.new('A380   |   Controls',None)
s.collection.objects.link(ctrl)
ctrl['Play example']=0.
def prop(k,*args):ctrl[k]=0.
cabin_motion.install(prop)
def drive(block,key,index,prop,expr):
    d=(block.driver_add(key) if index is None else block.driver_add(key,index)).driver
    d.type='SCRIPTED'
    v=d.variables.new();v.name='u';v.type='SINGLE_PROP'
    v.targets[0].id=ctrl;v.targets[0].data_path='["'+prop+'"]'
    d.expression=expr
for name,o in source.items():
    if cabin_motion.replace(name) or 'pose_delta' in o:
        for c in list(o.users_collection):c.objects.unlink(o)
        o.name='Single mesh • '+name
cabin_motion.build(source,studio.collection('Cabin fittings'),studio.collection('Joints'),drive)
exec((src/'cabin_fit.py').read_text())

