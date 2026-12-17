"""Run through scripts/blender --python scripts/seats_test.py.
SEAT_SHOTS accepts comma-separated camera names, or none for checks only.
SEAT_BOUNDS=1 writes the layout and checks the conservative liner envelope.
SEAT_WIDTH and SEAT_SAMPLES control the test resolution and Cycles samples.
"""
from pathlib import Path
import sys, os, bpy
from mathutils import Vector
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import seats as s
QA=ROOT/'qa'/'seats'
scene=bpy.context.scene
assert not bpy.data.filepath, "Run this only in the factory startup scene."
originals={o.name:(o,o.data,o.matrix_world.copy()) for o in bpy.data.objects}
shots=os.environ.get('SEAT_SHOTS','front,rear').split(',')
seats=s.build()
for name,(o,data,matrix) in originals.items():
    assert o.name==name and o.data==data and o.matrix_world==matrix
    bpy.data.objects.remove(o,do_unlink=True)
print('Verified factory objects unchanged by seats.build()')
bpy.context.view_layer.update()
if os.environ.get("SEAT_BOUNDS"):
    sys.path.insert(0,str(ROOT/'scripts'))
    import seats_bounds
    seats_bounds.report(seats,QA)
for k in s.CLASSES.values():
    obs=[o for o in seats.values() if o['travel_class']==k]
    ms=set(o.data for o in obs)
    n=[len(m.loop_triangles) for m in ms]
    print(k,len(obs),len(ms),min(n),max(n),flush=True)
for m in set(o.data for o in seats.values()):
    assert not m.validate(verbose=True),m.name
assert all(o.name==key for key,o in seats.items())
for k in ['60A','61D','51A','95A','10A','10C','1A','1D','99G']:
    o=seats[k]
    pts=[o.matrix_world@Vector(p) for p in o.bound_box]
    print(k,[tuple(round(f(i),4) for f in (min,max)) for i in zip(*pts)],flush=True)
scene.render.engine='CYCLES'
scene.cycles.samples=int(os.environ.get('SEAT_SAMPLES','5'))
scene.cycles.use_denoising=True
scene.cycles.max_bounces=4
scene.render.resolution_x=int(os.environ.get('SEAT_WIDTH','960'))
scene.render.resolution_y=int(scene.render.resolution_x*.69)
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.51,.57,.72,1)
scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.5
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
def put(obj,xyz,target):
    obj.location=xyz;obj.rotation_euler=(Vector(target)-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
def link(data):
    ob=bpy.data.objects.new(data.name,data);scene.collection.objects.link(ob)
    return ob
scene.camera=cam=link(bpy.data.cameras.new('Portrait'))
lights=[]
for i in range(3):
    data=bpy.data.lights.new('Softbox','AREA')
    data.shape='DISK'
    light=link(data)
    lights.append(light)
mat=s.finish('Review stage','243048',.86,0,540)
bpy.ops.mesh.primitive_cube_add(size=1)
floor=bpy.context.object;floor.scale=(14,11,.05);floor.data.materials.append(mat)
def render(label,keep,ref,pos,focus,lens):
    for o in seats.values():
        o.hide_render=not keep(o['seat_id'])
        for c in o.children:c.hide_render=o.hide_render
    p=Vector(ref)
    floor.location=p+Vector((0,0,-.025))
    put(cam,p+Vector(pos),p+Vector(focus));cam.data.lens=lens;cam.data.clip_start=.018
    for light,(offset,watts,width,rgb) in zip(lights,[
      ((-1.4,-1.7,2.45),100,1.9,(1,.86,.75)),((.9,1.67,1.84),125,1.55,(.83,.9,1)),((1,-.33,2.68),76,2.7,(1,.98,.92))]):
        put(light,p+Vector(offset),p+Vector((0,0,.58)))
        light.data.size=width;light.data.energy=watts;light.data.color=rgb
    scene.render.filepath=str(QA/(label+os.environ.get('SEAT_SUFFIX','')+'.png'))
    bpy.ops.render.render(write_still=True)
rows=lambda a,b,c:lambda key:a<=int(key[:-1])<=b and key[-1] in c
views={
'Row60':(rows(60,74,'ABCDEFGHJK'),(20.19,-1.32,5.15),(-.98,.036,1.43),(.60,-.82,.856),24),
'Aisle':(rows(60,74,'ABCDEFGHJK'),(26.51,-1.32,5.15),(.53,0,1.35),(-2.01,-.33,1.014),27),
'FirstRows':(rows(1,2,'ADGK'),(13.93,-1.31,7.90),(-1.28,0,1.60),(.573,.405,.741),22),
'FirstWindow':(rows(1,2,'ADGK'),(13.93,-1.31,7.90),(-1.04,.04,1.45),(-.06,-.81,.764),24),
'BusinessRows':(rows(10,20,'ACDGHK'),(25.14,-.975,7.90),(-1.3,0,1.48),(.60,-.32,.83),24),
'Upper':(rows(95,99,'ABCDEFGHJK'),(50.095,-1.31,7.90),(-.76,0,1.47),(.53,-.44,.821),22),
'PremiumRows':(rows(50,57,'ACDEFGHK'),(10.172,-1.5,5.15),(-.67,0,1.51),(.46,-.1,.754),21),
'front':(rows(60,64,'ABCHJKDEFG'),(20.19,-2.365,5.15),(-1.55,.69,1.31),(0,.03,.778),32),
'rear':(rows(60,64,'ABCDEFGHIJKLMNOP'),(23.35,-.515,5.15),(1.38,-.76,1.21),(.17,.05,.830),35),
'close':(rows(60,62,'ABC'),(20.19,-1.858,5.15),(-.89,.23,1.18),(0,0,.935),36),
'monitor':(rows(60,64,'ABCDEG'),(23.35,-.777,5.15),(.93,-.079,1.146),(.27,.015,1.035),42),
'W':(rows(50,55,'AC'),(8.24,-2.17,5.15),(-1.51,.68,1.38),(0,.037,.779),32),
'Wback':(rows(52,56,'DEFG'),(14.096,0,5.15),(1.45,-1.35,1.21),(.25,-.44,.744),35),
'F':(rows(1,2,'ADGK'),(13.93,-2.11,7.90),(-2.01,1.63,1.92),(-.52,0,.71),31),
'Fclose':(rows(1,2,'A'),(13.93,-2.11,7.90),(-1.20,.41,1.29),(.016,-.028,.894),31),
'Fview':(rows(1,2,'ADGK'),(13.93,-2.11,7.90),(.073,.29,1.22),(-1.05,-.095,.77),31),
'C':(rows(10,15,'ACDG'),(25.14,-1.95,7.90),(-1.93,.86,1.65),(-.07,0,.726),31),
'Cback':(rows(10,11,'ACDG'),(26.75,-1.95,7.90),(2.31,.84,1.47),(.36,0,.744),35)
}
if os.environ.get('SEAT_BOUNDS'):
    camlist=[]
    for lab,(_,ref,pos,focus,lens) in views.items():
        co=lambda v:tuple(round(q+e,4) for q,e in zip(ref,v))
        camlist.append(f'{lab:14}   {str(co(pos)):26}   {str(co(focus)):26}   {lens}mm')
    (QA/'cameras.txt').write_text('Cycles 36mm sensor. Eye XYZ, target XYZ, lens. First seven views use aisle or entry positions. Below those are isolated studio views.\n'+'\n'.join(camlist)+'\n')
for label in shots:
    if label in views:render(label,*views[label])
