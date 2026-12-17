"""Blender | in-memory ground service checks. Never saves the assembly.

Run from the root with scripts/blender output/A380-Complete.blend -P scripts/gear_service_test.py
Set ORIGINAL=1 to photograph the untouched aircraft, or VIEWS=nose,wing,body
to get Cycles images with the service doors both closed and open.
"""
import os,sys,time
from pathlib import Path
import bpy,numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import rig,studio
dest=root/'qa/gear_service'/os.environ.get('RUN','.')
dest.mkdir(exist_ok=True,parents=True)
base=next(s for s in bpy.data.scenes if s.name.startswith('01   A380-841'))
bpy.context.window.scene=base
bpy.context.view_layer.update()
source={o.name:o for o in base.objects if o.type=='MESH'}
np.set_printoptions(precision=4,suppress=True)
print('GROUND',bpy.app.version_string,base.name,len(source),'meshes',flush=True)
views={
    'nose': ((-.32,-3.11,.98),(3.48,0,2.437),33),
    'well': ((1.62,-.51,1.336),(3.51,.02,3.54),28),
    'wing': ((27.497,.29,.514),(32.807,3.04,1.391),30),
    'wingbox': ((31.397,4.196,.663),(32.921,2.732,1.706),28),
    'body': ((44.217,4.958,.86),(38.19,2.607,1.322),34),
    'pocket': ((40.977,2.575,.363),(38.72,2.613,2.215),29),
    'hinges': ((3.62,-.146,1.3),(2.452,.143,3.415),32),
    'belly': ((40.233,0,.287),(35.012,0,1.397),28),
    'field': ((44.685,8.897,.923),(36.868,4.559,1.679),34),
}
def bounds(o):
    points=np.array([tuple(o.matrix_world@V(v)) for v in o.bound_box])
    return points.min(0),points.max(0)

def relevant(o,boxes=(((0,-6,-.2),(9,6,6)),((24,-8,-.2),(47,11,6)))):
    a,b=bounds(o)
    return any(np.all(a<q) and np.all(b>p) for p,q in boxes)
def geometry(ob):
    me=ob.data
    xyz=np.empty((len(me.vertices),3),np.float32)
    faces=np.empty((len(me.loop_triangles),3),np.int32)
    me.vertices.foreach_get('co',xyz.ravel())
    me.loop_triangles.foreach_get('vertices',faces.ravel())
    mat=np.array(ob.matrix_world)
    return xyz@mat[:3,:3].T+mat[:3,3],faces
if os.getenv('INVENTORY'):
    with open(dest/'inventory.txt','w') as f:
        for name,ob in sorted(source.items()):
            if relevant(ob,[((1.28,-.04,2.3),(6,.86,3.8)),((30.78,.79,1.503),(40.99,4.43,2.58))]):
                print(name,len(ob.data.vertices),*bounds(ob),ob.data.has_custom_normals,len(ob.data.uv_layers),file=f)
def render(scene,meshes,apply):
    shots=os.environ.get('VIEWS','')
    if not shots:return
    rig.configure(scene)
    c=studio.collection('Proof studio',scene.collection)
    for o in meshes:
        if relevant(o) and not o.hide_render and o.name not in scene.objects and not o.users_collection[0].name.startswith('Studio'):
            c.objects.link(o)
    scene.world=bpy.data.worlds.new('Proof world')
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.51,.626,.76,1)
    bg.inputs[1].default_value=.49
    floor=studio.mat('Proof concrete','898e99',.76,noise=(13,.26,.004,.08))
    studio.mesh('Proof apron',[(-180,-180,-.001),(180,-180,-.001),(180,180,-.001),(-180,180,-.001)],
                [(0,1,2,3)],c,floor,False)
    for i,(p,t,d,w) in enumerate((
        ((2.42,-3.06,1.21),(3.77,-.172,2.652),2.6,125),
        ((3.48,.016,1.32),(3.58,.01,3.61),1.2,45),
        ((6.72,3.753,1.43),(4.36,0,1.56),3,200),
        ((31.55,-.51,.71),(32.2,2.56,1.81),2.57,155),
        ((31.01,4.113,.962),(33.01,3.204,1.71),2.38,165),
        ((37.84,4.117,1.385),(37.04,2.75,2.31),2.024,66),
        ((40.246,2.662,.865),(39.04,2.832,2.589),1.73,87),
        ((38.144,.014,.61),(38.224,1.7,1.9),3.12,125),
        ((42.15,6.27,1.31),(38,3,1.39),4.3,338),
        ((35.144,9.74,2.6),(34.05,5.1,1.419),4.6,467))):
        studio.area('Proof • '+str(i),p,t,d,w,c,(1,.885,.745) if i%2 else (.813,.896,1))
    for label,q in ([('before',0)] if apply is None else [('closed',0),('open',1)]):
        if apply:apply(q)
        for key in shots.split(','):
            eye,at,lens=views[key]
            camera=rig.camera(c,'Proof • '+key,eye,at,lens)
            rig.render(scene,camera,dest/(label+'-'+key+'.png'),width=int(os.getenv('WIDTH','840')),samples=int(os.getenv('SAMPLES','6')))
