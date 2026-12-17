"""Open the independently animated glTF in a clean Blender session."""
from pathlib import Path
import bpy,sys,numpy as np,os
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import rig,exhibition
from studio import area,collection
source='build/trial-gear.glb' if os.getenv('TRAVEL_DRAFT')=='1' else 'output/Portable/Landing gear.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.fps=24
bpy.ops.import_scene.gltf(filepath=str(root/source),import_pack_images=True)
bpy.context.view_layer.update()
tyres=[o for o in s.objects if o.type=='MESH' and o.get('tyre')]
assert len(tyres)==22,len(tyres)
assert all(o.animation_data and o.animation_data.action for o in tyres)
assert all(not o.is_missing and not o.data.is_missing for o in tyres)
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE' and i.users)
print('Reimported',len(tyres),'tyres and',sum(o.get('door',0) for o in s.objects),'leaves')
def at(f):
    s.frame_set(f)
    return np.array([o.matrix_world for o in tyres])
start=int(min(o.animation_data.action.frame_range[0] for o in tyres))
end=int(max(o.animation_data.action.frame_range[1] for o in tyres))
assert end-start==480,(start,end)
for f in (0,24,41,90,116,132,165,180,200,211):
    assert np.allclose(at(start+f),at(end-f),atol=.00005)
low=at(start);high=at(start+240)
assert np.all(np.max(abs(low-high),axis=(1,2))>.15)
print('The 20-second cycle replays identically in both directions.',flush=True)
if os.getenv('PROOF')=='1':
    rig.configure(s,12)
    studio=collection('Proof',s.collection)
    s.collection.children.link(exhibition.lightbox())
    world=bpy.data.worlds.new('Studio');world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.24,.311,.38,1.)
    s.world=world
    area('Softbox',(32,-9,2),(34,0,2),5.65,1900,studio,(.86,.94,1),3.1)
    s.render.resolution_x=1024;s.render.resolution_y=588
    for f,eye,aim,lens in [(5,(1.451,-5.286,1.914),(3.763,.024,1.638),36),(121,(29.721,-2.788,.175),(33.435,-5.344,2.386),29),(342,(39.4,8.85,1.21),(37.88,2.45,2.17),34)]:
        s.frame_set(start+f)
        s.camera=rig.camera(studio,'Reimport',eye,aim,lens)
        s.render.filepath=str(root/f'qa/import-gear-{f}.png')
        bpy.ops.render.render(write_still=True)
