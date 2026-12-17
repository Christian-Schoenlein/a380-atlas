"""From repo root: scripts/blender output/A380-Complete.blend -P scripts/nose_service_test.py"""
from pathlib import Path
import math, os, re, sys, time
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'src'))
import studio, rig

log=lambda *args:print(*args,flush=True)
OUT=BASE/'qa/nose_service'/os.getenv('QA_SUBDIR','')
OUT.mkdir(exist_ok=True,parents=True)
original=next(s for s in bpy.data.scenes if s.name.startswith('01 '))
source={o.name:o for o in original.objects if o.type=='MESH'}
log('SOURCE',original.name,len(source))
scene=bpy.data.scenes.new('Nose • local geometry test')
scene.world=original.world
bpy.context.window.scene=scene
rig.configure(scene)
stage=studio.collection('Nose test • display')
lights=studio.collection('Nose test • illumination')
views=studio.collection('Nose test • camera positions')
def extents(o):
    xyz=np.array([tuple(o.matrix_world@Vector(v)) for v in o.bound_box])
    return xyz.min(0),xyz.max(0)

def add(o,coll):
    if o.name not in coll.objects:coll.objects.link(o)
for o in original.objects:
    if o.type=='LIGHT' and any('Studio' in c.name for c in o.users_collection):add(o,lights)
    if o.type!='MESH':continue
    lo,hi=extents(o)
    if lo[0]<10 or any('Studio' in c.name for c in o.users_collection):add(o,stage)
    if lo[0]<1.46 and hi[0]>-.06 and lo[2]<6.68 and hi[2]>3.3 and abs((hi[1]+lo[1])*.5)<4:
        m=o.data
        log('AT NOSE',o.name,lo.round(4),hi.round(4),len(m.vertices),len(m.polygons),len(m.loop_triangles),
            'uv',len(m.uv_layers),'custom',m.has_custom_normals,'identity',o.matrix_world.is_identity)
log('LIGHTS',[o.name for o in lights.objects])
log('MESHES',len(stage.objects))
# Camera XYZ, target XYZ and lens in mm on a 36 mm sensor.
POSES={
    'closed':((-5.2,-7.2,5.48),(1.05,0,5.09),47),
    'open':((-5.2,-7.2,5.48),(1.05,0,5.09),47),
}
def photo(name,camkey):
    cam=rig.camera(views,'Nose • '+name,*POSES[camkey])
    rig.render(scene,cam,OUT/(name+'.png'),width=int(os.getenv('WIDTH','1024')),samples=int(os.getenv('SAMPLES','8')))
if os.getenv('STUDY'):
    photo('baseline','closed')
