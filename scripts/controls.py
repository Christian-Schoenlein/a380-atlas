"""Make a lightweight, natively driven companion linked to the aircraft.
No text block or handler executes when the resulting file is opened.
"""
from pathlib import Path
import bpy,sys,os,json,re,math
from mathutils import Vector,Matrix
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import studio,rig,pose,lift_cycle,kinematics,cowls,cabin_motion,lieflat,onboard
from studio import collection,paint
from collections import Counter
original=(root/os.getenv('ORIGINAL','output/A380-841.blend')).resolve()
output=original.parent/os.getenv('RIG_FILE','Aircraft controls.blend')
catalogue=json.loads((root/os.getenv('CATALOGUE','build/catalogue.json')).read_text())
items=catalogue['items']
main=catalogue['scenes']['01']
names={items[i]['path'][0] for i in main['items']}
names.update(['Studio • Sun & sky','Studio • Apron','Main • Cabin lighting','Upper • Cabin lighting'])
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='A380 • Controls'
s.frame_start=1;s.frame_end=1320
s.render.fps=24
s.render.filepath='//Motion/'
s.render.use_persistent_data=True
rig.configure(s,48)
s.render.resolution_x=1920;s.render.resolution_y=1104
with bpy.data.libraries.load(str(original),link=True) as (available,linked):
    assert names.issubset(set(available.collections)),names-set(available.collections)
    linked.collections=sorted(names)
    linked.worlds=['Studio • High cloud']
s.world=linked.worlds[0]
# Resolve the stored matrices of linked sources before reading joint axes.
for c in linked.collections:s.collection.children.link(c)
bpy.context.view_layer.update()
source={o.name:o for c in linked.collections for o in c.all_objects}
paint()
folders=collection('01    Motion controls')
aircraft=collection('02    Linked aircraft')
joints=collection('03    Kinematic joints')
pivots=collection('04    Articulated supports')
lift=collection('05    Extended wing systems')
cameras=collection('06    Camera positions')
for j,c in enumerate([folders,aircraft,joints,pivots,lift,cameras]):c.color_tag='COLOR_0'+str([2,5,4,8,6,3][j])

def empty(n,c=folders,kind='PLAIN_AXES',size=.019):
    obj=bpy.data.objects.new(n,None)
    c.objects.link(obj)
    obj.empty_display_type=kind;obj.empty_display_size=size
    return obj

master=empty('A380   |   Controls',folders,'CIRCLE',.79)
master.location=(0,0,5.48)
master.show_in_front=True
master.lock_location=(True,True,True)
master.lock_rotation=(True,True,True)
master.lock_scale=(True,True,True)
demo=empty('A380   |   Demonstration')
demo.hide_select=True
params={}
keys=sorted({o['leaf_id'] for o in source.values() if 'leaf_id' in o})
assert len(keys)==19
def prop(k,lo,hi,msg,default=0.,play=True):
    master[k]=float(default)
    master.id_properties_ui(k).update(min=float(lo),max=float(hi),soft_min=float(lo),soft_max=float(hi),step=1.,precision=2,description=msg,default=float(default))
    params[k]=(float(lo),float(hi))
    if play:demo[k]=float(default)
prop('Play example',0,1,'1 follows the example on the time line. At frame 1 all parts are under manual control.',1.,False)
prop('Passenger doors',0,1,'Open all 16 entry doors. Each can also be opened individually.')
prop('Freight doors',0,1,'Open both pallet doors and fold the smaller rear hatch inward.')
prop('Fan turns',-1000,1000,'Common angle of all four spinners in turns. One turn is 360 degrees.')
master.id_properties_ui('Fan turns').update(soft_min=0.,soft_max=4.,precision=3)
prop('High lift',0,1,'Extend the high-lift surfaces and swing down the rear fairings.')
prop('Spoilers',0,1,'Raise the sixteen ground spoilers and move the cockpit lever.')
prop('Ailerons',-1,1,'Roll input. Deflect the six ailerons and the captain’s sidestick.')
prop('Elevator',-1,1,'Pitch input. Move the four elevator panels and the captain’s sidestick.')
prop('Rudder',-1,1,'Yaw input. Deflect both rudders and the pedal pairs.')
prop('Steering',-1,1,'Turn the nose wheels and both cockpit tillers.')
prop('Thrust',0,1,'Move all four thrust levers forward together.')
for i in range(1,5):prop('Fan '+str(i),-1,1,'Individual fan angle in turns, viewed along the local shaft.')
cowls.install(prop)
cabin_motion.install(prop)
lieflat.install(prop)
prop('Cabin service',0,1,'Bring out the Economy and Premium trays, then set the tables at six places. The First table clears for the sleep position.')
for key in sorted(keys,key=lambda k:('MUC'.index(k[0]),k[1:])):
    msg='Fold the bulk hatch inwards.' if key=='C3' else 'Open the freight door.' if key[0]=='C' else 'Open one '+('main' if key[0]=='M' else 'upper')+' deck door.'
    prop(key,0,1,msg)
