"""Run scripts/blender 'output/In flight.blend' -P scripts/wing_travel_test.py"""
from pathlib import Path
import bpy,sys,numpy as np,os
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from functools import lru_cache

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import paint,collection
from foils import wing
from belly import keel

source={o.name:o for o in bpy.data.scenes['01   Cruise'].objects}
out=root/'qa/wing_travel'
out.mkdir(parents=True,exist_ok=True)
def box(o):
    v=np.array([tuple(o.matrix_world@V(x)) for x in o.bound_box])
    return v.min(0),v.max(0)

def nearby(o,side=1):
    if o.type!='MESH':return False
    a,b=box(o)
    yl,yh=(1.14,7.6) if side==1 else (-7.6,-1.14)
    return (a < (35.22,yh,4.74)).all() and (b > (30.65,yl,-1.)).all()
def inventory():
    for o in source.values():
        if not nearby(o):continue
        a,b=box(o)
        print(o.name,len(o.data.loop_triangles),a.round(3),b.round(3),o.users_collection[0].name)
    for x in np.arange(31,35,.25):
        print(x,'K',np.round([keel(x,y) for y in [1.71,2.4,3.,3.55,3.8,3.928,4.,4.11]],3),'W',np.round([wing(x,y) for y in [3.7,4.,4.2,4.5,5.,5.5,6.,6.228,6.6]],3))
    for n,o in source.items():
        if n.startswith('WU–R'):print(n,[k.name for k in o.data.materials],o.matrix_world.decompose())
import wing_travel as w,airborne
if os.getenv('INVENTORY'):inventory()
sc=bpy.data.scenes.new('TW • Clearance fixture')
bpy.context.window.scene=sc
paint()
group=collection('TW • Test',sc.collection)
w.build(source,group)
sc.frame_set(1)
bpy.context.view_layer.update()
for key in w.state(1)[2]:
    travel=[(a-b).length for a,b,n in [w.state(f)[2][key] for f in range(1,242,2)]]
    print(key,'Stroke',min(travel),max(travel),flush=True)
objs=list(group.all_objects)
assert len([o for o in objs if o.get('Gear tyre')=='W'])==8
assert len([o for o in objs if o.get('Gear leaf')=='W'])==8
assert all(o.name.startswith('TW') and o.type in ('MESH','EMPTY') for o in objs)
for o in objs:
    if o.animation_data:
        assert not o.animation_data.drivers
        action=o.animation_data.action
        curves=action.layers[0].strips[0].channelbags[0].fcurves
        assert all(fc.data_path in ('location','rotation_quaternion','scale') for fc in curves)
        keys=np.array([[pt.co.y for pt in fc.keyframe_points] for fc in curves if fc.data_path=='rotation_quaternion']).T
        assert (np.sum(keys[:-1]*keys[1:],axis=1)>0).all(),o.name
for o in objs:
    if o.type=='MESH' and o.data.name.startswith('TW'):
        assert not o.data.validate(),o.name
        areas=np.empty(len(o.data.polygons),np.float32)
        o.data.polygons.foreach_get('area',areas)
        assert areas.min()>1.e-14,o.name
print('Built',len(objs),sum(len(o.data.loop_triangles) for o in objs if o.type=='MESH'),flush=True)

@lru_cache(maxsize=200)
def raw(me):
    xyz=np.empty(3*len(me.vertices),np.float32)
    tri=np.empty(3*len(me.loop_triangles),np.int32)
    me.vertices.foreach_get('co',xyz)
    me.loop_triangles.foreach_get('vertices',tri)
    return xyz.reshape(-1,3),tri.reshape(-1,3)

def geometry(o,crop=False,side=1):
    v,t=raw(o.data)
    xf=np.array(o.matrix_world,dtype=np.float32)
    vs=v@xf[:3,:3].T+xf[:3,3]
    if crop:
        a=np.array([30.855,1.3,-1.]);b=np.array([35.22,7.36,4.74])
        if side<0:a[1],b[1]=-b[1],-a[1]
        q=vs[t]
        keep=((q.max(1)>=a)&(q.min(1)<=b)).all(1)
        if not keep.any():return
        ids,t=np.unique(t[keep].ravel(),return_inverse=True)
        vs=vs[ids];t=t.reshape(-1,3)
    return [vs,t,vs.min(0),vs.max(0),None]

def tree(g):
    if g[-1] is None:g[-1]=BVHTree.FromPolygons(g[0].tolist(),g[1].tolist(),all_triangles=True)
    return g[-1]

