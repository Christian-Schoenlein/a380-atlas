"""Re-import the self-contained glTF with all animation clips and cameras."""
import bpy,sys,numpy as np,os,json
from pathlib import Path
from collections import Counter
import mathutils
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.fps=24
file=root/os.getenv('ANIMATED','output/Portable/A380-841 animated.glb')
bpy.ops.import_scene.gltf(filepath=str(file),import_pack_images=True)
bpy.context.view_layer.update()
objects=[o for o in s.objects if o.type=='MESH']
tri=sum(len(o.data.loop_triangles) for o in objects)
cand=Counter(o['travel_class'] for o in objects if 'seat_id' in o)
cams=sorted([o for o in s.objects if o.type=='CAMERA'],key=lambda o:o.name)
print('Loaded',len(objects),'parts',len(cams),'cameras',tri,'triangles',len(bpy.data.actions),'actions',dict(cand),flush=True)
print('First actions',[(a.name,len(a.slots)) for a in list(bpy.data.actions)[:15]],flush=True)
complete=os.getenv('RIG_DATA')
if complete:
    expect=json.loads(file.with_suffix('.json').read_text())
    assert len(objects)==expect['placed'] and tri==expect['triangles']
    assert len(cams)==len(expect['cameras'])==39
    assert len(bpy.data.actions)==len(expect['animations'])==19
    assert len([o for o in objects if o.get('Spool')in ('LP','IP','HP')])==408
else:
    assert len(objects)==6098 and tri==45683751 and len(cams)==29
    assert len(bpy.data.actions)>=14
assert sum(cand.values())==509
assert not any(i.users and i.source=='FILE' and not i.packed_file for i in bpy.data.images)
leaves=[o for o in objects if 'leaf_id' in o]
print('Leaf assemblies',len(leaves))
assert len(leaves)==38
s.frame_set(0)
rest={o:o.matrix_world.copy() for o in leaves}
s.frame_set(68)
moved=[o for o in leaves if max(abs(x) for r in (rest[o]-o.matrix_world) for x in r)>.001]
print('69',len(moved),'leaves moved',flush=True)
assert moved
for f in (1,69,117,185,235,474,570,686,781,841,873,970,1024,1116,1212,1303):
    s.frame_set(f-1)
    n=0
    for o in objects:
        if abs(o.matrix_world.to_3x3().determinant())>.0000001:n+=1
    print('POSE',f,'visible',n,flush=True)
if complete:
    path=root/complete
    spec=json.loads(path.with_suffix('.json').read_text())
    src=np.load(path.with_suffix('.npz'))
    poses=src['world'];hidden=src['invisible']
    extras=[(i,s.objects.get(n['name']))for i,n in enumerate(spec['nodes'])if 'mesh'in n]
    assert len(extras)==expect['placed']-len(spec['carry'])
    assert all(o and o.type=='MESH'for i,o in extras),[spec['nodes'][i]['name']for i,o in extras if not o][:8]
    # glTF stores its Y-up correction in the single root. Blender folds
    # that root into imported objects and rotates every local mesh +90 X.
    # Check that change of basis on the actual mesh coordinates before
    # using it to compare the motion in the native vertex frame.
    sys.path.insert(0,str(root/'scripts'))
    from gltf_read import File
    glb=File(file)
    target={n['name']:n['mesh']for n in glb.doc['nodes']if 'mesh'in n}
    zup=np.array([[1.,0.,0.,0.],[0.,0.,-1.,0.],[0.,1.,0.,0.],[0.,0.,0.,1.]])
    confirmed=set();md=0.
    for i,o in extras:
        mesh=target[o.name]
        if mesh in confirmed:continue
        confirmed.add(mesh)
        p=glb.meshes[mesh]['primitives']
        u=np.concatenate([glb.get(q['attributes']['POSITION'])for q in p])
        v=np.empty((len(o.data.vertices),3),dtype='f')
        o.data.vertices.foreach_get('co',v.ravel())
        def extent(verts):return np.array([verts.min(0),verts.max(0)])
        err=np.abs(extent(u@zup[:3,:3].T)-extent(v)).max()
        md=max(md,float(err))
        assert err<.00002,(o.name,err)
    print('Local vertex basis verified',len(confirmed),'mesh extents, max',md,flush=True)
    checked=0;worst=0.;peak=''
    indices=[i for i,o in extras]
    for j,f in enumerate(src['checks']):
        s.frame_set(int(f)-1)
        m=np.array([o.matrix_world for i,o in extras])@zup
        off=abs(np.linalg.det(m[:,:3,:3]))<1.e-10
        assert np.all(off==hidden[j,indices]),(f,int(off.sum()),int(hidden[j,indices].sum()))
        d=np.abs(m-poses[j,indices]).max((1,2))
        d[off]=0.
        checked+=int(np.sum(~off))
        if float(d.max())>worst:
            worst=float(d.max());peak=extras[d.argmax()][1].name+' at '+str(f)
    print('Absolute imported poses',checked,'worst',worst,peak,flush=True)
    assert worst<.00015
    results=dict(cameras=len(cams),actions=len(bpy.data.actions),triangles=tri,seats=sum(cand.values()),
       type_counts=dict(cand),local_meshes=len(confirmed),max_extent_error=md,additional_samples=checked,max_world_component=worst,worst=peak)
    Path(os.getenv('IMPORT_AUDIT','qa/rig-reimport.json')).write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
if os.getenv('PROOF'):
    import rig,apron,exhibition as e,studio
    rig.configure(s,9)
    apron.environment(s)
    s.world=e.stage_world(s.world,'Exhibit',(.043,.075,.122),.955)
    c=studio.collection('Proof')
    studio.mesh('Floor',[(x,y,-.004) for x,y in [(-1450,-1450),(1450,-1450),(1450,1450),(-1450,1450)]],[(0,1,2,3)],c,e.infinite_floor(True),False)
    samples=[(2,69),(15,570),(13,474),(25,1024),(29,1303)]
    folder=root/'qa'
    if complete:
        samples=[(1,1),(15,570),(25,1024),(30,1391),(34,1570),(36,1649),(38,1716)]
        folder=Path(os.getenv('IMPORT_VIEWS','qa/rig-import'))
        folder.mkdir(parents=True,exist_ok=True)
    for k,f in samples:
        s.frame_set(f-1)
        cam=cams[k-1]
        cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36
        if k<=29:shot=json.loads((root/'build/motion.json').read_text())['shots'][k-1]
        else:
            shot=expect['cameras'][k-1].copy()
            shot['ev']=.42 if k in (30,38)else 1.15
        cam.data.lens=shot['lens'];cam.data.clip_start=.01
        if 21<=k<=29:
            eye=cam.location.copy()
            v=cam.matrix_world.translation
            studio.area('Soft light'+str(k),v+mathutils.Vector((0,0,.137)),shot['focus'],.72,6,c,(1,.889,.814),.62)
        rig.render(s,cam,folder/f'imported-anim-{k:02}.png',width=890,samples=8,exposure=shot['ev'])
print('Animated binary imported and posed',flush=True)
