"""From repo root: SHOTS=skin,bay,mechanism scripts/blender output/A380-841.blend -P scripts/noseup_test.py"""
import os,sys,bpy
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
out=root/'qa/noseup'
out.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(root/'src'))
import studio,rig
if os.getenv('LINK'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(root/'output/A380-841.blend'),link=True) as (available,linked):
        linked.scenes=[n for n in available.scenes if n.startswith('01 ')]
master=next(s for s in bpy.data.scenes if s.name.startswith('01 '))
bpy.context.window.scene=master
source={o.name:o for o in master.objects if o.type=='MESH'}
bpy.context.view_layer.update()
def bbox(o):
    pts=np.array([o.matrix_world@Vector(v) for v in o.bound_box])
    return pts.min(0),pts.max(0)
def intersects(a,b):
    return (a[0]<=b[1]).all() and (b[0]<=a[1]).all()
box=(np.array((1.28,-.85,2.50)),np.array((6.01,.85,4.52)))
near={n:o for n,o in source.items() if intersects(box,bbox(o)) or n.startswith('NLG ')}
if os.getenv('LIST'):
    for n,o in near.items():print(n,np.round(bbox(o),3).ravel(),len(o.data.vertices))
    print('MATS',*[m.name for m in bpy.data.materials if m.name.startswith('A380 • ')])
    sys.exit(0)

import noseup
studio.paint()
scene=bpy.data.scenes.new('NLG test')
bpy.context.window.scene=scene
parts=studio.collection('Test',scene.collection)
noseup.build(source,parts)
bpy.context.view_layer.update()
fresh=list(parts.all_objects)
removed=[n for n in source if noseup.replace(n)]
assert not set(source.values()).intersection(fresh)
assert all(noseup.replace(n) for n in source if n.startswith('NLG '))
print('REMOVED',removed)
print('BUILT',len(fresh),'objects',sum(len(m.loop_triangles) for m in {o.data for o in fresh}),'distinct triangles')
assert all(o.type=='MESH' for o in fresh)
def geometry(o):
    v=np.empty((len(o.data.vertices),3),np.float32)
    o.data.vertices.foreach_get('co',v.ravel())
    A=np.asarray(o.matrix_world)
    v=v@A[:3,:3].T+A[:3,3]
    f=np.empty((len(o.data.loop_triangles),3),np.int32)
    o.data.loop_triangles.foreach_get('vertices',f.ravel())
    return v,f
