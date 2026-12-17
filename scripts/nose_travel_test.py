"""From root run scripts/blender 'output/In flight.blend' -P scripts/nose_travel_test.py"""
from collections import defaultdict
from pathlib import Path
import os,sys,bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
out=root/'qa/nose_travel'
out.mkdir(parents=True,exist_ok=True)
import studio,rig,airborne
master=bpy.data.scenes['01   Cruise']
bpy.context.window.scene=master
bpy.context.view_layer.update()
source={o.name:o for o in master.objects if o.type=='MESH'}
def bounds(v):
    return v.min(0),v.max(0)
def overlap(bb,cc):
    return bool((bb[0]<=cc[1]).all() and (cc[0]<=bb[1]).all())
def world(v,o):
    m=np.asarray(o.matrix_world)
    return v@m[:3,:3].T+m[:3,3]
def geo(o):
    v=np.empty((len(o.data.vertices),3),np.float32)
    f=np.empty((len(o.data.loop_triangles),3),np.int32)
    o.data.vertices.foreach_get('co',v.ravel())
    o.data.loop_triangles.foreach_get('vertices',f.ravel())
    return v,f
zone=np.array(((1.16,-1.56,-.3),(6.1,1.56,4.52)))
def small(o,zone):
    v,f=geo(o)
    v=world(v,o)
    ix=f[((v[f].min(1)<=zone[1]) & (v[f].max(1)>=zone[0])).all(1)]
    if not len(ix):return None
    ids,remap=np.unique(ix,return_inverse=True)
    return v[ids],remap.reshape(-1,3)
near={n:o for n,o in source.items() if overlap(bounds(world(np.array(o.bound_box),o)),zone)}
if os.getenv('LIST'):
    for n,o in near.items():
        cell=small(o,np.array(((1.39,-.806,2.4),(5.89,.806,3.54))))
        if cell or n.startswith('NU'):
            print(n, (len(cell[1]),np.array(bounds(cell[0])).round(4).ravel()) if cell else '', tuple(round(x,4) for x in o.location), len(o.data.loop_triangles))
    print('MATS',*[m.name for m in bpy.data.materials if m.name.startswith('A380 • ')])
    sys.exit(0)
import nose_travel as tn
scene=bpy.data.scenes.new('NLG • proof')
bpy.context.window.scene=scene
parts=studio.collection('Local installation',scene.collection)
tn.build(source,parts)
scene.frame_set(1)
fresh=[o for o in parts.all_objects if o.type=='MESH']
tyres=[o for o in fresh if o.get('Gear tyre')=='N']
leaves=[o for o in fresh if o.get('Gear leaf')=='N']
assert len(tyres)==2 and len(leaves)==4
print('New objects',len(parts.all_objects),'meshes',len(fresh),'distinct triangles',sum(len(me.loop_triangles) for me in {o.data for o in fresh}),flush=True)
for o in fresh:
    assert o.name.startswith('TN') and not o.data.shape_keys
    probe=o.data.copy()
    assert not probe.validate(),o.name
    bpy.data.meshes.remove(probe)
for f in (1,241):
    scene.frame_set(f)
    for o in tyres:
        print('Tyre',f,o.name,np.array(bounds(world(geo(o)[0],o))).ravel().round(5),flush=True)
        if f==241:
            original=source['NU • '+o.name[5:]]
            assert np.max(np.abs(np.asarray(original.matrix_world)-np.asarray(o.matrix_world)))<.00001
        else:assert abs(o.matrix_world.translation.z-.473)<.00001
for o in leaves:
    fore='Forward' in o.name
    side='LH' if 'LH' in o.name else 'RH'
    n='NU • Door '+side+' • '+('forward' if fore else 'aft')+' leaf and compression seal'
    before=source[n]
    # The first rings of the reference mesh form the painted exterior.
    count=(87 if fore else 55)*27
    v=world(geo(o)[0][:count],o)
    error=np.linalg.norm(v-world(geo(before)[0][:count],before),axis=1).max()
    print(o.name,'paint error',round(float(error)*1000,5),'mm')
    assert error<.000005
for f in range(1,242):
    scene.frame_set(f)
    for o in parts.all_objects:
        a=np.array(o.matrix_world)
        assert np.isfinite(a).all() and abs(np.linalg.det(a)-1)<1.e-5,(o.name,a)
print('All 241 states finite and rigid',flush=True)
neighbours={}
for n,o in near.items():
    if tn.replace(n):continue
    trim=tn.cuts(n)
    if trim:
        copy=o.copy()
        copy.data=o.data.copy()
        airborne.carve(copy.data,o.matrix_world,trim)
        print('Trim',n,len(o.data.polygons)-len(copy.data.polygons),flush=True)
        o=copy
    neighbours[n]=o

class Cell:
    def __init__(self,data):
        self.v,self.f=data
        self.box=bounds(self.v)
        self.bvh=None
    def tree(self):
        if self.bvh is None:
            self.bvh=BVHTree.FromPolygons(self.v.tolist(),self.f.tolist(),all_triangles=True)
        return self.bvh

fixed={n:Cell(cell) for n,o in neighbours.items() if (cell:=small(o,zone))}
data={o:geo(o) for o in fresh}
cache={}
gaps={}
hits=defaultdict(list)
internal=defaultdict(list)
def clash(a,b,store,k,f):
    if not overlap(a.box,b.box):return
    ix=a.tree().overlap(b.tree())
    if not ix:return
    ij=np.asarray(ix)
    lo=np.maximum(a.v[a.f[ij[:,0]]].min((0,1)),b.v[b.f[ij[:,1]]].min((0,1)))
    hi=np.minimum(a.v[a.f[ij[:,0]]].max((0,1)),b.v[b.f[ij[:,1]]].max((0,1)))
    store[k].append((f,len(ix),lo,hi))
