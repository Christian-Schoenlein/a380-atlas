"""From project root, run scripts/blender --python scripts/cockpit_test.py -- observer captain ..."""
import bpy,sys,json,math,os
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
import cockpit
from math import pi
out=root/'qa/cockpit';out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
marker=bpy.data.objects.new("Existing object",None)
sc.collection.objects.link(marker);marker.location=(1,3,7)
deck=cockpit.build()
assert tuple(marker.location)==(1,3,7) and marker.name in sc.collection.objects
assert deck.name=='Flight deck'
assert all(ob==marker or ob.name in deck.all_objects for ob in sc.objects)
assert len(cockpit.images)==2 and all(min(tex.size)>0 for tex in cockpit.images.values())
bpy.context.view_layer.update()
for ob in deck.all_objects:
    if ob.type=='MESH':
        extent=[(ob.matrix_world@Vector(p)).x for p in ob.bound_box]
        if max(extent)>5.5201:print('Beyond rear station',ob.name,max(extent),flush=True)

(out/'legends.json').write_text(json.dumps(sorted(cockpit.legends)))
print('FD:',len(deck.all_objects),'objects,',sum(len(o.data.polygons) for o in deck.all_objects if o.type=='MESH'),'faces,',len(cockpit.legends),'legends, missing',cockpit.legends-set(cockpit.lookup),flush=True)
views={
'observer':((4.005,0,7.23),(2.435,0,6.70),19),
'captain':((3.225,-.631,7.15),(2.394,-.46,6.649),17),
'pedestal':((3.47,-.28,7.195),(2.94,0,6.325),30),
'close':((3.013,-.452,6.84),(2.385,-.453,6.583),30),
'overhead':((3.55,.001,6.66),(3.225,0,7.52),15),
'aft':((2.639,.026,7.119),(4.9,0,6.762),19),
'seat':((3.98,.318,7.38),(3.15,-.738,6.60),22),
'stick':((3.255,-.55,7.018),(2.923,-1.12,6.462),28),
'quad':((3.29,-.244,6.908),(2.935,0,6.407),39),
'wide':((4.636,.01,7.28),(2.68,0,6.791),22),
'console':((3.725,-.018,7.50),(2.788,0,6.365),24),
'profile':((3.874,.217,7.164),(2.63,-.565,6.719),21),
'hero':((4.115,.002,7.249),(2.57,0,6.665),17),
'outside':((1.112,-3.767,8.314),(3.072,0,6.98),34),
}
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['observer']
if args==['data']:sys.exit(0)
if os.getenv('QA_HULL'):
    bpy.context.view_layer.update()
    import section
    bad=[]
    for o in deck.all_objects:
        if o.type!='MESH':continue
        vs=[o.matrix_world@v.co for v in o.data.vertices]
        top=max((v.z-section.surface(v.x,abs(v.y)),tuple(v)) for v in vs)
        if top[0]>.001:bad.append((top,o.name))
    print('Intersecting outer loft',sorted(bad,reverse=True),flush=True)
world=bpy.data.worlds.new('Studio');sc.world=world;world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.78,.875,1,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=1.6
def light(pos,target,W,size,c):
    data=bpy.data.lights.new('Softbox','AREA');data.energy=W;data.shape='DISK';data.size=size;data.color=c
    o=bpy.data.objects.new('Softbox',data);sc.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
