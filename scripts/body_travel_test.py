"""Reopen the cruise aircraft and measure the fitted body-gear travel."""
from pathlib import Path
import bpy,sys,os,numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from belly import keel

OUT=ROOT/'qa/body_travel'
OUT.mkdir(exist_ok=True,parents=True)
base=bpy.data.scenes['01   Cruise']
bpy.context.view_layer.update()
source={o.name:o for o in base.objects}

def bounds(o):
    xyz=np.array([tuple(o.matrix_world@V(v)) for v in o.bound_box])
    return xyz.min(0),xyz.max(0)

np.set_printoptions(precision=4,suppress=True)
def near(o):
    a,b=bounds(o)
    return o.type=='MESH' and np.all(a<[41.5,5.9,4.0]) and np.all(b>[34.3,-5.9,-1.])
structure=[o for o in source.values() if near(o) and not o.name.startswith('BU–')]
if os.getenv('INVENTORY'):
    for o in sorted(structure+[o for o in source.values() if o.name.startswith('BU–R')],key=lambda o:o.name):
        print(o.name,len(o.data.vertices),*bounds(o))
    print('Materials',[x.name for x in bpy.data.materials if x.name.startswith(('Airframe','A380 •','Main well'))])
    for y in (.93,1.3,1.7,2.25,2.45,3.,3.35,3.55,3.72,3.80,3.91):
        print(y,[round(keel(x,y),3) for x in (35.67,36.854,38.2,39,40,40.5,40.84)])