scene=bpy.data.scenes.new('Proof • inspection doors')
bpy.context.window.scene=scene
if os.getenv('ORIGINAL'):
    render(scene,list(source.values()),None)
else:
    import gear_service as gs
    controller=bpy.data.objects.new('Proof controls',None)
    scene.collection.objects.link(controller)
    for prop,_ in gs.PROPS:controller[prop]=0.
    def drive(ob,key,index,prop,expr):
        curve=ob.driver_add(key,index)
        curve.keyframe_points.clear()
        d=curve.driver
        d.type='SCRIPTED'
        v=d.variables.new()
        v.name='u'
        v.type='SINGLE_PROP'
        v.targets[0].id=controller
        v.targets[0].data_path='["'+prop+'"]'
        d.expression=expr
        assert d.expression==expr and d.is_simple_expression,(prop,d.expression)
        return d
    assembly=studio.collection('Proof assembly',scene.collection)
    start=time.monotonic()
    mapping=gs.build(scene,assembly,source,drive)
    bpy.context.view_layer.update()
    print('ASSEMBLY',len(mapping),len(assembly.all_objects),sum(len(o.data.loop_triangles) for o in assembly.all_objects if o.type=='MESH'),round(time.monotonic()-start,3),flush=True)
    def retained(me,main):
        # Compare actual positions, UVs and painted normals on the distant
        # regions that later builders see under the original source keys.
        xyz=np.empty((len(me.vertices),3),np.float32)
        me.vertices.foreach_get('co',xyz.ravel())
        x,y,z=xyz.T
        keep=(x<29)|(x>42) if main else (x>6.5)|(z>4.1)
        if me.uv_layers:
            ids=np.empty(len(me.loops),np.int32)
            me.loops.foreach_get('vertex_index',ids)
            uv=np.empty((len(ids),2),np.float32)
            me.uv_layers[0].data.foreach_get('uv',uv.ravel())
            xyz=np.column_stack([xyz[ids],uv])
            keep=keep[ids]
        elif me.has_custom_normals:
            ids=np.empty(len(me.loops),np.int32)
            me.loops.foreach_get('vertex_index',ids)
            normals=np.empty((len(ids),3),np.float32)
            me.corner_normals.foreach_get('vector',normals.ravel())
            vn=np.zeros_like(xyz)
            vn[ids]=normals
            xyz=np.column_stack([xyz,vn])
        xyz=xyz[keep]
        return xyz[np.lexsort(xyz.T[:5 if me.uv_layers else 3])]
    copied=[]
    for key,ob in sorted(mapping.items()):
        print('REPLACE',key,len(source[key].data.polygons),len(ob.data.polygons) if ob else None)
        if ob:
            assert ob in list(assembly.all_objects) and ob.data!=source[key].data
            assert len(ob.data.uv_layers)==len(source[key].data.uv_layers)
            assert ob.data.has_custom_normals==source[key].data.has_custom_normals
            assert ob.matrix_world==source[key].matrix_world
            assert list(ob.data.materials)==list(source[key].data.materials)
            if key.startswith(('Port • ','Starboard • ','Air data probes')):
                main=any(label in key for label in ('Belly fairing','Pack outlets','fixed wing lower cover'))
                before,after=(retained(obj.data,main) for obj in (source[key],ob))
                same=before.shape==after.shape and np.array_equal(before[:,:3],after[:,:3])
                error=float(np.max(np.abs(before[:,3:]-after[:,3:]),initial=0)) if same else float('inf')
                print('RETAINED',key,len(before),len(after),same,'max UV or normal change',error,flush=True)
                copied.append((key,same,error))
    for ob in assembly.all_objects:
        if ob.type=='MESH':
            assert not ob.data.validate(verbose=False),ob.name
    tyres=[o for name,o in source.items() if 'Tyre • loaded' in name]
    print('WHEELS',len(tyres),min(bounds(o)[0][2] for o in tyres),max(bounds(o)[0][2] for o in tyres))
    assert len(tyres)==22 and all(o.name not in mapping and abs(geometry(o)[0][:,2].min())<1.e-6 for o in tyres)
    other=[o for name,o in source.items() if name not in mapping]
    def apply(u):
        for prop,_ in gs.PROPS:controller[prop]=float(u)
        controller.update_tag()
        bpy.context.view_layer.update()
    roles={'nose':62,'wing':79,'inner':94,'outer':99,'centre':99}
    limits={'wing':(.1,.25),'inner':(.70,.95),'outer':(.25,.35),'centre':(.25,.35)}
    moving_skins=[o for o in assembly.all_objects if o.get('Inspection') in roles]
    assert len(moving_skins)==12
    apply(0)
    for o in moving_skins:
        assert np.allclose(np.array(o.matrix_world),np.eye(4),atol=5.e-6),o.name
    for prop in (gs.NOSE,gs.WING,gs.BODY,None):
        apply(0)
        if prop is None:apply(1)
        else:
            controller[prop]=1.
            controller.update_tag()
            bpy.context.view_layer.update()
        for o in moving_skins:
            role=o['Inspection']
            active=prop is None or prop[0]==o.name[3]
            angle=np.degrees(o.matrix_world.to_quaternion().angle)
            assert abs(angle-(roles[role] if active else 0))<.001,(o.name,angle)
            if prop is not None:continue
            xyz=geometry(o)[0]
            if role in limits:
                lo,hi=limits[role]
                assert lo<=xyz[:,2].min()<=hi,(o.name,xyz.min(0))
            if role=='nose':
                assert abs(np.abs(xyz[:,1]).max()-1.36)<.005
                q=o.matrix_world@gs.skin(2,0)
                assert abs(q.z-2.50)<.006
                print('SECTION',o.name,tuple(q))
            print('OPEN',o.name,'swing',round(angle,4),'bounds',xyz.min(0),xyz.max(0),flush=True)
    render(scene,other,apply)
    if os.getenv('CHECK','1')!='0':
        from collections import Counter,defaultdict
        stations=[((1.12,-.001,1.446),(5.96,1.91,4.24)),((30.72,-.001,.03),(40.966,5.91,3.825))]
        both=os.getenv('SIDE','both')=='both'
        if both:stations=[((x,-d,z),(a,d,b))for (x,y,z),(a,d,b) in stations]
        new=set(assembly.all_objects)
        moving=[o for o in new if o.type=='MESH' and o.get('Inspection') and o.get('Inspection')!='sill' and (both or 'R • ' in o.name)]
        skins=('wing','nose','inner','outer','centre')
        use=(other+[o for o in new if o.type=='MESH' and o.get('Inspection') in (None,'sill')])
        def crop(ob):
            v,f=geometry(ob)
            lo=v[f].min(1)
            hi=v[f].max(1)
            keep=np.zeros(len(f),bool)
            for a,b in stations:keep|=((lo<=b)&(hi>=a)).all(1)
            if not keep.any():return
            ids,ff=np.unique(f[keep],return_inverse=True)
            return v[ids],ff.reshape(-1,3)
        class Solid:
            def __init__(self,ob,data):
                self.ob=ob
                self.v,self.f=data
                self.lo=self.v.min(0)
                self.hi=self.v.max(0)
                self.bvh=None
            def tree(self):
                if self.bvh is None:
                    self.bvh=BVHTree.FromPolygons(self.v.tolist(),self.f.tolist(),all_triangles=True)
                return self.bvh
        fixed=[]
        for o in use:
            if not relevant(o,stations) or o.users_collection[0].name.startswith('Studio'):continue
            data=crop(o)
            if data:fixed.append(Solid(o,data))
        print('CONTACT CHECK',len(fixed),'fixed,',len(moving),'moving',flush=True)
        # Vertical witness rays pass through the replaced shell and each
        # corresponding moving face only. Fixed internal equipment is meant
        # to remain visible behind these openings.
        ray_tests=[]
        for side in (-1,1) if both else (1,):
            for x,y,role in ((2.78,.347,'nose'),(32.672,3.126,'wing'),
                             (39.14,1.814,'inner'),(39.404,3.584,'outer'),
                             (39.242,2.7,'centre')):
                z=(gs.skin if role=='nose' else gs.deck)(x,y).z
                where='Port' if side<0 else 'Starboard'
                key=where+' • '+('Cut skin' if role=='nose' else 'Belly fairing')
                origin=V((x,y*side,z-.055))
                def reaches(bvh):
                    return bvh.ray_cast(origin,V((0,0,1)),.15)[0] is not None
                src=source[key]
                old=Solid(src,crop(src))
                newskin=next(p for p in fixed if p.ob==mapping[key])
                hits=[reaches(old.tree()),reaches(newskin.tree())]
                for state in (0,1):
                    apply(state)
                    leaves=[o for o in moving_skins if o['Inspection']==role]
                    hits.append(any(reaches(Solid(o,geometry(o)).tree()) for o in leaves))
                print('APERTURE',where,role,tuple(origin),'parked, cut, closed, open',hits,flush=True)
                ray_tests.append(hits)
        counts=Counter()
        hits=defaultdict(list)
        for t in np.linspace(0,1,int(os.getenv('STEPS','21'))):
            apply(float(t))
            for o in new:
                assert np.isfinite(np.array(o.matrix_world)).all()
                assert np.abs(o.matrix_world.determinant()-1)<2e-5
                if o.animation_data:assert all(fc.driver.is_valid for fc in o.animation_data.drivers),o.name
            parts=[Solid(ob,geometry(ob)) for ob in moving]
            def collision(a,b,system):
                if np.any(a.lo>b.hi) or np.any(a.hi<b.lo):return
                counts[system]+=1
                touch=a.tree().overlap(b.tree())
                if touch:
                    ii,jj=np.asarray(touch).T
                    va=a.v[a.f[ii]]
                    vb=b.v[b.f[jj]]
                    low=np.maximum(va.min((0,1)),vb.min((0,1)))
                    high=np.minimum(va.max((0,1)),vb.max((0,1)))
                    hits[(system,a.ob.name,b.ob.name)].append((t,len(touch),low,high))
            for a in parts:
                role=a.ob['Inspection']
                port='L • ' in a.ob.name
                assert (a.hi[1]<.002 if port else a.lo[1]>-.002) and a.lo[2]>0,(t,a.ob.name,a.lo)
                for b in fixed:
                    collision(a,b,('LEAF' if role in skins else role.upper())+(' SILL' if b.ob.get('Inspection')=='sill' else ' FIXED'))
                if role in skins:
                    for b in parts:
                        v=b.ob['Inspection']
                        if v in skins and a.ob.name<b.ob.name and role!=v:collision(a,b,'DOORS')
                        if v=='jack':collision(a,b,'RAMS')
                if role=='jack':
                    for b in parts:
                        if b.ob['Inspection']!='jack' or a.ob.name>=b.ob.name:continue
                        if a.ob.name.rsplit(' • ',1)[0]!=b.ob.name.rsplit(' • ',1)[0]:collision(a,b,'JACK PAIR')
                if role=='jack' and ' • rod' in a.ob.name:
                    other_end=a.ob.constraints[0].target
                    sleeve=assembly.all_objects[a.ob.name[:-3]+'cylinder']
                    gap=(a.ob.matrix_world.translation-other_end.matrix_world.translation).length
                    lengths=[max(x[2] for x in q.bound_box)for q in (a.ob,sleeve)]
                    if sum(lengths)<gap-.001 or max(lengths)>gap:
                        hits['LENGTH',a.ob.name,'stroke'].append((t,1,np.array([gap,*lengths]),np.array([gap,*lengths])))
            print('POSE',round(t,4),len(hits),flush=True)
        for key,data in sorted(hits.items()):
            worst=max(data,key=lambda q:q[1])
            print(*key,'from',round(data[0][0],4),'to',round(data[-1][0],4),'peak',round(worst[0],4),worst[1],worst[2],worst[3])
        # The cylinders sit around fixed cross-pins, the three wing
        # knuckles and the two nose toggles straddle their bolted sills.
        unexpected=[k for k in hits if k[0] not in ('JACK SILL','LINK SILL')]
        print('CHECKS',dict(counts),len(hits),'contact pairs',len(unexpected),'unexpected',flush=True)
        assert not unexpected,unexpected
        assert all(row==[True,False,True,False] for row in ray_tests),ray_tests
    assert all(same and error<.002 for key,same,error in copied),copied