light((2.23,-.71,7.17),(3.2,0,6.42),9,.61,(1,.89,.76))
light((2.65,1.04,7.12),(2.51,0,6.60),11,.58,(.71,.86,1))
light((3.78,0,7.52),(2.68,0,6.48),8,1,(1,.92,.78))
if os.getenv('QA_GLASS'):
    import skin,studio,rig,numpy as np
    studio.paint()
    if os.getenv('QA_FACING'):
        # Diagnostic only: a thin laminate seen from inside can totally reflect
        # at typical pupil angles with Layer Weight's back-face Fresnel output.
        nt=studio.P.screen.node_tree
        src=next(n for n in nt.nodes if n.type=='LAYER_WEIGHT')
        dst=next(n for n in nt.nodes if n.type=='MATH')
        nt.links.new(src.outputs['Facing'],dst.inputs[0])
    c=studio.collection('Test fixture')
    for s in (-1,1):
        with np.load(root/'assets/formed'/('shell%d.npz'%s)) as a:
            v=a['verts'];fs=a['faces'];f=fs[(v[fs,0]<6).all(axis=1)]
            ids,idx=np.unique(f.ravel(),return_inverse=True)
            studio.mesh("QA nose",v[ids],idx.reshape(-1,3),c,studio.P.white,True,all_tri=True)
        skin.windshield(c,s,skin.openings(s))
    for ob in sc.objects:
        if ob.type=='LIGHT' and ob.name.startswith('Softbox'):ob.hide_render=True
    rig.set_light(sc)
if os.getenv('QA_RAY'):
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    ceiling=cockpit.panel(3188,0,7490,-74)
    from collections import Counter
    for target_y in range(-615,-140,50):
        blocked=Counter()
        for target_x in range(-418,419,18):
            pos=ceiling(target_x,target_y,65)*.001
            ok,xx,n,idx,obj,mat=sc.ray_cast(deps,pos,-ceiling.w,distance=.0648)
            if ok and ('Crown' in obj.name or 'shell' in obj.name):
                blocked[obj.name]+=1
                if blocked[obj.name]==1:print('Trim',tuple(xx),idx,flush=True)
        print('Overhead trim intersections',target_y,dict(blocked))
    for name in ['captain','observer']:
        from collections import Counter
        origin=Vector(views[name][0])
        for o in deck.all_objects:
            if o.type!='MESH' or not any(m==cockpit.M['lcd'] for m in o.data.materials):continue
            for poly in o.data.polygons:
                if o.data.materials[poly.material_index]!=cockpit.M['lcd']:continue
                vv=[o.matrix_world@o.data.vertices[v].co for v in poly.vertices]
                blockers=Counter()
                for i in range(13):
                    for j in range(13):
                        u=(i+.5)/13;v=(j+.5)/13
                        q=vv[0].lerp(vv[1],u).lerp(vv[3].lerp(vv[2],u),v)
                        ok,xx,n,idx,obj,mat=sc.ray_cast(deps,origin,(q-origin).normalized(),distance=(q-origin).length-.0001)
                        if ok:blockers[obj.name]+=1
                print('Screen check',name,o.name,dict(blockers),flush=True)
    for origin in ((3.225,-.631,7.15),(4.005,0,7.23)):
        for t in ((2.14,-.45,7.07),(2.14,.45,7.07),(2.1,-.22,7.02),(2.1,-.22,7.13),(2.58,-1.009,6.51),(2.59,-1.009,6.56),(2.71,-1.13,7.1),(3.43,-1.56,7.04)):
            p=Vector(origin);d=(Vector(t)-p).normalized();contacts=[]
            for _ in range(10):
                ok,x,n,idx,obj,mat=sc.ray_cast(deps,p,d,distance=4)
                if not ok:break
                contacts.append((obj.name,tuple(round(q,3) for q in x)))
                p=x+d*.001
            print('QA ray',origin,t,contacts[:5],flush=True)
cam=bpy.data.cameras.new('QA');camera=bpy.data.objects.new('QA',cam);sc.collection.objects.link(camera);sc.camera=camera
cam.clip_start=.014;cam.clip_end=90
if os.getenv('QA_GPU'):
    import rig
    rig.configure(sc)
sc.render.engine='CYCLES';sc.cycles.samples=int(os.getenv('SAMPLES',5));sc.cycles.use_denoising=True
sc.cycles.max_bounces=5;sc.cycles.transparent_max_bounces=8
sc.render.resolution_x=int(os.getenv('RES',1050));sc.render.resolution_y=int(sc.render.resolution_x*.674);sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.render.image_settings.file_format='PNG'
for name in args:
    pos,target,cam.lens=views[name]
    camera.location=pos;camera.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=str(out/(os.getenv('QA_PREFIX','')+name+'.png'));bpy.ops.render.render(write_still=True)