def clip(k,expr):
    a,b=params[k]
    return expr if 'Fan' in k else 'max('+str(a)+',min('+str(b)+','+expr+'))'
def drive(block,key,index,prop,expr):
    """Blender's simple expression subset only. No driver namespace callbacks."""
    d=(block.driver_add(key) if index is None else block.driver_add(key,index)).driver
    d.type='SCRIPTED'
    def add(short,target,field):
        v=d.variables.new();v.name=short;v.type='SINGLE_PROP'
        v.targets[0].id=target;v.targets[0].data_path='["'+field+'"]'
    add('a',master,prop);add('b',demo,prop);add('k',master,'Play example')
    q='a+b*k'
    family='Passenger doors' if prop[0] in 'MU' and prop in keys else 'Freight doors' if prop in keys else 'Fan turns' if prop.startswith('Fan ') and prop!='Fan turns' else ''
    if family:
        add('c',master,family);add('e',demo,family)
        q+='+c+e*k'
    if prop in ('Economy trays','Premium trays'):
        add('h',master,'Cabin service');add('t',demo,'Cabin service')
        q='max('+q+',1.04*(h+t*k))'
    d.expression=re.sub(r'\bu\b','('+clip(prop,q)+')',expr)
    assert d.is_simple_expression,(prop,d.expression)
    return d

def visibility(ob,prop,active):
    fn='u<0.0001' if active else 'u>=0.0001'
    for k in ('hide_render','hide_viewport'):drive(ob,k,None,prop,fn)

def attach(ob,parent):
    ob.parent=parent
    ob.matrix_parent_inverse=parent.matrix_world.inverted_safe()

def extend(channel):
    d,a,b=channel
    return f'{d:.10f}*min(1.0,max(0.0,(u-{a:.8f})/{b-a:.8f}))'
handles={}
for key in keys:
    info=kinematics.leaf(key)
    handle=empty('Lift • '+key,joints)
    handle.location=info['pivot']
    handle.matrix_world=Matrix.Translation(handle.location)
    handle['Joint']=key
    for i,channel in enumerate(info['travel']):
        if channel[0]==0:continue
        axis=info['axis'] if i==3 else i
        fn=extend(channel)
        if i!=3:fn=str(info['pivot'][i])+'+'+fn
        drive(handle,'rotation_euler' if i==3 else 'location',axis,key,fn)
    handles[key]=handle
fans={}
for i in range(1,5):
    handle=empty('Shaft • E'+str(i),joints,'SINGLE_ARROW',.11)
    blade=next(o for n,o in source.items() if n.startswith('E'+str(i)+'  06 '))
    # Set orientation on a parent so spinning about X cannot disturb the cant.
    axle=empty('Engine axis • E'+str(i),joints)
    axle.matrix_world=blade.matrix_world.copy()
    handle.parent=axle
    drive(handle,'rotation_euler',0,'Fan '+str(i),'u*6.28318530718')
    fans[i]=handle
bpy.context.view_layer.update()
for i,o in fans.items():
    assert o.matrix_world.translation.length>10.
clean={items[i]['name'] for i in set(main['items'])-set(catalogue['scenes']['22']['items'])}
assert len(clean)==92
count=Counter()
locals_by_name={}

