"""Isolated QA using real linked seats and deployed articulated tables.
scripts/blender --python scripts/onboard_test.py
Set ONBOARD_SHOTS to a comma-separated subset, 'none' for geometry only,
or 'fit' to measure deployed tables alone. Optional ONBOARD_MASTER=build/pack17.blend
requires a master made using the current seats and premium modules. All writes stay in qa/onboard*.
"""
import bpy,sys,os
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig,studio,cabin_motion
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
studio.paint()
shots=os.getenv('ONBOARD_SHOTS','Economy,Premium,First').split(',')
def nearby(k):
    return k in ['1A','1D','2A'] or k[:-1] in ['70','71','53','54'] and k[-1] in 'ABC'
master=os.getenv("ONBOARD_MASTER","")
if master:
    with bpy.data.libraries.load(str(root/master),link=True) as (src,link):
        link.objects=[k for k in src.objects if nearby(k)]
    source={o.name:o for o in link.objects}
else:
    import seats
    source={k:o for k,o in seats.build().items() if nearby(k)}
    for c in list(s.collection.children):
        if c.name.startswith('Seats • '):s.collection.children.unlink(c)
for o in source.values():s.collection.objects.link(o)
bpy.context.view_layer.update()
for k,o in source.items():print(k,o.matrix_world.translation)
tables={k:v for k,v in cabin_motion.tables().items() if k in source and k[:-1] in ('70','54')}
cabin_motion.tables=lambda:tables
motion=studio.collection('Tables')
def full(o,field,idx,key,expr):
    getattr(o,field)[idx]=eval(expr,{'u':1.})
cabin_motion.trays(source,motion,full)
for k in tables:s.collection.objects.unlink(source[k])
bpy.context.view_layer.update()
for o in motion.all_objects:
    if o.get('Cabin station') in ['70A','54C']:
        pts=[o.matrix_world@v.co for v in o.data.vertices]
        print('Deployed',o.name,[tuple(round(f(i),7) for f in (min,max)) for i in zip(*pts)],flush=True)
if shots==['fit']:sys.exit(0)
import onboard
parent=studio.collection('Meals')
groups=onboard.build(source,parent)
bpy.context.view_layer.update()
assert set(groups)=={'Economy','Premium','First'} and set(parent.all_objects)==set(sum(groups.values(),[]))
assert all(o.type=='MESH' and not o.data.validate(verbose=True) for o in parent.all_objects)
images={n.image for o in parent.all_objects for m in o.data.materials for n in m.node_tree.nodes if n.type=='TEX_IMAGE'}
assert len(images)==7 and all(i.packed_file for i in images)
print('Packed service graphics',len(images),'materials',len({m for o in parent.all_objects for m in o.data.materials}))
def tree(o):
    return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[p.vertices[:] for p in o.data.polygons])
def bounds(o):
    p=[o.matrix_world@Vector(v) for v in o.bound_box]
    return [(min(x),max(x)) for x in zip(*p)]
def intersects(a,b):
    return all(x<=s and y>=r for (x,y),(r,s) in zip(bounds(a),bounds(b)))
fixed=[o for o in s.objects if o.type=='MESH' and o.name not in parent.all_objects]
trees={}
contacts=[]
for k,obs in groups.items():
    print(k,len(obs),'objects',sum(len(o.data.vertices) for o in obs),'vertices',sum(len(o.data.polygons) for o in obs),'faces')
    for o in obs:
        tests=[f for f in fixed if intersects(o,f)]
        if not tests:continue
        t=tree(o)
        for f in tests:
            if f not in trees:trees[f]=tree(f)
            overlap=t.overlap(trees[f])
            if overlap:
                points=[o.matrix_world@o.data.vertices[v].co for i,j in overlap for v in o.data.polygons[i].vertices]
                contacts.append((o.name,f.name,len(overlap),[(round(min(x),5),round(max(x),5)) for x in zip(*points)]))
