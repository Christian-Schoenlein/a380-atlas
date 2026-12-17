"""Integration check against the live stair and galley meshes. No scene save."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from studio import *
from mathutils.bvhtree import BVHTree
import lavatories, stairs, galleys
bpy.ops.wm.read_factory_settings(use_empty=True)
paint()
rooms=lavatories.build()
old=set(bpy.data.objects)
stairs.build()
galleys.build()
bpy.context.view_layer.update()
def bvh(ob):
    return BVHTree.FromPolygons([ob.matrix_world@v.co for v in ob.data.vertices],[tuple(p.vertices) for p in ob.data.polygons])
def bounds(ob):
    xyz=np.array([tuple(ob.matrix_world@Vector(u)) for u in ob.bound_box])
    return xyz.min(0),xyz.max(0)
hits=[]
for adjacent in set(bpy.data.objects)-old:
    if adjacent.type!='MESH':continue
    a,c=bounds(adjacent)
    tree=None
    for k,room in rooms.items():
        for ob in room:
            if ob.type!='MESH':continue
            u,v=bounds(ob)
            if np.any((a>=v)|(c<=u)):continue
            if tree is None:tree=bvh(adjacent)
            contacts=tree.overlap(bvh(ob))
            if contacts:
                pts=np.array([tuple(adjacent.matrix_world@adjacent.data.polygons[i].center) for i,j in contacts])
                print(adjacent.name,ob.name,len(contacts),np.round(pts.min(0),4),np.round(pts.max(0),4))
                hits.append(ob.name)
print('Lavatory components intersecting stair or galley meshes:',len(hits),flush=True)
assert not hits