def copy_tree(parent,c):
    col=collection(c.name,parent)
    col.color_tag=c.color_tag
    col.hide_render=c.hide_render
    col.hide_viewport=c.hide_viewport
    for src in c.objects:
        n=src.name
        if cowls.replace(n) or cabin_motion.replace(n) or lieflat.replace(n) or 'pose_delta' in src:continue
        kind=pose.selection(n)
        leaf=src.get('leaf_id')
        fan=re.match(r'E([1234])  0[67]  ',n)
        if kind or leaf or fan or n in clean:
            o=src.copy()
            o.name=n
            locals_by_name[n]=o
            o['Source object']=n
            col.objects.link(o)
            if leaf:
                attach(o,handles[leaf]);count['leaves']+=1
            if fan:
                attach(o,fans[int(fan.group(1))]);count['fans']+=1
            if n in clean:
                visibility(o,'Spoilers' if 'Spoiler' in n else 'High lift',False)
                count['stowed']+=1
            if kind:
                count[kind]+=pose.sculpt(o,kind,drive)
        else:
            col.objects.link(src)
    for child in c.children:copy_tree(col,child)
for c in linked.collections:copy_tree(aircraft,c)
cowls.build(source,collection('07    Engine panels'),drive)
cabin=collection('08    Cabin mechanisms')
cabin_motion.build(source,cabin,joints,drive)
lieflat.build(source,collection('Upper • Sleep positions',cabin),drive)
service=onboard.build(source,collection('Cabin service',cabin))
for grade,objects in service.items():
    for o in objects:
        o['Service set']=grade
        for name in ('hide_render','hide_viewport'):
            d=drive(o,name,None,'Cabin service','u<0.985')
            if grade=='First':
                for short,target in [('j',master),('l',demo)]:
                    v=d.variables.new();v.name=short;v.type='SINGLE_PROP'
                    v.targets[0].id=target;v.targets[0].data_path='["First beds"]'
                d.expression='('+d.expression+') or (j+k*l>0.0001)'
                assert d.is_simple_expression
warm=studio.area('Locker • Aisle bounce',(28.699,-1.682,7.208),(28.699,-2.433,7.186),.88,1.9,cabin,(1.,.912,.809),.232)
drive(warm.data,'energy',None,'Main bins','2.3*u')
warm2=studio.area('Window • Dining bounce',(12.188,-1.57,6.672),(11.786,-2.24,5.91),.71,1.,cabin,(1.,.956,.917),.32)
drive(warm2.data,'energy',None,'Premium trays','1.75*u')
for c in linked.collections:s.collection.children.unlink(c)
bpy.context.view_layer.update()
print('Rig:',dict(count),flush=True)
assert count['fans']==8 and count['leaves']==38 and count['stowed']==92
if not os.getenv('SKIP_LINKS'):
    import doorarms
    doorarms.build(pivots,handles,drive,visibility)
if not os.getenv('SKIP_LIFT'):
    extra=lift_cycle.bake(source,lift,drive,visibility,int(os.getenv('STATIONS','7')))
    assert len(extra)==126


hatch_light=studio.area('Baggage transfer light',(51.213,3.825,2.053),(51.08,.857,4.114),1.41,94,pivots,(1.,.945,.879),.819)
drive(hatch_light.data,'energy',None,'C3','94*u')

# The motion plays on a separate ID so editing the selected controller never
# overwrites a keyframe. All controls are neutral at the initial frame.
def sequence(k,pairs):
    values=dict(pairs)
    values.setdefault(1,0.)
    for f,v in sorted(values.items()):
        demo[k]=float(v)
        demo.keyframe_insert(data_path='["'+k+'"]',frame=f,group='Demonstration')
for key,start in [('M1L',37),('M2L',43),('U1L',49)]:
    sequence(key,[(start,0),(start+38,1),(102,1),(145,0)])
sequence('Freight doors',[(75,0),(120,1),(132,1),(158,0)])
sequence('Steering',[(155,0),(184,.87),(216,-.39),(239,0)])
sequence('Thrust',[(202,0),(239,.79),(269,.79),(330,.255),(440,.255),(514,0)])
sequence('Fan turns',[(215,0),(240,.297),(289,6.35),(396,23.),(477,27.18),(510,27.42)])
sequence('Ailerons',[(286,0),(306,-.92),(339,1),(360,0)])
sequence('Elevator',[(315,0),(338,.7),(358,-.62),(389,.89),(408,0)])
sequence('Rudder',[(336,0),(353,-.48),(384,1),(408,0)])
sequence('High lift',[(388,0),(449,1),(485,1),(523,0)])
sequence('Spoilers',[(436,0),(466,1),(482,1),(508,0)])
for i in range(1,5):
    offset=(8,0,5,12)[i-1]
    sequence(cowls.control(i,False),[(527+offset,0),(572+offset,1),(668+offset,1),(710+offset,0)])
    sequence(cowls.control(i,True),[(593+offset,0),(642+offset,1),(673+offset,1),(711+offset,0)])