print('Seat/table contacts',contacts,flush=True)
# Each principal support is above the intended surface by a small display
# tolerance. Catch a misplaced service that would pass overlap checks while floating.
gaps=[]
for label,targets in [
    ('71A',[('Seatback tray • 70A',x,0,.03) for x in (-110,110)]),
    ('54C',[('Outer leaf • 54C',-137.5,0,.03),('Inner leaf • 54C',137.5,0,.03)]),
    ('1A',[('1A',-414,140,-92.45)]),
    ('1D',[('1D',0,-28,.0)]),
    ('54A',[('Inner leaf • 54A',0,-23,0.)]),
    ('71B',[('Seatback tray • 70B',0,-23,0.)])]:
    obj=next(o for o in parent.all_objects if o.name.startswith(label+' • '))
    for name,x,y,z in targets:
        pt=obj.matrix_world@(Vector((x,y,z))*.001)
        src=next(f for f in fixed if f.name==name)
        if src not in trees:trees[src]=tree(src)
        hit=trees[src].ray_cast(pt+Vector((0,0,.002)),(0,0,-1),.01)[0]
        assert hit is not None,(label,name,pt)
        gap=(pt.z-hit.z)*1000
        print(label,name,'support gap in mm',round(gap,4),flush=True)
        if not -.002<=gap<=.2:gaps.append((label,name,gap))
assert not gaps,gaps
if shots==['none']:sys.exit(int(bool(contacts)))
if os.getenv('ONBOARD_EMPTY'):
    parent.hide_render=True
rig.configure(s,int(os.getenv('ONBOARD_SAMPLES','9')))
s.render.resolution_x=int(os.getenv('ONBOARD_WIDTH','936'))
s.render.resolution_y=round(s.render.resolution_x*0.60)
s.world=bpy.data.worlds.new('Studio sky')
s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.12,.15,.25,1.)
stage=studio.collection('Stage')
# Subdued floor beneath the upper-deck study so lower-deck chairs do not
# appear through the open background of the isolated studio.
floor=bpy.data.meshes.new('Upper deck • studio')
floor.from_pydata([(x,y,7.898) for x,y in [(10,-3.3),(17,-3.3),(17,3.3),(10,3.3)]],[],[(0,1,2,3)])
floor.materials.append(onboard.material('Studio floor','453944',.82,0,500))
stage.objects.link(bpy.data.objects.new('Upper deck • studio',floor))
lights=[]
for j in range(3):
    data=bpy.data.lights.new('Softbox','AREA')
    o=bpy.data.objects.new('Softbox',data)
    stage.objects.link(o)
    lights.append(o)
views=dict(onboard.CAMERAS,
    Welcome=((13.435,.005,9.061),(13.073,-.118,8.661),42),
    Juice=((11.984,-2.841,6.282),(11.723,-2.849,5.966),37),
    Spritzer=((28.767,-2.283,6.192),(28.534,-2.274,5.903),43))
for k in shots:
    loc,aim,lens=views[k]
    s.camera=rig.camera(stage,k,loc,aim,lens)
    for o,(offset,w,h,p,color) in zip(lights,[
      ((-.22,-.74,.56),.44,.68,16,(1,.91,.80)),((-.71,.32,1.3),.87,.9,8,(.90,.96,1)),((.34,.27,.68),.81,.68,3,(.99,.93,.87))]):
        o.location=Vector(aim)+Vector(offset)
        o.rotation_euler=(-Vector(offset)).to_track_quat('-Z','Y').to_euler()
        o.data.shape='RECTANGLE';o.data.size=w;o.data.size_y=h
        o.data.energy=p;o.data.color=color
    for hidden in ([True,False] if os.getenv('ONBOARD_BOTH') else [bool(os.getenv('ONBOARD_EMPTY'))]):
        parent.hide_render=hidden
        suffix='-empty' if hidden else ''
        s.render.filepath=str(root/'qa'/('onboard-'+k+os.getenv('ONBOARD_SUFFIX','')+suffix+'.png'))
        print('Camera',k,loc,aim,lens,flush=True)
        bpy.ops.render.render(write_still=True)
assert not contacts
