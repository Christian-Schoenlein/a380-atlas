"""Assemble the self-contained edition from the packaged master and companions."""
import bpy,sys,os,json,math
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import edition

out=root/'output'
data=bpy.data
context=bpy.context
sc={int(s.name[:2]):s for s in data.scenes}
assert len(sc) in (30,32) and not data.libraries[:]
has_gear=43 in sc and 44 in sc
assert sc[1]==context.scene
main_look=sc[1].camera
source_ids={o.name:o for o in sc[1].objects}
assert len(source_ids)==3727 and main_look.name=='Hero'
names={24:'Cruise',25:'Twilight',26:'Stowed gear',27:'Night flight',28:'Moving parts'}
for j,where in enumerate(['At the gate','Day flight','Twilight','Night flight']):
    names[29+j]='Seat views • '+where
    names[33+j]='Cabin walk • '+where

if has_gear:names.update({43:'Gear retraction',44:'Landing gear study'})

def new_light(base,flight,j,ev):
    """Reuse camera rails and markers. Swap only the scenery and the aircraft."""
    copy=base.copy()
    # Scene.copy() resets ID retention. Without a real or fake user Blender
    # discards the six companion views while serialising the file.
    copy.use_fake_user=True
    sc[j]=copy
    rail=next(c for c in base.collection.children if base.camera.name in c.all_objects)
    for c in list(copy.collection.children):
        if c!=rail:copy.collection.children.unlink(c)
    assert list(copy.collection.children)==[rail]
    for c in flight.collection.children:
        if flight.camera.name not in c.all_objects:copy.collection.children.link(c)
    copy.world=flight.world
    copy.view_settings.exposure=ev
    copy.view_settings.look=flight.view_settings.look
    copy.render.use_motion_blur=False
    copy.render.filepath='//Camera tour/'+names[j]+'/'
    assert copy.camera==base.camera
    assert len(copy.timeline_markers)==len(base.timeline_markers)
    assert sum(o.type=='MESH' for o in copy.objects)==sum(o.type=='MESH' for o in flight.objects)
    assert sum(o.type=='LIGHT' for o in copy.objects)==sum(o.type=='LIGHT' for o in flight.objects)
    assert len([o for o in copy.objects if o.type=='CAMERA'])==(509 if j<=32 else 1)

def stage():
    assert sc[29].objects.get('71A')==sc[1].objects['71A']
    assert sc[33].objects.get('71A')==sc[1].objects['71A']
    assert sc[24].objects.get('71A')==sc[1].objects['71A']
    assert len(sc[28].objects)>8500
    assert len(sc[27].objects)>4600
    assert len(sc[1].objects)==len(source_ids)
    for j,(k,ev) in enumerate([(24,1.68),(25,1.97),(27,2.77)],1):
        for base in (29,33):new_light(sc[base],sc[k],base+j,ev)
    import trent_display,anatomy,installed
    more,guide,records=trent_display.build()
    sc.update(more)
    for k in (37,38,39):
        context.window.scene=sc[k];sc[k].frame_set(1)
        context.view_layer.update()
    context.window.scene=sc[1]
    sc.update(anatomy.build(sc))
    context.window.scene=sc[42]
    context.view_layer.update()
    installed.install(sc)
    context.window.scene=sc[1]
    for i,s in sorted(sc.items()):
        if i in names:s.name=f'{i:02}   '+names[i]
        if 'Aircraft' in s:del s['Aircraft']
        if 'Camera index' in s:s['Camera index']='Text Editor > 03   SEATS'
        if i in (27,28):
            control=data.objects['A380   |   '+('Controls' if i==28 else 'Cabin and flight lighting')]
            layer=s.view_layers[0]
            assert control.name in s.objects
            layer.objects.active=control
            control.select_set(True,view_layer=layer)
        s.render.use_persistent_data=False
        s.render.filepath='//Renders/'+f'{i:02} – '
        s.frame_set(1)
        assert s.camera and s.camera.name in s.objects
        print('Scene',s.name,len(s.objects),s.camera.name,flush=True)
    assert context.scene==sc[1] and main_look==sc[1].camera
    assert len(data.scenes)==len(sc)==(44 if has_gear else 42)
    assert all(s.use_fake_user for s in sc.values()),[s.name for s in sc.values() if not s.use_fake_user]
    if has_gear:
        import gear_views
        gear_views.handbook({43:sc[43],44:sc[44]},False)
    edition.assemble(dict(sorted(sc.items())))
    context.view_layer.update()
    assert not any(o.is_missing for o in data.objects)
    for x in data.images:
        if x.source=='FILE' and x.users and not x.packed_file:
            raise RuntimeError('Unpacked '+x.name)
        if x.source=='FILE' and x.packed_file:
            x.filepath_raw='//Textures/'+Path(x.filepath).name
    for s in data.scenes:
        assert not s.library
    print('All data local; materials',len(data.materials),'images',len(data.images),'objects',len(data.objects),flush=True)

import presentation
presentation.viewports(sc[1],data.texts['00   START HERE'])
stage()
path=root/os.getenv('ATLAS','build/atlas.blend')
if os.getenv('BIND_SAVE','1')=='1':
    context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path),relative_remap=False,compress=True)
    print('SAVED',path,path.stat().st_size,flush=True)