for deck in ('Main','Upper'):
    sequence(deck+' bins',[(747,0),(779,1),(791,1),(821,0)])
    sequence(deck+' shades',[(861,0),(886,1),(894,1),(918,0)])
sequence('Economy trays',[(806,0),(839,1),(865,1),(884,0)])
sequence('Premium trays',[(918,0),(965,1),(1031,1),(1073,0)])
sequence('Cabin service',[(970,0),(1006,1),(1149,1),(1185,0)])
sequence('First beds',[(1152,0),(1204,1),(1233,1),(1294,0)])
sequence('Business beds',[(1231,0),(1290,1),(1320,1)])
shots=[
  (1,'At rest',(-31.66,-88.676,31.43),(34,0,8.17),45,.15,.062,.025),
  (35,'Main deck entry',(8.437,-8.634,6.486),(5.933,-2.636,6.273),42,.19,0,0),
  (84,'Cargo canopy',(7.48,10.288,2.77),(11.64,3.795,4.492),35,.53,0,0),
  (128,'Bulk hold',(52.28,5.544,1.678),(51.083,1.833,3.542),54,.88,0,0),
  (157,'Nose gear',(.18,-5.41,1.61),(4.97,0,1.49),39,.31,0,0),
  (204,'Thrust levers',(3.29,-.244,6.908),(2.935,0,6.407),39,1.74,0,0),
  (244,'Fan',(14.33,-15.86,3.44),(23,-14.65,3.15),41,.17,0,0),
  (289,'Captain input',(3.255,-.55,7.018),(2.923,-1.12,6.462),28,1.74,0,0),
  (316,'Ailerons',(54.841,-34.288,11.603),(45.31,-29.876,7.368),29,.18,0,0),
  (353,'Tail surfaces',(92.123,-25.499,20.264),(65.267,-.81,14.412),29.5,.19,0,0),
  (393,'Leading edge',(23.18,-19.633,4.34),(32.215,-21.5,6.17),33,.16,0,0),
  (423,'Flap track',(58.451,-8.71,7.559),(38.71,-17.245,4.267),35.2,.22,0,0),
  (449,'Ground spoilers',(53.812,-32.945,15.919),(38.492,-15.733,5.978),38.5,.15,0,0),
  (487,'Retract',(79.821,-56.782,22.154),(36.925,-.624,6.807),30.1,.16,.051,0),
  (529,'Fan cowls',(16.402,-19.041,2.154),(24.342,-14.664,3.55),31.5,.31,0,0),
  (577,'Accessory case',(24.03,-18.369,1.04),(24.942,-16.22,2.835),30,.23,0,0),
  (600,'Reverser cowls',(36.117,-16.213,2.671),(26.606,-14.69,3.371),36,.31,0,0),
  (641,'Exhaust cowls',(44.18,-29.378,2.564),(34.702,-25.672,4.621),36.6,.35,0,0),
  (671,'Close panels',(17.625,-27.366,2.947),(25.232,-14.726,3.747),47,.28,0,0),
  (720,'On stand',(-31.66,-88.676,31.43),(34,0,8.17),45,.15,.062,.025),
  (745,'Overhead lockers',(28.54,-1.302,6.922),(28.696,-2.371,7.221),20,1.95,0,0),
  (804,'Economy table',(28.82,-2.748,6.315),(28.502,-2.859,5.964),15.8,1.89,0,0),
  (858,'Window blinds',(28.763,-2.591,6.33),(28.469,-3.427,6.178),25.5,1.74,0,0),
  (916,'Premium table',(11.673,-1.556,6.425),(11.915,-2.143,5.885),20.9,1.88,0,0),
  (1009,'Economy service',*onboard.CAMERAS['Economy'],1.91,0,0),
  (1058,'Premium service',*onboard.CAMERAS['Premium'],1.86,0,0),
  (1103,'First service',*onboard.CAMERAS['First'],1.78,0,0),
  (1150,'First sleep position',(12.737,-1.022,9.504),(13.568,-2.085,8.647),21.1,1.74,0,0),
  (1230,'Business sleep position',(26.012,-1.197,9.570),(26.462,-1.896,8.512),18.5,1.74,0,0)]
