"""Verify the swept walking eye on the actual curved and straight stairways."""
import bpy,sys,numpy as np,math,json,os
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
s=bpy.context.scene
assert s.name[:2]=='01'
doc=json.loads((root/'build/walk.json').read_text())
geometry=[o for o in s.objects if o.type=='MESH' and not o.hide_render and not o.users_collection[0].name.startswith('Studio')]
probes=np.array(doc['stairs'])[:,:,:3]
bodies=probes[:,None,:,:]-np.array([.0,.165,.33,.495,.66,.825,.99,1.155])[None,:,None,None]*np.array([0,0,1.])
dists=np.full(bodies.shape[:-1],1e3)
trials=0
nearest=np.full_like(dists,'',dtype='U64')
for ob in geometry:
    a=np.asarray([tuple(ob.matrix_world@Vector(p)) for p in ob.bound_box])
    b=np.maximum(np.maximum(a.min(axis=0)-bodies,bodies-a.max(axis=0)),0)
    candidates=np.where(np.sum(b*b,axis=3)<.47**2)
    if not len(candidates[0]):continue
    mesh=ob.data
    xyz=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    ix=np.empty((len(mesh.loop_triangles),3),'i4')
    mesh.loop_triangles.foreach_get('vertices',ix.ravel())
    matrix=np.asarray(ob.matrix_world,dtype='f')
    xyz=xyz@matrix[:3,:3].T+matrix[:3,3]
    tree=BVHTree.FromPolygons(xyz.tolist(),ix.tolist(),all_triangles=True)
    for i in zip(*candidates):
        trials+=1
        pt,normal,it,d=tree.find_nearest(bodies[i],.52)
        if pt is not None and d<dists[i]:
            dists[i]=d;nearest[i]=ob.name
for i in [0,1]:
    for j in range(len(dists[i])):
        f=dists[i,j].argmin()
        print('Aft' if i else 'Fwd',j,f,'minimum',round(float(dists[i,j,f]),4),nearest[i,j,f],bodies[i,j,f])
print('Checked',trials,'adjacent surfaces on both stairs',flush=True)
assert dists[:,0].min()>.11
assert dists[:,:6].min()>.08
print('Clear passage in both directions.',flush=True)