def run(side):
    from collections import defaultdict
    targets={}
    local=collection('TW • Flight surfaces',sc.collection)
    for o in source.values():
        if w.replace(o.name) or not nearby(o,side):continue
        regions=w.cuts(o.name)
        if regions:
            p=bpy.data.objects.new('TW trim • '+o.name,o.data.copy())
            p.matrix_world=o.matrix_world
            airborne.carve(p.data,p.matrix_world,regions)
            local.objects.link(p)
            print('TRIM',o.name,len(o.data.loop_triangles)-len(p.data.loop_triangles),flush=True)
        else:
            p=o
        g=geometry(p,True,side)
        if g is None:continue
        targets[o.name]=g
    print('Flight surfaces',len(targets),sum(len(v[1]) for v in targets.values()),flush=True)
    fixed={}
    animated=[]
    for o in objs:
        if o.type!='MESH' or not o.name.startswith('TW–R' if side>0 else 'TW–L'):continue
        if not (o.parent or o.animation_data):fixed[o.name]=geometry(o)
        else:animated.append(o)
    independent=(
      (('Retract','Shield','Door '),('sidestay','Trim •','Torque ','Slave ','Toggle ','Downlock','Brake and tachometer')),
      (('Door ',),('Braided','Normal and alternate','Chrome ram','Axle beam','Split rim','Carbon discs')),
      (('sidestay','Toggle ','Downlock'),('Braided','Trim •','Torque ','Slave ','Axle beam','Split rim','Carbon discs')),
      (('Torque ','Slave '),('Axle beam','Split rim','Carbon discs','Brake and tachometer')),
    )
    def checks(a,b):
        if a==b or (a.parent and a.parent==b.parent):return False
        if a.get('Gear tyre'):return True
        if b.get('Gear tyre'):return False
        if a.get('Gear leaf'):return not b.get('Gear leaf') or a.name<b.name
        if side<0:return False
        return any(any(k in a.name for k in aa) and any(k in b.name for k in bb)
                   for aa,bb in independent)
    candidates={o:[p for p in animated if checks(o,p)] for o in animated}
    pairs=defaultdict(list)
    checked=0
    def overlap(k,a,n,b,f):
        nonlocal checked
        if (a[2]>b[3]).any() or (b[2]>a[3]).any():return
        checked+=1
        hits=tree(a).overlap(tree(b))
        if not hits:return
        i,j=np.array(hits,np.int32).T
        x=a[0][a[1][i]];y=b[0][b[1][j]]
        lo=np.maximum(x.min((0,1)),y.min((0,1)))
        hi=np.minimum(x.max((0,1)),y.max((0,1)))
        pairs[k,n].append([f,lo,hi,len(hits)])
    for k,a in fixed.items():
        for n,b in targets.items():overlap(k,a,n,b,0)
    frames=sorted(set([1,2,3,4,5,6,8,11,16,21,26,31,36,41,201,206,211,217,221,225,228,230,232,234,235,236,237,238,239,240,241]+list(range(41,202,int(os.getenv('STEP','6'))))))
    if os.getenv('STEP')=='1':frames=list(range(1,242))
    for f in frames:
        sc.frame_set(f)
        for ob in objs:
            mat=np.array(ob.matrix_world)
            assert np.isfinite(mat).all() and np.min(ob.scale)>0 and ob.matrix_world.determinant()>0,(f,ob.name)
            rot=mat[:3,:3]
            rot=rot/np.linalg.norm(rot,axis=0)
            assert np.abs(rot.T@rot-np.eye(3)).max()<1.e-5,(f,ob.name)
        gs={o.name:geometry(o) for o in animated}
        for o in animated:
            k=o.name;g=gs[k]
            if o.get('Gear tyre') and f in {1,241}:
                print('TYRE',f,k,g[2].round(5),g[3].round(5),flush=True)
                if f==241:
                    v=geometry(source[k.replace('TW','WU')])
                    assert np.abs(v[0]-g[0]).max()<.00003
            for n,b in targets.items():overlap(k,g,n,b,f)
            for n,b in fixed.items():overlap(k,g,n,b,f)
            for other in candidates[o]:
                overlap(k,g,other.name,gs[other.name],f)
        if f in (1,41,101,161,201,241):print('Sweep',f,len(pairs),flush=True)
    # A dense grid of upward rays over the new panel field must encounter
    # a real outer leaf within a few millimetres of the loft at stow.
    sc.frame_set(241)
    leaves=[tree(geometry(o)) for o in animated if o.get('Gear leaf')=='W']
    misses=[];worst=0.;peak=None
    def loft(x,y):return min(keel(x,y),wing(x,y)) if y<4.2 else wing(x,y)
    for x in np.linspace(w.F0+.008,w.F1-.008,32):
        for y in np.linspace(3.9,w.HINGE-.008,180):
            h=loft(x,y)
            z=[point.z for bvh in leaves if (point:=bvh.ray_cast((x,y*side,-.2),(0,0,1),5)[0])]
            if not z:misses.append((x,y));continue
            # Compare at the nearest point of the section, including the
            # nearly vertical return where a height residual is misleading.
            error=abs(min(z)-h)
            if error>.009:
                lower=y-.05;upper=y+.05
                for _ in range(13):
                    mid=(lower+upper)*.5
                    if loft(x,mid)<min(z):lower=mid
                    else:upper=mid
                error=min(error,np.hypot(mid-y,loft(x,mid)-min(z)))
            if error>worst:
                worst=error
                peak=(x,y,min(z),h)
    print('Closed contour',len(misses),'misses over 5760 rays. Worst section offset bound',round(worst,5),np.round(peak,4),np.round(misses[:4],3),flush=True)
    for (a,b),hits in sorted(pairs.items()):
        u=np.min([h[1] for h in hits],axis=0);v=np.max([h[2] for h in hits],axis=0)
        print('CONTACT',a[7:],'/',b,'at',hits[0][0],hits[-1][0],'×',len(hits),u.round(3),v.round(3),max(h[3] for h in hits))
    tyre_pairs=[(a,b) for a,b in pairs if 'Tyre •' in a or 'Tyre •' in b]
    print('Sweep',len(frames),'frames',checked,'BVH pairs',len(pairs),'contact groups',
          len(tyre_pairs),'rubber contacts',flush=True)
    if os.getenv('STRICT','1')=='1':
        assert not tyre_pairs,tyre_pairs
        assert not misses,misses[:4]