for j,(frame,title,eye,aim,lens,light,dx,shift) in enumerate(shots):
    c=rig.camera(cameras,'Motion • '+title,eye,aim,lens,dx=dx,shift=shift)
    c.data.display_size=.04
    c['focus']=list(aim)
    c['exposure']=light
    m=s.timeline_markers.new(title,frame=frame);m.camera=c
    end=shots[j+1][0]-1 if j<len(shots)-1 else s.frame_end
    s.view_settings.exposure=light
    for t in (frame,end):s.keyframe_insert(data_path="view_settings.exposure",frame=t)
    if frame==1:s.camera=c
s.frame_set(1)
s['How to use']='Frame 1 for manual poses. Select A380 | Controls. Press N, expand Custom Properties under Item. Space plays the showcase.'
s['Controls']=len(params)
s['Aircraft']='//'+original.name
s['Coupling']='Demonstration travel only. No flight physics, auto-trim or real systems logic.'
s.sync_mode='NONE'
book=bpy.data.texts.new('00    MOVING THE AIRCRAFT')
book.write("""A 3 8 0   /   8 4 1                                D – A I M K
ARTICULATED MODEL                                  24 fps

Keep this file beside A380-841.blend. Source geometry, materials and
the light environment are linked. The original model stays unchanged.

MANUAL   With the controller selected, press N and open the Item tab,
then Custom Properties. Use frame 1. All inputs are initially neutral.
You can also turn Play example to zero at any time.

Passenger doors and Freight doors are master sliders. M1L, U1R and
the other individual codes can be moved separately. C1 and C2 are the
large freight doors. C3 folds into the rear baggage compartment.
Fan turns changes all four fans in revolutions. Fan 1 to 4 add a local
angle to each. Fractional values allow precise angles.
E1 to E4 each have two pairs of access panels. Fan doors rise forward
of the aft cowls. Only the two inboard engines have reverser cascades.

The high-lift controls move the leading edge, flaps, covers and support
links. The spoilers have their own input. Roll and pitch move the pilot
sidestick. Rudder moves the pedals. Steering drives the tillers and
front axle. Thrust levers move independently of the fan angles.

CABIN   You can raise both banks of overhead lockers and lower the
window shades separately on either deck. The Economy control turns
the latch and lowers the table at seatbacks with a following place.
Premium opens the armrest and unfolds the two leaves of each table.

The Cabin service control extends both types of table and adds six
place settings. First service clears as the chair reclines. The two
sleep controls move the bolsters and leg rests. At the end of travel
a duvet or pad is laid out. These illustrative poses compress the beds
to fit the model's fixed partitions, especially in rows 10 and 21.

EXAMPLE   Space plays the motion with automatic camera cuts. Select a
marker or change the frame number for a particular shot. Numpad 0 exits
the camera for free orbit. F12 renders a frame in Cycles.
The example uses shape keys, local drivers and constraints. No add-on
or permission to execute a script is needed.

This is a visual demonstration. The parked aircraft stays still. The
travel, timing, linkages and paired cockpit inputs are illustrative,
not simulated control laws or calibrated operating limits.

""")
for frame,title,*_ in shots:book.write(f'{frame:3}     {title}'+chr(10))
bpy.context.view_layer.objects.active=master
master.select_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        a=area.spaces.active
        if area.type=='TEXT_EDITOR':
            a.text=book;a.show_line_numbers=False
        if area.type=='PROPERTIES':
            a.context='OBJECT'
        if area.type!='VIEW_3D':continue
        a.shading.type='SOLID';a.shading.color_type='MATERIAL';a.shading.light='STUDIO'
        a.shading.studio_light='paint.sl';a.shading.show_cavity=True;a.shading.cavity_type='BOTH'
        a.shading.show_object_outline=False
        a.overlay.show_overlays=False
        a.clip_start=.009;a.clip_end=1600
        a.camera=s.camera;a.use_local_camera=False
        a.region_3d.view_perspective='CAMERA'
        a.region_3d.view_camera_zoom=14.
        a.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion()
        a.region_3d.view_location=(35,0,8)
        a.region_3d.view_distance=64
        a.show_region_ui=True
bpy.context.view_layer.update()
assert len(bpy.data.libraries)==1
for lib in bpy.data.libraries:lib.filepath='//'+original.name
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(output),relative_remap=False,compress=True)
print('SAVED',output,len(params),'controls',len(s.objects),'objects',output.stat().st_size,'bytes',flush=True)