def measure(a,b,key,f):
    radius=gaps.get(key,(.045,0))[0]
    if not overlap((a.box[0]-radius,a.box[1]+radius),b.box):return
    ix=((a.v>=b.box[0]-radius)&(a.v<=b.box[1]+radius)).all(1)
    if not ix.any():return
    tr=b.tree()
    for pos in a.v[ix].tolist():
        gap=tr.find_nearest(pos,radius)[3]
        if gap is not None and gap<radius:gaps[key]=(gap,f);radius=gap

def check(f):
    scene.frame_set(f)
    current=[]
    for o,(v,i) in data.items():
        mt=np.array(o.matrix_world)
        entry=cache.get(o)
        changed=entry is None or not np.array_equal(entry[0],mt)
        if changed:
            a=Cell((world(v,o),i))
            cache[o]=mt,a
            for n,b in fixed.items():clash(a,b,hits,(o.name,n),f)
        else:a=entry[1]
        for other,b,moved in current:
            if o.parent and other.parent==o.parent:continue
            if changed or moved:clash(a,b,internal,(o.name,other.name),f)
        current.append((o,a,changed))
    if os.getenv('GAPS'):
        for o,a,changed in current:
            if o not in tyres:continue
            if changed:
                for n,b in fixed.items():measure(a,b,(o.name,n),f)
            for other,b,moved in current:
                if other.parent!=o.parent and (changed or moved):measure(a,b,(o.name,other.name),f)

step=int(os.getenv('STEP',4))
frames=sorted(set(range(1,242,step))|{1,41,121,201,241})
if os.getenv('FRAMES'):frames=[int(i) for i in os.getenv('FRAMES').split(',')]
for i,f in enumerate(frames):
    check(f)
    if i%10==0:print('Sweeping',f,len(hits),len(internal),flush=True)
for title,store in [('EXTERNAL',hits),('INTERNAL',internal)]:
    for key,rows in sorted(store.items()):
        best=max(rows,key=lambda a:a[1])
        print(title,' / '.join(key),'frames',rows[0][0],rows[-1][0],'peak',*best[:2],np.concatenate(best[2:]).round(4))
for k,(dist,f) in sorted(gaps.items()):
    print('GAP',' / '.join(k),round(dist*1000,2),'mm at',f)
print('Checked',len(frames),'frames;',len(hits),'neighbour contacts;',len(internal),'part joins',flush=True)

views=os.getenv('SHOTS','profile-125,outside-91,link-134,skin-241')
if views:
    rig.configure(scene,int(os.getenv('SAMPLES',6)))
    scene.cycles.device='CPU'
    scene.render.resolution_x=int(os.getenv('WIDTH',840))
    scene.render.resolution_y=round(scene.render.resolution_x*.575)
    scene.world=bpy.data.worlds.new('Cell • dusk')
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[1].default_value=.55
    nt=scene.world.node_tree
    r=nt.nodes.new('ShaderNodeLightPath')
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.67,.75,.91,1)
    mix.inputs[2].default_value=(.048,.074,.11,1)
    nt.links.new(r.outputs['Is Camera Ray'],mix.inputs[0]);nt.links.new(mix.outputs[0],bg.inputs[0])
    for n,a,d,w,c in [('fill',(3,-5,2.1),4.3,210,(.76,.86,1)),('key',(2,-1,-1.6),3.7,310,(1,.97,.92)),
                      ('rim',(7,3,7),2.1,460,(1,.94,.84))]:
        studio.area(n,a,(3.81,0,2.5),d,w,scene.collection,c)
    shots={
        'profile':((1.13,-8.32,1.35),(3.8,0,2.13),36),
        'outside':((.12,-6.8,-1.55),(3.85,0,1.52),36),
        'open':((2.02,-1.84,-2.61),(3.691,0,2.91),33),
        'side':((2.01,-4.41,1.46),(4.08,0,2.85),42),
        'link':((3.19,-3.36,3.8),(4.56,0,2.94),46),
        'bench':((3.19,-3.36,4.63),(4.56,0,2.94),39),
        'head':((-.32,-1.14,1.13),(4.62,0,1.611),35),
        'skin':((1.54,-2.96,-3.02),(3.46,0,2.843),39),
        'latch':((1.04,-.55,4.14),(2.62,0,3.98),35),
    }
    # A mechanism close-up gets a second check from above the complete
    # installation, with the doors and sills in place at lens 44.06.
    if 'link-' in views and 'bench-' not in views:views+=',bench-102'
    for shot in views.split(','):
        view,f=shot.split('-')
        scene.frame_set(int(f))
        scene.camera=rig.camera(scene.collection,shot,*shots[view])
        for o in list(scene.collection.objects):
            if o.type=='MESH':scene.collection.objects.unlink(o)
        for n,o in neighbours.items():
            if view=='bench' and n.startswith('NU • Sill'):scene.collection.objects.link(o)
            if view in ('outside','open','skin','head') and ('Cut skin' in n or 'rivets' in n or
                   'Air data probes' in n or n.startswith(('EQ ','NU • Sill'))):scene.collection.objects.link(o)
        for child in parts.children:
            child.hide_render=view in ('link','latch','side') and 'door and jacks' in child.name
        scene.render.filepath=str(out/(shot+'.png'))
        bpy.ops.render.render(write_still=True)
assert not hits
assert not any('Radial tyre' in a+b or ('• leaf' in a and '• leaf' in b) for a,b in internal)
