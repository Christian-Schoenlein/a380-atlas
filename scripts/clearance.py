"""Broad-phase collection query + Blender BVH spot checks at assembly interfaces."""
import bpy,sys,numpy as np,os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from functools import lru_cache
from collections import defaultdict
s=bpy.context.scene
bpy.context.view_layer.update()
bounds={}
def items(col):
    return [ob for ob in bpy.data.collections[col].all_objects if ob.type=='MESH']
def contains(a,b,epsilon=.00035):
    for ob in [a,b]:
        if ob not in bounds:
            v=np.array([tuple(ob.matrix_world @ Vector(p)) for p in ob.bound_box])
            bounds[ob]=v.min(0),v.max(0)
    u,v=bounds[a];w,z=bounds[b]
    return np.all((v-w)>epsilon) and np.all((z-u)>epsilon)
@lru_cache(maxsize=130)
def tree(ob):
    me=ob.data
    xyz=np.empty(len(me.vertices)*3,np.float32)
    me.vertices.foreach_get("co",xyz)
    m=np.asarray(ob.matrix_world,dtype=np.float32)
    xyz=xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]
    loop=np.empty(len(me.loop_triangles)*3,np.int32)
    me.loop_triangles.foreach_get("vertices",loop)
    return BVHTree.FromPolygons(xyz.tolist(),loop.reshape(-1,3).tolist(),all_triangles=True),xyz,loop.reshape(-1,3)
def test(assembly,obs,targets,depth=.001):
    hits=0;cells=0
    for ob in obs:
        for second in targets:
            if ob==second or not contains(ob,second,depth):continue
            u,xyz,tri=tree(ob);v,xyz2,tri2=tree(second)
            cells+=1
            q=u.overlap(v)
            if q:
                hits+=1
                ids=np.asarray(q,np.int32)
                a=xyz[tri[ids[:,0]]];b=xyz2[tri2[ids[:,1]]]
                l=np.maximum(a.min((0,1)),b.min((0,1)))
                h=np.minimum(a.max((0,1)),b.max((0,1)))
                print('%s • %s / %s  [%d] '%(assembly,ob.name,second.name,len(q)),np.round(l,3),np.round(h,3))
    print('###',assembly,cells,'pairs tested,',hits,'contacts',flush=True)
wc=items('Cabin • Lavatories')
sq=items('Service • Galleys')
tr=items('Stairs & flight deck approach')
sf=items('Main • Cabin floor & side panels')+items('Upper • Cabin floor & side panels')
bb=items('Main • Headliners & overhead storage')+items('Upper • Headliners & overhead storage')
st=items('Seats • Main')+items('Seats • Upper')
fx=[o for o in sf if not ('Tracks' in o.name or 'Carved' in o.name)]
doors=[o for o in items('02   Cabin liners') if 'bustle' in o.name or 'grip' in o.name]
dressing=items('Cabin • Partitions and crew stations') if bpy.data.collections.get('Cabin • Partitions and crew stations') else []
if os.getenv('FITTINGS_ONLY')!='1':
    test('room',bb,wc)
    test('kitchen',bb,sq)
    test('lights',bb,st)
    test('access',doors,st+sq+wc)
    test('lockers',fx,st)
    test('steps',tr,st+sq+wc)
    test('monuments',sq+wc,st)
if dressing:
    test('attendant seats',dressing,st,depth=.002)
    test('vestibule',dressing,sq+wc+tr)
    test('door',dressing,doors)
    test('cornice',dressing,bb)
print("CLEARANCE END",flush=True)

