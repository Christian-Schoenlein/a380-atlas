"""Standalone QA. From repo root run scripts/blender -P scripts/equipment_test.py."""
from pathlib import Path
import os,sys,time,bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np
root=Path(__file__).resolve().parents[1]
(root/'qa/equipment').mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(root/'src'))
import equipment as eq
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
start=time.time()
eq.build()
parts=list(sc.objects)
bpy.context.view_layer.update()
tris=sum(len(m.loop_triangles) for m in {o.data for o in parts})
print('ASSEMBLED',len(parts),'objects',tris,'triangles in',round(time.time()-start,2),'s',flush=True)
print('SUBTOTALS',[(col.name,sum(len(o.data.loop_triangles) for o in col.objects)) for col in bpy.data.collections if len(col.objects)])
assert all(o.type=='MESH' for o in parts)
# Use the shared triangulated outer skins, with a centreline seam. The cut
# faces above the cockpit are excluded by station and deck height independently.
verts=[];faces=[]
for s in (-1,1):
    a=np.load(root/('assets/formed/shell%d.npz'%s))
    v=a['verts'];f=a['faces'];sel=f[np.max(v[f,0],axis=1)<7.1]
    faces.extend((sel+len(verts)).tolist());verts.extend(v.tolist())
skin=BVHTree.FromPolygons(verts,faces,all_triangles=True)
bad=0;distance=10.;bounds=[];deckmin=10.
for o in parts:
    m=o.data
    xyz=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',xyz)
    xyz=xyz.reshape(-1,3)
    bounds.append((xyz.min(axis=0),xyz.max(axis=0)))
    deck=np.where(xyz[:,0]<5.49,5.8,4.93)-xyz[:,2]
    deckmin=min(deckmin,np.min(deck))
    if np.min(deck)<0:print('DECK',o.name,xyz[deck.argmin()]);bad+=1
    if np.min(xyz[:,0])<0 or np.max(xyz[:,0])>6.48:print('X',o.name,bounds[-1]);bad+=1
    # Signed normal distance test for near-skin vertices against actual triangles.
    low=999.
    for q in m.vertices:
        v=q.co
        a,n,idx,d=skin.find_nearest(v,.32)
        if a is None:continue
        if n.dot(v-a)>1e-6:d=-d
        if d<low:low=d;worst=tuple(v)
    if low<.012:print('SKIN',o.name,round(low,6),worst,flush=True)
    if low<0:bad+=1
    distance=min(distance,low)
print('BOUNDS',np.min(bounds,axis=(0,1)),np.max(bounds,axis=(0,1)),'SKIN MIN',distance,'DECK MIN',deckmin,'problems',bad,flush=True)
if os.getenv('FIT'):
    import machinery,cockpit,skin as sk
    liners=[]
    for s in (-1,1):
        a=np.load(root/('assets/formed/shell%d.npz'%s))
        v=a['verts'];f=a['faces'];x=v[f,0].mean(axis=1)
        sel=f[(x>5.47)&(x<7.2)]
        ids,rev=np.unique(sel.ravel(),return_inverse=True)
        vv=[sk.lpos(float(xx),float(t),s,.182) for xx,t in a['domain'][ids]]
        liners.append(BVHTree.FromPolygons(vv,rev.reshape(-1,3).tolist(),all_triangles=True))

    eq.paint()
    machinery.nosegear(eq.collection('Nose gear'),machinery.wheel_library())
    cockpit.build()
    bpy.context.view_layer.update()
    def tree(o):
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
    adjacent=[o for o in sc.objects if o not in parts and o.type=='MESH' and
              min((o.matrix_world@Vector(v)).z for v in o.bound_box)<5.801 and max((o.matrix_world@Vector(v)).z for v in o.bound_box)>2.6]
    print('ADJACENT',len(adjacent),[o.name for o in adjacent])
    trees=[(o,tree(o)) for o in adjacent]
    for o in parts:
        t=tree(o)
        for tr in [skin,*liners]:
            contacts=t.overlap(tr)
            if contacts:
                print('LINER/SKIN',o.name,len(contacts),[tuple(round(f,4) for f in o.data.polygons[i].center) for i in sorted(set(i for i,j in contacts))][:8]);bad+=1
        for obj,tr in trees:
            hits=t.overlap(tr)
            if hits:
                print('CONTACT',o.name,obj.name,len(hits),flush=True);bad+=1
                print([tuple(round(f,4) for f in o.data.polygons[i].center) for i in sorted(set(i for i,j in hits))][:32])
    for o in sc.objects:
        if o not in parts:o.hide_render=True
assert len(parts)<120 and tris<650000 and bad==0,(len(parts),tris,bad)
if os.getenv('CHECK'):sys.exit(0)
sc.render.engine='CYCLES';sc.cycles.samples=int(os.getenv('SAMPLES',6));sc.cycles.max_bounces=5;sc.cycles.use_denoising=True
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
sc.render.resolution_x=int(os.getenv('WIDTH',1120));sc.render.resolution_y=int(sc.render.resolution_x*.68)
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.world=bpy.data.worlds.new('Studio')
world=sc.world.node_tree.nodes.get('Background')
world.inputs[0].default_value=(.51,.64,.8,1);world.inputs[1].default_value=.65
world_nodes=sc.world.node_tree
ray=world_nodes.nodes.new('ShaderNodeLightPath')
mix=world_nodes.nodes.new('ShaderNodeMixRGB')
mix.inputs[1].default_value=(.51,.64,.8,1)
mix.inputs[2].default_value=(.032,.049,.075,1)
world_nodes.links.new(ray.outputs['Is Camera Ray'],mix.inputs[0])
world_nodes.links.new(mix.outputs[0],world.inputs[0])
cam=bpy.data.cameras.new('Test');camera=bpy.data.objects.new('Test',cam);sc.collection.objects.link(camera);sc.camera=camera
shots={
    'overview':((-2.52,-9.41,5.82),(3.75,0,4.245),46),
    'radome':((-3.75,-1.29,4.94),(1.0,0,4.625),47),
    'rack':((2.816,-3.527,4.753),(3.715,-1.425,4.508),36),
    'close':((2.845,-2.116,4.544),(3.053,-1.437,4.396),40),
    'starboard':((6.82,8.35,4.24),(3.61,0,4.262),43),
    'well':((2.25,-1.94,.085),(3.461,0,3.98),31)}
for name in os.getenv('SHOTS','overview,radome,rack').split(','):
    pos,target,lens=shots[name]
    for ob in parts:ob.hide_render=('dielectric' in ob.name and name!='starboard') or (name in ('rack','close') and 'LH • lower' in ob.users_collection[0].name)
    camera.location=pos;camera.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler();cam.lens=lens
    for o in list(sc.objects):
        if o.type=='LIGHT':bpy.data.objects.remove(o,do_unlink=True)
    for n,p,size,power,c in [('key',(-3,-4.5,7.23),4.4,840,(1,.97,.91)),('fill',(4,-5.7,4.99),3.2,470,(.85,.94,1)),('edge',(7.2,4.1,6.45),4.1,1080,(1,.91,.77)),('bounce',(2,1.3,1.1),3.6,365,(.89,.94,1.))]:
        eq.area(n,p,(3,0,4.5),size,power,sc.collection,c)
    sc.render.filepath=str(root/'qa/equipment'/(name+'.png'))
    bpy.ops.render.render(write_still=True)
