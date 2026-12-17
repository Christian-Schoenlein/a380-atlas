"""Build the small, editable optical-section companion to the full 50 scenes.

No booleans are applied to the aircraft. Moving the near and far clipping
planes of an orthographic camera makes a slab. The removable neutral board at
the far boundary catches light in rooms that have been sliced open.
"""
import bpy,sys,os,json,math
from pathlib import Path
import numpy as np
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import rig,studio
from skin import lpos
index=json.loads((root/'assets/station_stops.json').read_text())
slices=index['stations']
original=Path(os.getenv('MASTER','output/A380.blend')).resolve()
companion=Path(os.getenv('COMPANION','output/A380 Sections.blend')).resolve()
ctx=bpy.context
bpy.ops.wm.read_factory_settings(use_empty=True)
s=ctx.scene
s.name='Transverse study    /    A380-841'
rig.configure(s,48)
s.cycles.adaptive_threshold=.015
s.render.film_transparent=True
s.render.image_settings.color_mode='RGBA'
s.view_settings.exposure=.20
s.render.filepath='//Station views/'
s.render.fps=12
s.render.resolution_x=2400;s.render.resolution_y=1920
s.frame_start=1;s.frame_end=len(slices)
with bpy.data.libraries.load(str(original),link=True) as (available,linked):
    linked.scenes=[q for q in available.scenes if q.startswith('01 ')]
primary,=linked.scenes
groups=[c for c in primary.collection.children if not c.name.startswith(('Studio','Views'))]
for c in groups:s.collection.children.link(c)
s.world=primary.world
bpy.data.scenes.remove(primary)
ctx.view_layer.update()
objects=[o for o in s.objects if o.type=='MESH']
triangles=sum(len(o.data.loops)-2*len(o.data.polygons) for o in objects)
assert(len(objects),triangles)==(4250,index['triangles'])
assert all(o.library for o in objects)
assert len({o['seat_id'] for o in objects if 'seat_id' in o})==509
print('Aircraft',len(groups),'collections',len(objects),'placements',triangles,'triangles',flush=True)
sheet=bpy.data.texts.new('00    READ ME')
sheet.write("""A380    /    TRANSVERSE STUDY

Keep A380 Sections.blend beside A380.blend. This file links the same aircraft.
The camera faces aft. The model's port side is on the right of the page.

Use the left and right arrow keys on the timeline to step through 267 stops.
Use F12 to render. Numpad 0 returns to the camera. The list below gives
distances aft of the nose in metres. FR numbers identify model frames.
Entries for seats use the centre of each assembly's local coordinate system.

The selected object A380   |   Section carries the controls in Object Properties
under Custom Properties. Set Timeline to 0 for a free position, then adjust
Station (m) and Depth (m). Width (m), Height (m) and Offset (m) frame the view.
With the default 5:4 output, set Width to 84 and Height to 12 for a wide scan.

The front plane is the sampled position. You see the next 2.30 m of the aircraft
by default. The separate neutral backing and studio lights belong to the display.
Set Backing to 0 to see through the slice. The camera clips the view optically.
Source meshes stay intact. The stations and equipment are visual reconstructions.

Number      X (m)     Body frame or seat reference
""")
work=bpy.data.collections.new('00    Section controls and camera')
s.collection.children.link(work)
def empty(name):
    ob=bpy.data.objects.new(name,None)
    ob.empty_display_size=.19
    work.objects.link(ob)
    return ob
ctl=empty('A380   |   Section')
ctl.empty_display_type='SPHERE'
ctl.location=(0,0,6.51)
def property_(key,default,lo,hi,hint):
    ctl[key]=float(default)
    ctl.id_properties_ui(key).update(min=float(lo),max=float(hi),soft_min=float(lo),soft_max=float(hi),
                                      description=hint,default=float(default),precision=3)
property_('Timeline',1,0,1,'1 follows the numbered stops. Set to 0 to use Station (m).')
property_('Station (m)',24.064,0,72.73,'Distance aft of the nose in metres. Set Timeline to 0 to use this value.')
property_('Depth (m)',index['depth'],.012,20.,'Thickness of the displayed slab, measured aft.')
property_('Width (m)',15.4,.065,90.,'Horizontal field width in metres.')
property_('Height (m)',5.76,-.8,25.,'Height of the centre of the frame above the apron.')
property_('Offset (m)',0,-40.,40.,'Distance to the right in the front elevation. Positive is port.')
property_('Backing',1,0,1,'The neutral photographic background inside the clipped fuselage.')
track=empty('Distance from the nose')
stop=empty('Front section plane')
peak=0;labels=[]
for j,row in enumerate(slices,1):
    index_m=row['mm']*.001
    if row['mm']==24064:peak=j
    track['Distance']=index_m
    track.keyframe_insert(data_path='["Distance"]',frame=j)
    label='FR '+row['frame'] if 'frame'in row else ' '.join(row.get('seats',[]))
    name=label if label else f'{index_m:.3f} m'
    if 'frame'in row or j in (1,len(slices)):s.timeline_markers.new(name,frame=j)
    sheet.write(f'{j:03}        {index_m:6.3f}     {label}\n')
    labels.append(label)
