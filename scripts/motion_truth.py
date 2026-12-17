"""Record the evaluated control companion at stops within every shot.

Use actual Blender world matrices, shape weights and render visibility, without
reconstructing control values or parsing driver expressions.
"""
import bpy,sys,numpy as np,os,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=bpy.context.scene
assert s.name=='A380 • Controls'
motion=json.loads((root/'build/motion.json').read_text())
obs={o.name:o for o in s.objects if o.type=='MESH'}
names=[i['name'] for i in motion['items']]
assert len(names)==len(set(names))
parts=[obs[n] for n in names]
t=set([1,39,67,118,123,128,134,148,174,217,248,273,332,358,423,442,461,506,552,602,638,662,
       683,696,729,752,783,824,842,875,908,918,928,941,954,970,985,998,1013,1063,1119,1150,1153,1164,
       1178,1193,1204,1215,1237,1246,1252,1269,1279,1286,1294,1305,1320])
stops=sorted(t|{q.frame for q in s.timeline_markers})
if os.getenv('ALL_FRAMES','1')=='1':stops=list(range(1,s.frame_end+1))
world=np.zeros((len(stops),len(parts),4,4),'f')
show=np.zeros((len(stops),len(parts)),bool)
weights=np.zeros((len(stops),len(parts),max(len(i.get('drivers',[])) for i in motion['items'])),'f')
for j,f in enumerate(stops):
    s.frame_set(f)
    bpy.context.view_layer.update()
    world[j]=np.array([np.asarray(o.matrix_world) for o in parts],dtype='f')
    show[j]=[not o.hide_render for o in parts]
    for k,obj in enumerate(parts):
        if not obj.data.shape_keys:continue
        w=[key.value for key in obj.data.shape_keys.key_blocks[1:]]
        weights[j,k,:len(w)]=w
    if j%10==0:print('Motion reference',j,f,show[j].sum(),flush=True)
assert np.isfinite(world).all() and np.isfinite(weights).all()
out=root/'build/poses.npz'
np.savez_compressed(out,frames=stops,names=names,world=world,show=show,weights=weights)
print('Saved native animation reference',out.stat().st_size,world.shape,weights.shape)