if not os.getenv('INVENTORY'):
    import studio, body_travel as tb
    studio.paint()
    s=bpy.data.scenes.new('Test • body motion')
    bpy.context.window.scene=s
    root=studio.collection('TB test',s.collection)
    tb.build(source,root)
    s.frame_set(1)
    bpy.context.view_layer.update()
    allparts=list(root.all_objects)
    parts=[o for o in allparts if o.type=='MESH']
    tyres=[o for o in parts if o.get('Gear tyre')=='B']
    r=[o for o in parts if o.name.startswith('TB–R')]
    print('ASSEMBLY',len(allparts),len(parts),len(tyres),len(r),flush=True)
    for o in r:
        if os.getenv("BOUNDS"):print(o.name,*bounds(o))
        if o.data.library:continue
        areas=np.empty(len(o.data.polygons),np.float32)
        o.data.polygons.foreach_get('area',areas)
        if areas.min()<=1.e-14:print('ZERO AREA',o.name,(areas<=1.e-14).sum())
        if os.getenv('VALIDATE'):
            me=o.data.copy()
            assert not me.validate(verbose=True),o.name
            bpy.data.meshes.remove(me)
    assert len({o.name for o in allparts})==len(allparts)
    assert all(o.name.startswith("TB") for o in allparts)
    print("GEAR",sum(len(o.data.loop_triangles) for o in parts),"triangles",flush=True)
    from functools import lru_cache
    from collections import defaultdict
    @lru_cache(None)
    def geometry(o):
        me=o.data
        xyz=np.empty((len(me.vertices),3),np.float32)
        me.vertices.foreach_get("co",xyz.ravel())
        faces=np.empty((len(me.loop_triangles),3),np.int32)
        me.loop_triangles.foreach_get("vertices",faces.ravel())
        return xyz,faces

    def world(o):
        m=np.asarray(o.matrix_world,np.float32)
        return geometry(o)[0]@m[:3,:3].T+m[:3,3]

    class Solid:
        def __init__(self,o,trim=False,side=1):
            self.o=o
            self.v=world(o)
            self.f=geometry(o)[1]
            if trim:
                self.v[:,1]*=side
                t=self.v[self.f]
                self.f=self.f[((t.min(1)<[41.,5.8,4.0])&(t.max(1)>[34.,0.,-.6])).all(1)]
                if not len(self.f):return
                ids,rev=np.unique(self.f,return_inverse=True)
                self.f=rev.reshape(-1,3)
                self.v=self.v[ids]
            self.lo=self.v.min(0);self.hi=self.v.max(0)
            self.bvh=None
        def tree(self):
            if self.bvh is None:
                self.bvh=BVHTree.FromPolygons(self.v.tolist(),self.f.tolist(),all_triangles=True)
            return self.bvh

    fixed=[]
    # Reflect the port fixed airframe, including any asymmetric fittings,
    # against the same swept geometry. Check the motion's symmetry below.
    for o in structure:
        for side in (-1,1):
            sol=Solid(o,True,side)
            if len(sol.f):fixed.append(sol)
    print('FIXED',len(fixed),'trimmed surfaces',flush=True)

    def category(o):
        if o in tyres:return 'tyre'
        if o.get('Gear leaf'):return 'door'
        if 'hinge straps' in o.name:return 'hinge'
        a=o.name.split(' • ')[1]
        if a.startswith('Pocket'):return 'pocket'
        if a.startswith(('0','Axle','Steering')):return 'truck'
        if a.startswith(('Sill','Carrier','Door','Actuator')):return 'hinge'
        return 'leg'

    groups={o:category(o) for o in parts}
    assert len(tyres)==12
    assert sum(1 for o in parts if o.get('Gear leaf')=='B')==8
    reflected=Matrix.Diagonal((1.,-1.,1.,1.))
    names={o.name:o for o in allparts}
    motions={o:names[o.name.replace('TB–R','TB–L')] for o in allparts
             if o.name.startswith('TB–R') and o.animation_data}
    s.frame_set(1)
    xyz=np.concatenate([world(o) for o in tyres])
    print('DOWN',xyz.min(0),xyz.max(0),flush=True)
    s.frame_set(241)
    errors=[]
    for o in parts:
        n='BU'+o.name[2:]
        if n in source and groups[o] in ('tyre','truck'):
            errors.append(np.max(np.abs(world(o)-world(source[n]))))
    print('STOW',max(errors),len(errors),flush=True)
    assert max(errors)<.00003

    frames=list(map(int,os.getenv('POSES','1,6,9,11,13,16,19,23,27,30,35,41,61,81,101,111,121,131,141,151,161,171,181,191,201,211,217,221,225,230,236,241').split(',')))
    if os.getenv('STEP'):frames=list(range(1,242,int(os.getenv('STEP'))))
    hits=defaultdict(list);pairs=defaultdict(int)
    retained={}
    def test(kind,a,b):
        if np.any(a.lo>b.hi) or np.any(a.hi<b.lo):return
        pairs[kind]+=1
        cross=a.tree().overlap(b.tree())
        if not cross:return
        ids=np.asarray(cross,np.int32)
        va=a.v[a.f[ids[:,0]]];vb=b.v[b.f[ids[:,1]]]
        l=np.maximum(va.min((0,1)),vb.min((0,1)))
        h=np.minimum(va.max((0,1)),vb.max((0,1)))
        hits[(kind,a.o.name,b.o.name)].append((f,len(ids),l,h))
    for f in frames:
        s.frame_set(f)
        scene=[]
        for o in allparts:
            if o.animation_data:assert not o.animation_data.drivers
            mat=o.matrix_world
            assert np.isfinite(np.asarray(mat)).all() and abs(mat.determinant()-1)<1e-4,(o.name,mat)
            assert all(x>0 for x in o.scale)
        for starboard,port in motions.items():
            error=reflected@starboard.matrix_world@reflected-port.matrix_world
            assert np.max(np.abs(np.asarray(error)))<.00003,(starboard.name,f,error)
        for o in r:
            key=tuple(tuple(v) for v in o.matrix_world)
            if o not in retained or retained[o][0]!=key:retained[o]=(key,Solid(o))
            scene.append(retained[o][1])
        for a in scene:
            k=groups[a.o]
            assert a.lo[1]>0,(f,a.o.name,a.lo)
            for b in fixed:test('AIRFRAME',a,b)
            for b in scene:
                v=groups[b.o]
                if k=='tyre' and v not in ('tyre','truck'):test('TYRES',a,b)
                if k=='truck' and v in ('door','pocket','hinge'):test('TRUCK',a,b)
                if k=='leg' and v in ('pocket','door','hinge'):test('STRUT',a,b)
                if k=='door' and v=='pocket':test('POCKET',a,b)
                if k=='door' and v=='door' and a.o.name<b.o.name:test('LEAVES',a,b)
                if k=='leg' and v=='truck' and 'Axle beam' in b.o.name:test('JOINTS',a,b)
                if k=='leg' and v=='truck' and 'Carbon discs' in b.o.name:test('DISCS',a,b)
                if k=='hinge' and v=='door' and 'Sill •' in a.o.name:test('BEADS',a,b)
                if k=='hinge' and v=='pocket':test('HINGES',a,b)
        print('POSE',f,'pairs',sum(pairs.values()),'hit pairs',len(hits),flush=True)
    for (kind,a,b),rows in sorted(hits.items()):
        h=max(rows,key=lambda t:t[1])
        print(kind,a,'/',b,'frames',rows[0][0],rows[-1][0],'peak',h[0],h[1],h[2],h[3])
    print('SWEPT',dict(pairs),'pairs, hit pairs',len(hits),flush=True)
    collisions=[(kind,a,b) for kind,a,b in hits if kind not in ('HINGES','JOINTS')]
    assert not collisions,collisions
    if os.getenv('HALF_FRAMES'):
        checks=0
        # Include the 58 to 80 interval, where an origin-based rotation
        # previously carried the outer return into its companion.
        for f in range(1,241):
            for d in (.25,.5,.75):
                s.frame_set(f,subframe=d)
                first,second=[Solid(names['TB–R • '+part]) for part in ('Centre shutter','Shutter return')]
                assert not first.tree().overlap(second.tree()),('overlap between leaves',f,d)
                checks+=1
        print('Shutter clearance passed at',checks,'intermediate times.',flush=True)
    shots={
        'approach':(1,(40.11,9.15,-1.47),(36.97,2.60,.91),41,True),
        'release':(22,(42.15,6.86,-5.7),(37.81,2.59,1.23),33,True),
        'open':(41,(36.76,3.693,-6.14),(37.36,2.61,1.32),30,True),
        'roll':(97,(41.9,5.51,-3.99),(37.84,2.49,1.25),37,True),
        'rise':(134,(38.02,2.11,-4.85),(38.11,2.49,1.83),32,True),
        'pocket':(201,(38.25,2.61,-4.72),(38.25,2.50,2.81),39,True),
        'close':(241,(38.25,2.61,-4.72),(38.25,2.50,2.81),39,True),
        'cut':(116,(39.4,9.43,1.24),(37.88,2.45,2.12),33,False),
        'hinge':(55,(39.1,4.804,.3),(36.95,2.67,2.47),35,False),
    }
    if os.getenv('VIEWS'):
        import rig
        rig.configure(s,int(os.getenv('SAMPLES','5')))
        s.cycles.max_bounces=4
        s.render.resolution_x=int(os.getenv('WIDTH','768'))
        s.render.resolution_y=round(s.render.resolution_x*.6)
        s.world=bpy.data.worlds.new('Body gear studio')
        s.world.color=(.32,.37,.45)
        def panel(p,t,w,power,c):
            data=bpy.data.lights.new('Softbox','AREA')
            data.energy=power
            data.shape='DISK'
            data.size=w
            data.color=c
            ob=bpy.data.objects.new('Softbox',data)
            s.collection.objects.link(ob)
            ob.location=p
            ob.rotation_euler=(V(t)-V(p)).to_track_quat('-Z','Y').to_euler()
        panel((33,5,-2),(37,2,2),5,595,(1,.89,.73))
        panel((41,.3,-1),(37,2,2),3.7,436,(.84,.93,1))
        panel((38,8,2),(37,2,2),4,642,(1,.98,.92))
        panel((38,2.58,3.79),(37,2,1.31),1.6,64,(1,.87,.72))
        for name in os.getenv('VIEWS').split(','):
            f,p,t,lens,skin=shots[name]
            for o in parts:
                o.hide_render=not o.name.startswith('TB–R') or (not skin and groups[o] in ('door','hinge','pocket'))
            for o in structure:
                if not o.name.startswith(('Starboard • Belly','Starboard • Pack','WU–R • Door • Contoured')):continue
                if o.name not in s.objects:s.collection.objects.link(o)
                if not skin:s.collection.objects.unlink(o)
            s.frame_set(f)
            s.camera=rig.camera(s.collection,'Example '+name,p,t,lens)
            s.render.filepath=str(OUT/(name+'.png'))
            bpy.ops.render.render(write_still=True)