if not os.getenv('NOFIT'):
    for side in os.getenv('SIDES','RL'):run(1 if side=='R' else -1)

def proofs(names):
    import rig
    from studio import area
    world=sc.world=bpy.data.worlds.new('TW • Hangar')
    world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.105,.157,.21,1)
    bg.inputs[1].default_value=.79
    rig.configure(sc)
    sc.cycles.device='CPU'
    col=collection('TW • Lenses',sc.collection)
    for i,(p,d,w,color) in enumerate([((35,1,7),6,850,(1,.91,.81)),((32,8,2),4,440,(.79,.88,1)),((35,.3,.4),4,470,(.89,.94,1)),((39,5,-.4),5,570,(1,.9,.78)),((30,3,1),2,85,(1,.88,.71))]):
        area('TW • Studio '+str(i),p,(33,4,1.9),d,w,col,color)
    for c in group.children:
        if c.name.startswith('TW–L'):c.hide_render=True
    for o in group.all_objects:
        if o.name.startswith('TW–L'):o.hide_render=True
    if bpy.data.collections.get('TW • Flight surfaces.001'):
        bpy.data.collections['TW • Flight surfaces.001'].hide_render=True
    body=bpy.data.collections.get('TW • Flight surfaces')
    cameras={
       'display':((23.047,9.451,-1.839),(33.29,4.355,1.84),33),
       'front':((24.52,6.192,-.133),(33.29,4.355,1.77),36),
       'low':((26.17,8.298,-2.16),(33.29,4.342,1.77),34),
       'oblique':((29.721,2.788,.175),(33.435,5.344,2.786),36),
       'detail':((30.127,4.206,1.564),(33.284,5.366,2.934),44),
       'pit':((30.262,6.211,-1.964),(33.12,3.911,2.715),33),
       'sky':((30.219,6.761,-3.572),(33.239,4.495,2.858),34),
       'edge':((29.32,10.597,-.51),(33.47,6.194,1.552),26),
    }
    for name in names:
        key,f=name.split('-')
        real=key.endswith('+')
        if body:body.hide_render=not real
        cam=rig.camera(col,'TW • '+name,*cameras[key.strip('+')])
        sc.frame_set(int(f))
        rig.render(sc,cam,out/(name+'.png'),width=int(os.getenv('WIDTH','768')),
                   samples=int(os.getenv('SAMPLES','6')))
views=os.getenv('VIEWS','display-1,display-111,display-165,display-241,sky+-151,sky+-241')
if views:proofs(views.split(','))
