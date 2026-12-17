"""Standalone background-only Cycles checks. Run via scripts/blender."""
import sys,os,time
from pathlib import Path
import bpy
from mathutils import Vector as V
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import machinery as m
target=ROOT/'qa/machinery'
scene=bpy.context.scene
for o in list(scene.objects):bpy.data.objects.remove(o,do_unlink=True)
t=time.monotonic()
mode=os.getenv('MACH','all')
if mode=='engine':m.engines(m.collection('Engines'))
elif mode=='gear':m.gear(m.collection('Landing gear'))
else:m.build()
print('ASSEMBLED',time.monotonic()-t,'sec',len(scene.objects),'objects',sum(len(o.data.polygons) for o in scene.objects if o.type=='MESH'),'faces',sum(len(d.polygons) for d in bpy.data.meshes),'unique faces',flush=True)
for o in scene.objects:
    if 'Intake •' in o.name or 'Fan cowls' in o.name or 'Tyre •' in o.name:
        bpy.context.view_layer.update()
        vs=[o.matrix_world@v.co for v in o.data.vertices]
        print(o.name,'BOUNDS',[(round(min(t),4),round(max(t),4)) for t in zip(*vs)])
if mode=='all':
    assert len([o for o in scene.objects if 'Tyre • loaded' in o.name])==22
    assert len([o for o in scene.objects if 'Carbon discs' in o.name])==16
    assert len([o for o in scene.objects if 'LP fan •' in o.name])==4
    assert len([o for o in scene.objects if 'Inboard only' in o.name])==2
    assert all(o.type=='MESH' for o in scene.objects)
    assert all(min((o.matrix_world@v.co).z for v in o.data.vertices) >= -.00002 for o in scene.objects)
    assert all(abs(min((o.matrix_world@v.co).z for v in o.data.vertices))<.00002 for o in scene.objects if 'Tyre • loaded' in o.name)
    print('Checks passed • tyre contact, no geometry below ground, brakes, fans, reversers',flush=True)
if os.getenv('FIT'):
    import studio,skin,wings
    studio.paint()
    skin.build()
    wings.build()
    if (ROOT/'src'/'belly.py').exists():
        import belly
        belly.build()
if os.getenv('CHECK'):sys.exit(0)
scene.render.engine='CYCLES';scene.cycles.samples=int(os.getenv('SAMPLES',8));scene.cycles.max_bounces=5;scene.cycles.use_denoising=True
if os.getenv('GPU'):
    import rig
    rig.configure(scene,scene.cycles.samples)
scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
scene.render.resolution_x=int(os.getenv('WIDTH',980));scene.render.resolution_y=int(scene.render.resolution_x*.73)
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
scene.world.use_nodes=True
world=scene.world.node_tree.nodes.get('Background')
world.inputs[0].default_value=(.65,.78,1,1);world.inputs[1].default_value=.79
cam=bpy.data.cameras.new('Test');scene.camera=m.instance(cam,'Test',scene.collection)
camera=scene.camera
def light(name,size,power,color):
    d=bpy.data.lights.new(name,'AREA');d.shape='RECTANGLE';d.size=size;d.size_y=size*.47;d.energy=power;d.color=color
    return m.instance(d,name,scene.collection)
key=light('Key',6,1650,(1,.91,.8));fill=light('Fill',5,740,(.86,.94,1));back=light('Rim',5,2150,(.85,.94,1))
def aim(o,p,c):
    o.location=p;o.rotation_euler=(V(c)-V(p)).to_track_quat('-Z','Y').to_euler()
g=m.Parts();g.box((26,0,-.082),(155,155,.16),'Joint')
m.instance(g.mesh('ground'),'ground',scene.collection)
shots={
'fan':((14.33,-15.86,3.44),(23,-14.65,3.15),45),
'three':((13.28,-23.32,4.0),(25.12,-14.69,3.36),55),
'aft':((37.19,-21.03,4.38),(27.23,-14.73,3.37),58),
'outer':((23.16,-36.92,4.36),(33.7,-25.55,4.61),52),
'profile':((25.57,-32.0,3.91),(27.51,-14.67,3.61),46),
'cone':((17.02,-15.35,3.41),(23.73,-14.65,3.18),65),
'nose':((.18,-5.41,1.61),(4.97,0,1.49),49),
'wing':((28.52,-12.05,1.94),(33.48,-6.228,1.83),45),
'body':((40.87,-9.6,1.83),(36.84,-2.632,1.2),49),
'wheel':((30.78,-9.42,.97),(32.728,-6.903,.64),52),
'gear':((46.1,-13.7,2.82),(35.2,0,1.6),32),
'cutaway':((24.10,-25.90,6.11),(26.42,-14.73,3.06),44),
'lights':((18.56,-7.95,4.24),(21.07,-5.75,4.45),71),
'rigid':((27.59,-4.23,1.28),(33.39,-6.22,1.72),39),
'side':((36.61,-14.33,1.04),(36.55,-4.5,1.58),40),
'nosefront':((-1.4,-1.62,1.21),(4.86,0,1.49),46),
'pair':((11.3,-32.44,2.15),(27.68,-19.8,3.5),30),
'starboard':((15.51,22.58,2.19),(24.83,14.7,3.35),51),
'detail':((22.93,17.33,2.65),(23.426,16.53,2.64),62),
'pylon':((32.78,-21,6.83),(28.57,-14.87,4.93),51),
}
for name in os.getenv('SHOTS','three,fan,aft,outer,profile').split(','):
    p,c,lens=shots[name];c=V(c)
    for o in scene.objects:
        if o.type=='MESH' and o.name!='ground':
            o.hide_render= (name=='cutaway' and (('Nacelle' in o.users_collection[0].name or 'Pylon' in o.users_collection[0].name) or 'Bypass duct' in o.name or 'Core fairing' in o.name or 'Rear bearing' in o.name or 'containment' in o.name or 'Accessory drive' in o.name or not o.name.startswith('E2 '))) or (name=='body' and o.name.startswith('WLG'))
    aim(camera,p,c);cam.lens=lens
    aim(key,c+V((-5,-4,6)),c);aim(fill,c+V((-4,4,1)),c);aim(back,c+V((4,2,5)),c)
    if name in ('body','wheel','rigid','wing','side','gear'):
        aim(key,c+V((-1.6,-5,-.35)),c)
        aim(fill,c+V((-3,2,-.33)),c)
        aim(back,c+V((4,3.5,-.42)),c)
        key.data.energy=510;fill.data.energy=250;back.data.energy=460
    else:
        key.data.energy=1650;fill.data.energy=740;back.data.energy=2150
    scene.render.filepath=str(target/(os.getenv('PREFIX','')+name+'.png'));bpy.ops.render.render(write_still=True)
