"""Numerical interference checks. Run with scripts/blender -P scripts/holds_verify.py."""
import sys,os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
from section import surface
from mathutils.bvhtree import BVHTree
import holds
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
paint()
holds.build()
bpy.context.view_layer.update()
objects=[ob for ob in sc.objects if ob.type=='MESH']
def points(ob):
    v=np.empty(len(ob.data.vertices)*3,dtype=np.float32)
    ob.data.vertices.foreach_get('co',v)
    m=np.asarray(ob.matrix_world)
    return v.reshape(-1,3)@m[:3,:3].T+m[:3,3]
def bvh(ob):
    me=ob.data
    f=np.empty(len(me.loop_triangles)*3,dtype=np.int32)
    me.loop_triangles.foreach_get('vertices',f)
    return BVHTree.FromPolygons(points(ob),f.reshape(-1,3),all_triangles=True)
def box(ob):
    v=np.asarray([ob.matrix_world@Vector(q) for q in ob.bound_box])
    return np.array([v.min(0),v.max(0)])
def hit(a,b):
    return not (np.any(a[1]<b[0]) or np.any(a[0]>b[1]))
mins=[]
allvs=[]
def skin_tree(x0,x1):
    xs=np.linspace(x0,x1,1+round((x1-x0)*15))
    ys=np.linspace(0,2.67,137)
    vs=[(x,y,surface(float(x),float(y),False)) for x in xs for y in ys]
    ny=len(ys)
    fs=[(q,q+1,q+ny+1,q+ny) for i in range(len(xs)-1) for j in range(len(ys)-1) for q in (i*ny+j,)]
    return BVHTree.FromPolygons(vs,fs)
trees=[skin_tree(6,24.5),skin_tree(31,53)]
for ob in objects:
    p=points(ob)
    high=p[p[:,2]>4.965]
    if len(high):
        assert 'companionway' in ob.name and high[:,0].min()>=18.52 and high[:,0].max()<=19.35 and abs(high[:,1]).max()<=.416
        assert high[:,2].max()<5.15001
    allvs.append(p)
    q=p.copy();q[:,1]=abs(q[:,1])
    tree=trees[int(q[0,0]>30)]
    dist,i=min((tree.find_nearest(v)[3],i) for i,v in enumerate(q))
    mins.append((dist,ob.name,q[i].round(5).tolist()))
    if dist<.18:print('Tight',dist,ob.name,q[i],surface(q[i][0],q[i][1],False))
v=np.vstack(allvs)
print('Envelope',v.min(0),v.max(0),'clearance',sorted(mins)[:7],flush=True)
print('Total vertices',len(v),'number of berths',sum('formed module' in ob.name for ob in objects),flush=True)
assert sum('formed module' in ob.name for ob in objects)==12
assert sum('• LD3' in ob.name for ob in objects)==12
assert len(sc.objects)<400
assert sum(len(me.loops)-2*len(me.polygons) for me in {ob.data for ob in objects})<1_500_000
for me in {ob.data for ob in objects}:
    assert not me.validate(verbose=False),me.name
print('Valid unique meshes',len({ob.data for ob in objects}),'lights',sum(ob.type=='LIGHT' for ob in sc.objects),flush=True)
bounds={ob:box(ob) for ob in objects}
seen=set(sc.objects)
cache={};conflicts=[]
freight=[o for o in objects if 'Freight' in o.users_collection[0].name]
internal=[]
for f in freight:
    tree=bvh(f)
    for o in objects:
        if o in freight or not hit(bounds[f],bounds[o]):continue
        if o not in cache:cache[o]=bvh(o)
        pairs=tree.overlap(cache[o])
        if pairs:
            if not internal:
                for i,j in pairs[:8]:
                    vs=points(o)[list(o.data.loop_triangles[j].vertices)]
                    print('Contact point',vs.mean(0))
            internal.append((f.name,o.name,len(pairs)))
print("Freight contacts",internal,flush=True)
for part in os.getenv('CHECK','decks,stairs,wings,machinery,skin,belly').split(','):
    if not part:continue
    __import__(part).build()
    bpy.context.view_layer.update()
    other=set(sc.objects)-seen;seen.update(other)
    count=0
    for ob in other:
        if ob.type!='MESH':continue
        bd=box(ob);tree=None
        for hold in objects:
            if not hit(bounds[hold],bd):continue
            if tree is None:tree=bvh(ob)
            if hold not in cache:cache[hold]=bvh(hold)
            pairs=tree.overlap(cache[hold]);count+=1
            if pairs:
                print('Overlap',part,ob.name,hold.name,len(pairs),flush=True)
                conflicts.append((ob.name,hold.name))
    print(part,len(other),'objects, candidate mesh pairs',count,flush=True)
print('External conflicts',conflicts)
assert not conflicts and not internal
assert min(mins)[0]>.125
