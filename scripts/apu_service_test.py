"""QA on the unmodified master. Run from the repository root.

scripts/blender output/A380-Complete.blend -P scripts/apu_service_test.py
BEFORE=1 selects the original model and CHECK=1 skips the Cycles render.
By default, the test links local objects and the sun. FULL=1 links all meshes.
"""
from pathlib import Path
import os, sys, json, time
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
from mathutils.bvhtree import BVHTree
import rig
test_start=time.monotonic()
qa=root/'qa/apu_service'
qa.mkdir(exist_ok=True)
tag=os.getenv('TAG') or 'trial-'+str(time.time_ns())
dest=qa/tag
dest.mkdir(exist_ok=False)
original=next(s for s in bpy.data.scenes if s.name.startswith('01 '))
source={o.name:o for o in original.objects if o.type=='MESH'}
scene=bpy.data.scenes.new('APU | Test')
bpy.context.window.scene=scene
parts=collection('Reference aircraft')
stage=collection('APU test stage')
scene.world=original.world
if not scene.world:scene.world=bpy.data.worlds.get('Studio • High cloud')
def bounds(o):
    v=np.array([o.matrix_world@Vector(p) for p in o.bound_box])
    return v.min(0),v.max(0)
def near(o):
    a,b=bounds(o)
    return b[0]>63 and a[0]<72 and b[1]>-8 and a[1]<8 and b[2]>5 and a[2]<12
def stamp(*args):
    print(f'{time.monotonic()-test_start:6.2f}',*args,flush=True)
paint()
assert len(source)>500
stamp('Reference',original.name,len(source),'world',scene.world)
earlier=bool(os.getenv('BEFORE'))
if earlier:
    for n,o in source.items():
        a,b=bounds(o)
        if b[0]>65.26 and a[0]<68.7 and b[1]>-1.6 and a[1]<1.6 and b[2]>5.4 and a[2]<9.7:
            m=o.data
            print(f'{n:62s}  {len(m.vertices):6d} v  {len(m.polygons):6d} p  {len(m.loop_triangles):6d} t   {len(m.uv_layers)} uv  {m.has_custom_normals}   {a.round(3)} … {b.round(3)}')
        if any(s in n for s in ('Cut skin','APU shroud','Air data probes','Flush APU','APU tailpipe','Cone ribs','Fire-resistant lining')):
            assert o.matrix_world==Matrix.Identity(4)
    for o in original.objects:
        if o.type=='LIGHT' and (o.data.type=='SUN' or near(o)):
            print('Source light',o.name,o.location[:],o.data.energy)
shots={
    'newkeel':((66.17,-.747,2.964),(66.915,-.071,7.44),29),
    'wide':((66.18,-4.76,3.54),(66.931,-.26,6.45),35),
    'service':((66.443,-.748,5.297),(67.089,1.008,6.575),21),
    'body':((67.182,-.516,4.234),(66.892,-.121,7.854),29.5),
    'keel':((66.17,-.747,2.964),(66.915,-.071,7.44),32),
    'right':((66.443,-.748,5.297),(67.089,1.008,6.575),25),
    'hinge':((66.823,-2.262,6.805),(67.286,-.955,7.352),67),
    'pressure':((67.472,-2.357,5.332),(67.636,-.492,6.888),68),
    'fan':((66.083,-.76,6.83),(66.566,-.26,7.88),26),
    'elbow':((63.914,1.968,10.00),(65.726,.729,9.341),49),
    'outside':((66.18,-4.76,3.54),(66.931,-.26,7.035),46),
    'inside':((67.81,-.175,4.52),(66.76,-.04,7.77),29),
    'inlet':((63.831,3.535,11.831),(65.756,.68,9.20),67),
    'front':((64.47,-.153,3.425),(67.24,.032,7.315),34),
    'port':((66.81,.49,5.47),(67.16,-1.061,6.53),31),
    'sump':((67.91,-.373,6.247),(66.269,-.085,7.731),41),
}
def prepare(replacements):
    for n,o in source.items():
        if n not in replacements and (os.getenv('FULL') or near(o)):
            parts.objects.link(o)
    for o in original.objects:
        if o.type=='LIGHT' and o.data.type=='SUN':parts.objects.link(o)
    rig.configure(scene,8)
    bpy.context.view_layer.update()
