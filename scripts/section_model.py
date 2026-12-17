"""Quick checks on the two assembled exhibits, using a local or linked master."""
import os,sys,bpy,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import anatomy
bpy.ops.wm.read_factory_settings(use_empty=True)
blank=bpy.context.scene
sc={}
for source,keys in [('output/A380-841.blend',(1,3,9,13,15,16,18)),(os.getenv('ENGINE_FILE','output/Trent 970.blend'),(37,38,39))]:
    with bpy.data.libraries.load(str(root/source),link=True) as (available,load):
        load.scenes=[n for n in available.scenes if int(n[:2]) in keys]
    for s in load.scenes:sc[int(s.name[:2])]=s
    assert all(j in sc for j in keys)
bpy.context.window.scene=sc[1]
bpy.context.view_layer.update()
for k in (37,38,39):
    bpy.context.window.scene=sc[k];sc[k].frame_set(1)
    bpy.context.view_layer.update()
bpy.context.window.scene=sc[1]
more=anatomy.build(sc)
bpy.context.window.scene=more[41]
bpy.data.scenes.remove(blank)
for k,s in more.items():
    bpy.context.window.scene=s
    s.frame_set(1)
    bpy.context.view_layer.update()
    places=[o for o in s.objects if 'seat_id' in o]
    assert len(places)==len(set(o['seat_id'] for o in places))==509
    for j in range(1,5):
        row=[o for o in s.objects if o.get('Engine')==j]
        assert len(row)>100
        assert {o['Spool'] for o in row}=={'IP','HP','LP','Fixed'}
        assert len([o for o in row if o['Half']!='Near' and o['Layer']=='Blades'])==21
    print(s.name,'all 509 seats and four engine sets',flush=True)
bpy.context.window.scene=more[41]
if os.getenv('SECTION_MODEL'):
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(root/os.getenv('SECTION_MODEL')),relative_remap=True,compress=True)