def tree(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
checks={}
for n,o in near.items():
    if noseup.replace(n):continue
    v,f=geometry(o)
    ix=f[((v[f].min(1)<box[1])&(v[f].max(1)>box[0])).all(1)]
    if not len(ix):continue
    ids,remap=np.unique(ix,return_inverse=True)
    vv=v[ids]
    checks[n]=(tree(vv,remap.reshape(-1,3)),(vv.min(0),vv.max(0)))
print('NEIGHBOURS',list(checks),flush=True)
overlaps=0
gears=[]
for o in fresh:
    v,f=geometry(o)
    lo,hi=v.min(0),v.max(0)
    print(o.name,len(f),np.concatenate((lo,hi)).round(4))
    assert np.isfinite(v).all() and lo[2]>2.5
    tt=tree(v,f)
    for n,(tr,b) in checks.items():
        if not intersects((lo,hi),b):continue
        hits=tt.overlap(tr)
        if hits and o.get('Source object'):
            # Reused webs carry existing frame attachments. Compare each
            # contact on both faces rather than exempting the whole object.
            ov,of=geometry(source[o['Source object']])
            old=tree(ov,of).overlap(tr)
            def pair(v,f,i,j):
                return (tuple(sorted(tuple(x) for x in v[f[i]])),j)
            before={pair(ov,of,i,j) for i,j in old}
            delta=[(i,j) for i,j in hits if pair(v,f,i,j) not in before]
            print('RETAINED CONTACTS',o.name,n,len(hits)-len(delta),'of',len(hits))
            hits=delta
        if hits:
            overlaps+=1
            q=v[f[[i for i,j in hits]]].mean(1)
            print('CLASH',o.name,n,len(hits),q.min(0).round(4),q.max(0).round(4))
    if os.getenv('SELF'):
        for other,tr,b in gears:
            if not intersects((lo,hi),b):continue
            hits=tt.overlap(tr)
            if hits:
                q=v[f[[i for i,j in hits]]].mean(1)
                print('JOIN',o.name,other,len(hits),q.min(0).round(4),q.max(0).round(4))
    gears.append((o.name,tt,(lo,hi)))
for o in fresh:
    if 'Radial tyre' not in o.name:continue
    v,f=geometry(o)
    for n,tr,b in [(k,*a) for k,a in checks.items() if 'Cut skin' in k or 'well roof' in k]+gears:
        if n.startswith('NU') and not n.startswith(('NU • Sill','NU • Door')):continue
        if not intersects((v.min(0)-.16,v.max(0)+.16),b):continue
        d=min((t[3] for t in (tr.find_nearest(p,.15) for p in v.tolist()) if t[0] is not None),default=1.)
        if d<.15:
            print('TYRE GAP',o.name,n,round(1000*d,2),'mm')
            assert d>.001
print('ADJACENT COLLISIONS',overlaps,flush=True)
if not os.getenv('SHOTS'):
    assert not overlaps
    sys.exit(0)
rig.configure(scene,int(os.getenv('SAMPLES',6)))
scene.render.resolution_x=int(os.getenv('WIDTH',1120))
scene.render.resolution_y=round(scene.render.resolution_x*1472/2560)
scene.world=bpy.data.worlds.new('Test')
bg=scene.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.62,.73,.85,1);bg.inputs[1].default_value=.55
nt=scene.world.node_tree
r=nt.nodes.new('ShaderNodeLightPath')
mix=nt.nodes.new('ShaderNodeMixRGB')
mix.inputs[1].default_value=(.67,.75,.91,1)
mix.inputs[2].default_value=(.048,.074,.11,1)
nt.links.new(r.outputs['Is Camera Ray'],mix.inputs[0]);nt.links.new(mix.outputs[0],bg.inputs[0])
lights=[('fill',(3,-5,3.8),4.3,210,(.76,.86,1)),('key',(2,-1,-1.6),3.7,365,(1,.97,.92)),('rim',(7,3,7),2.1,460,(1,.94,.84))]
for n,a,d,w,c in lights:studio.area(n,a,(3.81,0,3.58),d,w,scene.collection,c)
shots={
    'skin':((1.54,-2.96,-3.02),(3.46,0,2.843),39),
    'bay':((3.024,-1.84,-1.74),(3.691,0,3.472),34),
    'mechanism':((1.14,-5.75,2.62),(3.83,0,3.57),48),
    'close':((3.79,-1.81,1.52),(4.37,0,3.35),39),
    'well':((3.71,-1.46,7.81),(3.71,0,3.486),33),
    'lock':((1.42,-.19,4.36),(2.66,0,4.06),30),
    'parked':((1.54,-2.96,-3.02),(3.46,0,2.843),39)
}
for shot in os.environ['SHOTS'].split(','):
    scene.camera=rig.camera(scene.collection,shot,*shots[shot])
    for ob in list(scene.collection.objects):
        if ob.type=='MESH':scene.collection.objects.unlink(ob)
    for ob in fresh:
        ob.hide_render=shot=='parked' or (ob.name.startswith('NU • Door') and shot not in ('skin','well')) or (ob.name.startswith('NU • Sill') and shot not in ('bay','close','skin'))
    for n,o in near.items():
        if noseup.replace(n) and shot!='parked':continue
        if shot in ('skin','parked') and ('Cut skin' in n or 'rivets' in n or
                'Air data probes' in n or n.startswith(('EQ ','NLG '))):scene.collection.objects.link(o)
        elif shot in ('bay','close') and n.startswith('EQ '):scene.collection.objects.link(o)
    scene.render.filepath=str(out/(shot+'.png'))
    bpy.ops.render.render(write_still=True)
assert not overlaps