assert peak and len(slices)==267
action=track.animation_data.action
for layer in action.layers:
    for strip in layer.strips:
        for bag in strip.channelbags:
            for a in bag.fcurves:
                for k in a.keyframe_points:k.interpolation='LINEAR'
def link(o,channel,i,expr,**refs):
    curve=o.driver_add(channel)if i<0 else o.driver_add(channel,i)
    driver=curve.driver
    for name,value in refs.items():
        var=driver.variables.new()
        var.name=name;var.type='SINGLE_PROP'
        source,path=(ctl,'["'+value+'"]') if isinstance(value,str)else value
        var.targets[0].id=source
        var.targets[0].data_path=path
    driver.expression=expr
    assert driver.is_simple_expression,(channel,expr)
link(stop,'location',0,'p*b+(1-p)*a',a='Station (m)',p='Timeline',b=(track,'["Distance"]'))
lens=rig.camera(work,'Transverse lens',(-10,0,5.76),(1,0,5.76),w=15.4)
lens.parent=stop
lens.data.sensor_fit='HORIZONTAL';lens.data.clip_start=10.;lens.data.clip_end=12.3
link(lens.data,'clip_end',-1,'10+d',d='Depth (m)')
link(lens.data,'ortho_scale',-1,'w',w='Width (m)')
link(lens,'location',1,'-y',y='Offset (m)')
link(lens,'location',2,'z',z='Height (m)')
s.camera=lens
lights=bpy.data.collections.new('Studio • Travelling light table')
s.collection.children.link(lights)
for k in range(-3,4):
    p=(.006,12.*k,5.91)
    o=rig.area('Section light %+.2d'%k,p,(1,12.*k,5.91),12.,557.,lights,(1.,.982,.959),rect=12.)
    o.parent=stop
    o.data.spread=1.56
    o.data.specular_factor=.23
tail=rig.area('Fin light',(.006,0.,18.),(1,0.,18.),12.,548.,lights,(.986,.994,1.),rect=12.)
tail.data.spread=1.56;tail.data.specular_factor=.23
tail.parent=stop
def rim(x):
    return [(0.,y,z)for sign in [1,-1] for a in np.linspace(-math.pi/2,math.pi/2,150,endpoint=False)
            for _,y,z in [lpos(max(.06,x),a*sign,sign,.027)]]
mesh=bpy.data.meshes.new('Neutral board • matched outline')
mesh.from_pydata(rim(0),[],[list(reversed(range(300)))])
mesh.materials.append(studio.mat('Section • Neutral backdrop','657487',.79,.038))
board=bpy.data.objects.new('Display backing • removable',mesh)
lights.objects.link(board);board.parent=stop
board.shape_key_add(name='Basis',from_mix=False)
keys=mesh.shape_keys
keys.use_relative=False
for j in range(1,283):
    b=board.shape_key_add(name=f'X {j*.25:.2f} m',from_mix=False)
    assert abs(b.frame-10*j)<.02,(b.frame,j)
    b.interpolation='KEY_LINEAR'
    b.data.foreach_set('co',np.asarray(rim(j*.25),dtype='f').ravel())
x=(stop,'location[0]')
link(board,'location',0,'max(.008,d-.021)',d='Depth (m)')
link(keys,'eval_time',-1,'40*(x+max(.008,d-.021))',d='Depth (m)',x=x)
for attr in ['hide_viewport','hide_render']:
    link(board,attr,-1,'hide<.5 or x+d>70.35',hide='Backing',x=x,d='Depth (m)')
s['Slab']='A camera study using the original model and a removable photographic backing'
s['Aircraft']='//'+original.name
s['Units']='Metres from the nose, looking aft'
s['Timeline index']='Text Editor > 00    READ ME'
s.frame_set(peak)
ctx.view_layer.update()
assert abs(stop.location.x-24.064)<.00001
assert abs(lens.matrix_world.translation.x-14.064)<.00001
for screen in bpy.data.screens:
    for area in screen.areas:
        a=area.spaces.active
        if area.type=='TEXT_EDITOR':
            a.text=sheet;a.show_line_numbers=False
        if area.type=='PROPERTIES':a.context='OBJECT'
        if area.type!='VIEW_3D':continue
        a.shading.type='SOLID';a.shading.color_type='MATERIAL';a.shading.light='STUDIO'
        a.shading.studio_light='paint.sl';a.shading.show_cavity=True;a.shading.cavity_type='BOTH'
        a.shading.show_object_outline=False
        a.overlay.show_overlays=False
        a.clip_start=.009;a.clip_end=1600
        a.camera=s.camera;a.use_local_camera=False
        a.region_3d.view_perspective='CAMERA'
        a.region_3d.view_camera_zoom=7.
        a.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
        a.region_3d.view_location=(24.064,0.,5.76)
ctl.select_set(True);ctx.view_layer.objects.active=ctl
assert len(bpy.data.libraries)==1
for lib in bpy.data.libraries:lib.filepath='//'+os.path.relpath(original,companion.parent)
companion.parent.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.save_as_mainfile(filepath=str(companion),relative_remap=False,compress=True)
print('Saved linked section camera',companion,companion.stat().st_size,'bytes',flush=True)