def take(name,frame):
    eye,aim,lens,*params=shots[name]
    cam=rig.camera(stage,frame+' '+name,eye,aim,lens,roll=params[0] if params else 0)
    width=int(os.getenv('WIDTH','1000'))
    samples=int(os.getenv('SAMPLES','8'))
    rig.render(scene,cam,dest/(frame+'-'+name+'.png'),width,round(width*.63),samples,.38 if name in ('outside','inlet') else float(os.getenv('EV','.75')))
if earlier:
    prepare({})
    for shot in os.getenv('SHOTS','outside,inlet').split(','):
        if shot:take(shot,'before')

if not earlier:
    import apu_service as mod
    controller=bpy.data.objects.new('Test articulation',None)
    stage.objects.link(controller)
    movement=collection('Only APU replacement geometry')
    for key,desc in mod.PROPS:
        controller[key]=0.
        controller.id_properties_ui(key).update(min=0.,max=1.,description=desc)
    def drive(ob,key,index,prop,expr):
        d=ob.driver_add(key,index).driver
        d.type='SCRIPTED'
        v=d.variables.new();v.type='SINGLE_PROP';v.name='u'
        v.targets[0].id=controller;v.targets[0].data_path='["'+prop+'"]'
        d.expression=expr
        assert d.is_simple_expression,(key,expr)
        return d
    def pose(value,intake=None):
        controller[mod.DOOR]=float(value)
        controller[mod.INTAKE]=float(value if intake is None else intake)
        controller.update_tag()
        scene.frame_set(1+round(100*value))
        bpy.context.view_layer.update()
    replacements=mod.build(scene,movement,source,drive)
    new=list(movement.all_objects)
    meshes=[o for o in new if o.type=='MESH']
    total=sum(len(o.data.loop_triangles) for o in meshes)
    removed=sum(len(source[key].data.loop_triangles) for key in replacements)
    stamp('New objects',len(new),len(meshes),'meshes',total,'triangles, net',total-removed)
    prepare(replacements)
    pose(0)
    assert all(o not in source.values() for o in new)
    for n,o in replacements.items():
        assert o.parent is None and o in new and o.name not in source
        a=source[n].data;b=o.data
        assert list(a.materials)==list(b.materials)
        assert len(a.uv_layers)==len(b.uv_layers)
        def faces(m):
            v=mod.read(m.vertices,'co',np.float32,3)
            f=mod.read(m.loop_triangles,'vertices',np.int32,3)
            mask=v[f,0].min(axis=1)<64.90
            mid=mod.read(m.polygons,'material_index',np.int32,1)[mod.read(m.loop_triangles,'polygon_index',np.int32,1)[mask]]
            uv=[mod.read(l.data,'uv',np.float32,2)[mod.read(m.loop_triangles,'loops',np.int32,3)[mask]] for l in m.uv_layers]
            return [v[f[mask]],mid,*uv]
        left=faces(a);right=faces(b)
        assert all(np.array_equal(aa,bb) for aa,bb in zip(left,right)),n
        stamp('Retained',n,len(left[0]),'forward faces, positions, paint and UVs identical')
    for o in meshes:
        area=mod.read(o.data.polygons,'area',np.float32,1)
        if (area<1e-12).any():print('BAD',o.name,(area<1e-12).sum(),float(area.min()))
        if os.getenv('VERBOSE'):print(o.name,len(o.data.loop_triangles))
    def vertices(o):
        mat=np.array(o.matrix_world)
        return mod.read(o.data.vertices,'co',np.float32,3)@mat[:3,:3].T+mat[:3,3]
    parts_by_name={o.name:o for o in new}
    for angle,air in [(0.,1.),(1.,0.),(.12,.24),(.2,.8),(.94,.1)]:
        pose(angle,air)
        def verify_rotation(name,target):
            part=parts_by_name[name]
            assert abs(part.rotation_axis_angle[0]-target)<.00001,(name,angle,air,part.rotation_axis_angle[0],target)
        verify_rotation('APU intake • Aft pivot',-.28*(1-cos(pi*air)))
        verify_rotation('315BL • Forward pivot',-1.14 if .1<=angle<=.8 else -.57*(1-cos(pi*min(1,angle*10,(1-angle)*5))))
        for i in range(1,5):
            verify_rotation(f'315AL • Hook {i} axis',.64*(1-cos(pi*min(1,max(0,(angle-.05)*10)))))
        if angle in (0.,1.):
            for name,sign in [('315AL',-1),('315AR',1)]:
                verify_rotation(name+' • Hinge axis',angle*mod.SWING*sign)
    stamp('Independent slider checks passed')
    if not os.getenv('CHECK'):
        for frame,value,select in [('shut',0,'outside,inlet'),('latch',.26,'pressure'),('part',.54,'wide'),('half',.60,'outside,inlet'),('open',1.,'outside,inside,front,sump,port,inlet,keel,right,hinge,elbow')]:
            pose(value)
            for name in os.getenv(frame.upper(),select).split(','):
                if name:take(name,frame)
    for u in (0.,.1,.2,.3,.5,.75,.9,1.):
        pose(u)
        for start in ('315AL','315AR'):
            obj=next(o for o in new if o.name==start+' • Painted outer face')
            v=mod.read(obj.data.vertices,'co',np.float32,3)
            world=vertices(obj)
            line=world[abs(v[:,1])<.0035]
            low=line[line[:,2].argmin()]
            back=line[line[:,2].argmax()]
            if u==1.:
                assert 5.49<=low[2]<=5.52 and 6.63<=back[2]<=6.66,(low,back)
            if u==0.:assert abs(v-world).max()<2e-5
            stamp(f'{u:.2f} {start}',low.round(5),back.round(5))
        for o in new:
            if o.name.endswith(' • Sleeve'):
                rod=next(r for r in new if r.name==o.name.replace(' • Sleeve',' • Chrome rod'))
                d=rod.matrix_world.translation-o.matrix_world.translation
                if u==0.:o['length']=d.length
                err=max((o.matrix_world.to_3x3()@mod.Z-d.normalized()).length,
                        (rod.matrix_world.to_3x3()@mod.Z+d.normalized()).length)
                assert err<1e-4,(o.name,err)
                reach=(.76 if 'ram' in o.name else .72)+.707
                assert d.length<o['length']*reach,(o.name,u,d.length,reach)
                if u in (0.,1.):print('STAY',o.name,round(d.length,5),round(d.length/o['length'],4))
    stamp('Poses verified')
    def fit():
        """Cross-check against scene 01, using actual displaced triangle pairs."""
        import itertools
        lo=np.array([65.14,-2.,5.35])
        hi=np.array([68.74,2.,10.26])
        def shape(o,cut=False):
            xyz=vertices(o)
            f=mod.read(o.data.loop_triangles,'vertices',np.int32,3)
            if cut:
                ok=np.all((xyz>lo)&(xyz<hi),axis=1)
                f=f[ok[f].any(1)]
                if not len(f):return
                unique,idx=np.unique(f.ravel(),return_inverse=True)
                xyz=xyz[unique]
                f=idx.reshape(-1,3)
            return xyz,f
        def tree(xyz,f):
            return BVHTree.FromPolygons(xyz.tolist(),f.tolist(),all_triangles=True),xyz.min(0),xyz.max(0),xyz,f
        def compare_skin(s,code):
            before=tree(*shape(source[s+' • Cut skin'],True))[0]
            pieces=[o for o in meshes if o.name==code+' • Painted outer face' or
                    (s=='Port' and '315BL outer face' in o.name) or (s=='Starboard' and 'Intake face' in o.name)]
            for o in pieces:
                xyz,f=shape(o)
                points=np.vstack([xyz,xyz[f].mean(1)])
                err=max(before.find_nearest(p)[-1] for p in points)*1000
                stamp('FIT',o.name,len(points),'samples. Max mm',round(err,6))
                assert err<.033,(o.name,err)
        pose(0)
        compare_skin('Port','315AL')
        compare_skin('Starboard','315AR')
        moving=[o for o in meshes if o.parent or len(o.constraints)]
        fixed=[o for o in meshes if o not in moving]+[o for o in parts.objects if o.type=='MESH']
        stationary={}
        for o in fixed:
            a,b=bounds(o)
            if np.any(b<lo) or np.any(a>hi):continue
            data=shape(o,True)
            if data:stationary[o.name]=tree(*data)
        labels={}
        def line_of_sight(name,origin,aim):
            direction=(aim-origin).normalized()
            best=10.
            target='Sky'
            for label,data in (*stationary.items(),*active.items()):
                point,normal,index,dist=data[0].ray_cast(origin,direction,best)
                if point is not None and dist<best:
                    best=dist
                    target=label
            stamp('First surface',u,name,target,round(best,5),'m')
        def compare(left,right):
            name,x=left
            other,y=right
            if (x[2]<y[1]).any() or (y[2]<x[1]).any():return
            clash=x[0].overlap(y[0])
            if not clash:return
            pair=name+' / '+other
            if pair not in labels:labels[pair]=[]
            xyz=x[3][x[4][[p[0] for p in clash]]].mean(1)
            labels[pair].append((float(u),len(clash),xyz.min(0).round(4).tolist(),xyz.max(0).round(4).tolist()))
        for u in map(float,os.getenv('POSES','0,.025,.06,.12,.17,.2,.231,.27,.325,.425,.55,.72,.88,1').split(',')):
            pose(u)
            active={o.name:tree(*shape(o)) for o in moving}
            if u in (0.,.12,1.):
                line_of_sight('315BL',mod.polar(67.70,-1.116,-1,-.17),mod.polar(67.70,-1.116,-1,.16))
                line_of_sight('inlet',mod.polar(65.122,1.036,1,-.188),mod.polar(65.66,1.036,1,.167))
            for first in active.items():
                for second in stationary.items():compare(first,second)
            for left,right in itertools.combinations(active.items(),2):
                a,b=parts_by_name[left[0]],parts_by_name[right[0]]
                if a.parent!=b.parent or a.constraints or b.constraints:compare(left,right)
            stamp('BVH sample',u,len(active),'moving against',len(stationary),'fixed')
        (dest/'contacts.json').write_text(json.dumps(labels,indent=2,ensure_ascii=False))
        for label,pairs in sorted(labels.items()):
            worst=max(pairs,key=lambda p:p[1])
            print('PAIR',label,len(pairs),pairs[0][0],pairs[-1][0],worst[1:])
        # A pivot shares space with its pin, and a stay with its end eyes.
        # No moving mesh should cross another aircraft assembly, the recut
        # body or either leaf's painted face.
        guard=set(source)|{o.name for o in replacements.values()}|{
            o.name for o in meshes if 'outer face' in o.name or 'Intake face' in o.name}
        hits=[pair for pair in labels if any(pair.startswith(n+' / ') or pair.endswith(' / '+n) for n in guard)]
        assert not hits,hits
        stamp('No external contacts in sampled poses')
    if os.getenv('FIT','1')=='1':fit()
    stamp('Done')