else:
    import nose_service
    controller=bpy.data.objects.new('Nose test • control',None)
    views.objects.link(controller)
    for k,msg in nose_service.PROPS:
        controller[k]=0.
        controller.id_properties_ui(k).update(min=0.,max=1.,description=msg)
    drivers=[]
    issues=[]
    def expect(ok,*details):
        if not ok:
            issues.append(details)
            log('FAILED CHECK',*details)
    def drive(ob,key,index,prop,expr):
        d=ob.driver_add(key,index).driver
        d.type='SCRIPTED'
        v=d.variables.new();v.name='a';v.type='SINGLE_PROP'
        v.targets[0].id=controller;v.targets[0].data_path='["'+prop+'"]'
        d.expression=re.sub(r'\bu\b','(max(0.,min(1.,a)))',expr)
        assert d.is_simple_expression
        drivers.append(d)
    def pose(shell,sweep=0.,tilt=0.):
        for (k,msg),amount in zip(nose_service.PROPS,(shell,sweep,tilt)):
            controller[k]=float(amount)
        controller.update_tag()
        bpy.context.view_layer.update()
        assert all(d.is_valid and d.is_simple_expression for d in drivers)
    def state(o):
        return o.data,o.parent,list(map(tuple,o.matrix_world)),len(o.data.vertices),len(o.data.polygons)
    prev={k:state(o) for k,o in source.items()}
    service=studio.collection('Nose test • build')
    start=time.monotonic()
    remove=nose_service.build(scene,service,source,drive)
    for k,o in remove.items():
        assert o is None or o.name in service.all_objects and not o.parent
        stage.objects.unlink(source[k])
    pose(0)
    assert prev=={k:state(o) for k,o in source.items()}
    objects={o.name:o for o in service.all_objects}
    log('built',len(objects),'objects in',round(time.monotonic()-start,2),'s')
    log('replaced',len(remove),'originals,',len(drivers),'native drivers')
    assert all(len(k.encode())<=63 for k in objects)
    meshes=[o for o in objects.values() if o.type=='MESH']
    for o in meshes:
        log(o.name,*[p.round(4) for p in extents(o)],len(o.data.loop_triangles))
    log('added triangles',sum(len(o.data.loop_triangles) for o in meshes)-
        sum(len(source[k].data.loop_triangles) for k in remove))
    def select(end):
        matches=[o for n,o in objects.items() if n.endswith(end)]
        assert len(matches)==1,end
        return matches[0]
    def arrays(o):
        v=nose_service.read(o.data.vertices,'co',3)
        f=nose_service.read(o.data.loop_triangles,'vertices',3,np.int32)
        m=np.asarray(o.matrix_world,dtype=np.float64)
        return v@m[:3,:3].T+m[:3,3],f
    def area(o):
        v,f=arrays(o)
        a,b,c=v[f].transpose(1,0,2)
        return np.linalg.norm(np.cross(b-a,c-a),axis=1).sum()*.5
    def stack(items):
        loc=[];tri=[];k=0
        for o in items:
            v,f=arrays(o)
            assert np.isfinite(v).all()
            loc.append(v);tri.append(f+k);k+=len(v)
        return np.vstack(loc),np.vstack(tri)
    def tree(v,f):return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
    def collision(name,a,b):
        hits=a.overlap(b)
        if hits:log('CONTACT',name,len(hits))
        return len(hits)
    for s,side,title,suffix in nose_service.SIDES:
        key=title+' • Cut skin'
        original_area=area(source[key])
        delta=area(remove[key])+area(select(side+' • radome outer face'))-original_area
        log('AREA',title,'closed area',round(original_area,8),'m² delta',delta)
        expect(abs(delta)<1.e-5,'skin area',side,delta)
        v,f=arrays(source[key])
        body=tree(v,f[(v[f,0].min(axis=1)<1.50)&(v[f,0].max(axis=1)>1.05)])
        v,f=arrays(select(side+' • radome outer face'))
        rim=v[v[:,0]>1.155]
        discrepancy=max(body.find_nearest(q)[3] for q in rim)
        log('SEAM max distance to original',side,discrepancy,'m')
        expect(discrepancy<2e-6,'split position',side,discrepancy)
        old=source['Air data probes • bonding strips • access panels'+suffix]
        fixed=select(side+' • fixed probes and panel markings')
        tapes=select(side+' • external bonding strips')
        assert len(old.data.polygons)==len(fixed.data.polygons)+len(tapes.data.polygons)
        assert len(fixed.data.uv_layers)==len(old.data.uv_layers)
        def ink(o):
            a=nose_service.read(o.data.uv_layers.active.data,'uv',2)
            return a[np.any(a!=0,axis=1)]
        expect(np.array_equal(ink(fixed),ink(old)),'fixed decal UV',side)
    plate=select('ivory weather array')
    rotor=select('turntable and trunnions')
    clevis=select('tilt clevis and backplate')
    shell=select('exploded view carrier')
    shell_members=[o for o in meshes if o.parent==shell]
    parts=[o for o in meshes if not o.parent and 'fixed hull' not in o.name and 'fixed probes' not in o.name]
    wall=source['EQ • sloped front wall, pressed returns and lower cover']
    static=tree(*stack(parts+[wall]))
    by_skin=[o for o in shell_members if any(k in o.name for k in ('outer face','inner skin','inner nose cap','radome apex','sandwich'))]
    v,f=stack(by_skin)
    _,ix=np.unique(v.round(5),axis=0,return_inverse=True)
    tri=ix.ravel()[f]
    edges=np.sort(np.vstack((tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]])),axis=1)
    edges,count=np.unique(edges,axis=0,return_counts=True)
    log('CLOSED LAMINATE, boundary segments after 10 micron weld',sum(count==1))
    expect(not np.any(count==1),'open shell edges')
    closed_v,closed_f=stack(shell_members)
    closed=tree(closed_v,closed_f)
    # A rotation around the common pivot preserves the radius of every point
    # on the rigid assembly. Nearest triangle to the hub gives a lower bound
    # on clearance for every combination of the two antenna channels.
    radius=np.linalg.norm(stack([plate,rotor,clevis])[0]-np.asarray(nose_service.HUB),axis=1).max()
    shell_radius=np.linalg.norm((closed_v-np.asarray(nose_service.CENTRE))[:,:2],axis=1).max()
    d0=closed.find_nearest(nose_service.HUB)[3]
    log('CENTRE BOUND',d0,'shell',radius,'plate & yoke radius',d0-radius,'all angles min margin')
    assert d0>radius
    assert np.max(np.abs(arrays(plate)[0]-arrays(source['EQ • scalloped ivory weather array'])[0]))<1e-6
    max_error=0.;failed=0
    sweep_values=[.75,.91666667,0.,.08333333,.25]
    samples=[]
    for a in sweep_values:
        for b in sweep_values:
            pose(0.,a,b)
            angle=nose_service.SWEEP*math.sin(math.tau*a)
            elevation=nose_service.TILT*math.sin(math.tau*b)
            axis=plate.matrix_world.to_3x3()@Vector((-1,0,0))
            target=Vector((-math.cos(angle)*math.cos(elevation),-math.sin(angle)*math.cos(elevation),math.sin(elevation)))
            max_error=max(max_error,(axis-target).length)
            v,f=stack([plate,clevis,rotor])
            t=tree(v,f)
            failed+=collision('shell at '+str((a,b)),t,closed)
            hits=t.overlap(static)
            if hits:
                pa=v[f[np.array([i for i,j in hits])]].mean(axis=1)
                log('DRIVE CONTACT',round(a,2),round(b,2),len(hits),pa.min(0).round(5),pa.max(0).round(5))
                issues.append(('drive contact',a,b,len(hits)))
            closest=min(closed.find_nearest(q)[3] for q in v[:len(plate.data.vertices)])
            samples.append(closest)
            if a in (0.,.25,.75) and b in (0.,.25,.75):
                log('POSE',round(math.degrees(angle),3),round(math.degrees(elevation),3),'nearest plate vertex • shell',round(1000*closest,3),'mm')
    log('CLOSED',len(samples),'poses. Minimum sampled clearance',round(1000*min(samples),4),'mm, max direction error',max_error)
    expect(max_error<1e-5 and not failed,'antenna sweep',failed,max_error)
    def check_path():
        pose(0.,.25,.25)
        poses=[]
        for a,b in [(0,0),(.25,.25),(.25,.75),(.75,.25),(.75,.75)]:
            pose(0.,a,b)
            poses.append(stack([plate,rotor,clevis]))
        allp=tree(np.vstack([v for v,f in poses]),np.vstack([f+i*len(v) for i,(v,f) in enumerate(poses)]))
        from collections import Counter
        def owner(items):
            labels=[]
            for o in items:labels.extend([o.name]*len(o.data.loop_triangles))
            return labels
        sm=owner(shell_members)
        fm=owner(parts+[wall])
        lower=[]
        # Per-unit slider speed bound for the carrier after the straight pull.
        v_max=math.hypot(3.13,1.14*math.pi/.65)+.978*math.pi/.57*shell_radius
        for u in np.linspace(0.,1.,21):
            pose(u)
            v,f=stack(shell_members)
            t=tree(v,f)
            expect(not collision(f'sweep against plate at {u}',t,allp),'shell and antenna',u)
            contact=collision(f'cover against fixed returns at {u}',t,static)
            expect(not contact or u==0.,'shell and returns',u)
            if contact:
                log('SEATED CONTACT TYPE',Counter((sm[i],fm[j]) for i,j in t.overlap(static)))
            speed=3.13 if u<=.3+1.e-6 else v_max
            lower.append(t.find_nearest(nose_service.HUB)[3]-radius-speed*.025)
            if u in (0,.25,.5,.75,1.):log('CARRIER',u,v.min(0).round(5),v.max(0).round(5))
        log('PATH 21 cover positions × 5 combined plate poses. Full motion lower bound',min(lower),'m')
        expect(min(lower)>0,'path bound',min(lower))
    check_path()
    for u in (.0001,.001,.005,.01):
        pose(u)
        t=tree(*stack(shell_members))
        n=collision(f'separating from frame at {u}',t,static)
        expect(not n,'initial separation',u)
    pose(0)
    # Check relative motion between the clevis and the yaw carrier.
    for y in (.25,.75):
        for z in (.25,.75,0):
            pose(0,y,z)
            hits=collision('pitch against yaw',tree(*arrays(rotor)),tree(*arrays(clevis)))
            expect(not hits,'gimbal interior',y,z,hits)
    log('GEOMETRY TEST TIME',round(time.monotonic()-start,2))
    POSES.update({
        'pair':((-6.25,-6.7,5.94),(-.32,1.08,4.98),45),
        'face':((-5.6,-.13,4.96),(1.2,0,5.018),38),
        'liner':((-2.2,-4.13,5.17),(-1.86,2.28,5.035),36),
        'drive':((-.46,-2.36,5.8),(.904,0,4.772),59),
        'link':((.06,-.883,5.153),(.923,-.066,4.75),57),
        'socket':((.30,-1.551,5.20),(1.266,-1.304,5.207),76),
        'braid':((-1.24,2.1,5.565),(-.695,1.94,5.25),68),
        'edge':((-1.34,1.11,5.49),(-.705,1.889,5.244),63),
        'frontal':((-2.66,-.5,4.91),(1.275,-.018,5.014),21.25),
    })
    shots={
        'closed':(0,0,0),
        'open':(1,.125,.25),
        'pair':(1,.102,.25),
        'whole':(0,0,0),
        'half':(.61,.08,.23),
        'face':(1,0,0),
        'liner':(1,0,0),
        'drive':(1,.75,.75),
        'link':(1,.75,.75),
        'socket':(1,0,0),
        'braid':(1,0,0),
        'edge':(1,0,0),
        'frontal':(1,0,0),
    }
    for key in filter(bool,os.getenv('SHOTS','closed,open,pair,face,liner,drive,link,socket').split(',')):
        pose(*shots[key])
        photo(key,'pair' if key in ('half','whole') else key)
    assert not issues,issues
