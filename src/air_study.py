"""High-altitude photographic and mechanical studies linked to one airframe."""
import bpy,numpy as np,math,os,re
from pathlib import Path
from studio import collection,area
import rig
from mathutils import Matrix,Vector as V
from section import half

def lightprobe(name):
    file=Path(os.getenv('LIGHTS','build/skies'))/(name+'.hdr')
    if not file.exists():file=Path('build')/(name+'.hdr')
    world=bpy.data.worlds.new('Cruise • '+name.title());world.use_nodes=True
    nt=world.node_tree;bg=nt.nodes.get('Background')
    env=nt.nodes.new("ShaderNodeTexEnvironment")
    env.image=bpy.data.images.load(str(file.resolve()),check_existing=True)
    env.location=(-345,200)
    tx=nt.nodes.new("ShaderNodeTexCoord");tx.location=(-805,200)
    nt.links.new(tx.outputs['Generated'],env.inputs[0])
    nt.links.new(env.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value=.785 if name=='cruise' else 1.035
    return world

def daylight(scene,dusk=False):
    name='Twilight' if dusk else 'Daylight'
    c=collection(name+' • High altitude',scene.collection)
    sun=bpy.data.lights.new(name+' • Sun','SUN')
    sun.energy=2.31 if dusk else 4.23
    sun.angle=.012
    sun.color=(1.,.601,.329) if dusk else (1.,.967,.935)
    ob=bpy.data.objects.new(name+' • Sun',sun);c.objects.link(ob)
    ob.rotation_euler=V((.813,.56,-.082) if dusk else (.56,.642,-.96)).to_track_quat('-Z','Y').to_euler()
    scene.world=lightprobe('twilight' if dusk else 'cruise')
    return c

def silhouette(scene):
    # Actual extremal vertices let all wide views retain the wing fences.
    coords=[]
    for o in scene.objects:
        if o.type!='MESH':continue
        n=o.name
        if not (n.startswith(('E1  01','E4  01','E2  01','E3  01')) or
            any(k in n.lower() for k in ('cut skin','fixed wing','fin •','fence','radome • apex','stabilizer','rudder','elevator','tip light'))):continue
        a=np.empty((len(o.data.vertices),3),'f')
        o.data.vertices.foreach_get('co',a.ravel())
        m=np.asarray(o.matrix_world,dtype='f')
        a=a@m[:3,:3].T+m[:3,3]
        coords.append(a[(a[:,0]<6.)|(a[:,0]>60.)|(np.abs(a[:,1])>32.)|(a[:,2]<2.7)])
    a=np.concatenate(coords)
    assert a[:,1].max()>39.32 and a[:,0].max()>72
    return a

def frame(c,coords,margin):
    m=np.asarray(c.rotation_euler.to_matrix())
    local=(coords-np.array(c.location))@m
    d=-local[:,2:]
    assert d.min()>1
    norm=local[:,:2]/d
    l=norm.min(axis=0);h=norm.max(axis=0)
    w=max(h[0]-l[0],(h[1]-l[1])/.575)
    f=(1-2*margin)/w
    c.data.lens=36*f
    c.data.shift_x=f*(l[0]+h[0])*.5
    c.data.shift_y=f*(l[1]+h[1])*.5
    c['Frame margin']=margin

def place(scene,group,title,j,eye,aim,lens,roll,ev,bounds=None,margin=.062):
    c=rig.camera(group,title,eye,aim,lens,roll=roll)
    c['focus']=list(aim);c['exposure']=ev
    if bounds is not None:frame(c,bounds,margin)
    c.data.display_size=.058
    scene.timeline_markers.new(title,frame=j).camera=c
    if j==1:scene.camera=c
    scene.view_settings.exposure=ev
    scene.keyframe_insert(data_path='view_settings.exposure',frame=j)
    return c

def propulsors(root):
    # Freeze an instant at each display marker. The shutter spans about one
    # vane pitch. In solid mode each of the 96 individually formed blades
    # remains accessible. Disable Motion Blur for a sharp photographic stop.
    col=collection('Cruise • Fan axes',root)
    for i in range(1,5):
        sets=[o for o in root.all_objects if o.name.startswith((f'E{i}  06 ',f'E{i}  07 '))]
        assert len(sets)==2
        holder=bpy.data.objects.new(f'E{i} • Shaft bearing',None)
        holder.matrix_world=sets[0].matrix_world.copy()
        col.objects.link(holder)
        rotor=bpy.data.objects.new(f'E{i} • Rotating hub',None)
        rotor.parent=holder
        col.objects.link(rotor)
        for obj in sets:
            m=obj.matrix_world.copy()
            obj.parent=rotor
            obj.matrix_basis=holder.matrix_world.inverted()@m
        for t in range(-1,32):
            rotor.rotation_euler.x=.547*(t-1)+.279*i
            rotor.keyframe_insert(data_path='rotation_euler',index=0,frame=t)
        for ob in (holder,rotor):ob.empty_display_size=.053
    bpy.context.view_layer.update()

def window(x,s,upper,yaw,down,lens=23):
    z=8.951 if upper else 6.187
    beam=half(x,z)
    gap=.434 if upper else .329
    # Stay just clear of the headrest, with the optical axis crossing the
    # centre of the glazing. The azimuth is a slope in aircraft coordinates.
    return (x-yaw*gap,s*(beam-gap),z+.024),(x+yaw*1.23,s*(beam+1.23),z-down),lens,0

def cruise(scene,mesh,gear,front,coords,dusk=False):
    if dusk:
        for c in (mesh,front,gear):scene.collection.children.link(c)
    rig.configure(scene,60)
    scene.render.resolution_x=2560;scene.render.resolution_y=1472
    scene.render.use_persistent_data=False
    scene.render.use_motion_blur=True
    scene.render.motion_blur_shutter=.491
    scene.view_settings.look='AgX - High Contrast'
    daylight(scene,dusk)
    name='Twilight' if dusk else 'Cruise'
    cameras=collection(name+' • Camera positions',scene.collection)
    ev=.37 if dusk else -.055
    sweeps=[
      ('Sunward',(-54,-104,24),(35,0,9),-1,-.078),
      ('Abeam',(14,-110,10),(36,0,9.25),-1,.028),
      ('Head-on',(-87,0,10),(35,0,7.1),-1,-.103),
      ('Trailing',(118,-79,19),(37,0,9),-1,-.173),
      ('Underwing',(-7,-57,-36),(32,0,6),-1,-.218),
      ('Lower fairing',(28.46,-5.52,-12.66),(35.436,0,1.95),38,-.57),
      ('Fan and pylon',(4.4,-30,3),(25.5,-13.7,4.52),51,.084),
      ('Upper view',(18.7,-74,96),(35,0,8),-1,-.18),
      ('Into the light',(139,53,24),(36,0,9),-1,.126),
      ('Starboard',(-37.1,86,24.5),(35.,0,8),-1,.072),
      ('Registration',(57,-26.44,15.2),(59.615,-1.4,11.63),40,.079),
      ('Quartering',(-36,-55,6.6),(14.,-.23,6.522),58,.105),
      ('Window at 71A',*window(29.1315,-1,False,-.438,.023,29)),
      ('Upper window',*window(26.4899,-1,True,.451,.277,24)),
      ('Flight deck',(4.115,.002,7.249),(2.57,0,6.665),17,0),
      ('Captain',(3.225,-.631,7.15),(2.394,-.46,6.649),17,0),
      ('First at altitude',(12.89,-1.27,9.35),(13.87,-2.12,8.664),24,0),
      ('Business at altitude',(23.84,-.975,9.38),(25.74,-1.295,8.73),24,0),
      ('Aisle at altitude',(27.04,-1.32,6.50),(24.5,-1.65,6.164),27,0),
      ('Wing from the aft cabin',(47.7318,half(47.597,8.951)-.489,8.976),(46.923,half(47.597,8.951)+1.23,8.566),25,0),
      ('Above the clouds',(88.1,108.1,30.18),(36.,0,8),-1,-.22),
      ('Beyond the glass',(26.499,-3.88,8.925),(32.83,-20.71,5.231),21,-.055),
      ('Wingtip',(47.935,-45.88,10.96),(50.72,-39.556,10.07),34,.18),
      ('Four fans',(-61.72,-11.05,1.207),(28.9,-.85,4.432),41,-.162),
      ('Outboard engine',(26.415,-(half(26.4899,8.951)-.489),8.976),(26.864,-(half(26.4899,8.951)+1.23),8.587),23,0),
      ('Number two',(15.21,-15.99,3.54),(23.188,-14.635,3.448),39,.041)]
    for j,(label,eye,aim,lens,roll) in enumerate(sweeps,1):
        brightness=(1.68 if not dusk else 1.97) if 15<=j<=19 else (.625 if not dusk else 1.14) if j in (13,14,20,25) else ev
        place(scene,cameras,f'{name} {j:02} • '+label,j,eye,aim,abs(lens),roll,brightness,
            bounds=coords if lens<0 else None,margin=.072 if j in (8,21) else .056)
    scene.frame_start=1;scene.frame_end=len(sweeps)
    scene.render.filepath='//Flight/'+name+'/'
    scene.frame_set(1)

def inspection(scene,source,world):
    rig.configure(scene,46)
    scene.render.resolution_x=2560;scene.render.resolution_y=1472
    scene.render.use_persistent_data=False
    scene.world=world
    shell=collection('Under the fuselage • Aircraft',scene.collection)
    front=collection('Under the fuselage • Nose recess',scene.collection)
    main=collection('Under the fuselage • Wing and body recesses',scene.collection)
    for o in source.objects:
        if o.type=='EMPTY':
            shell.objects.link(o)
            continue
        if o.type!='MESH':continue
        n=o.name
        if n.startswith('NU • '):
            if 'Door' not in n:front.objects.link(o)
        elif n.startswith(('WU–','BU–')):
            if 'Door •' not in n:main.objects.link(o)
        else:shell.objects.link(o)
    lamps=collection('Under the fuselage • Lighting',scene.collection)
    for x,y,z,p in [(3.67,0,3.41,202),(32.85,-2.61,2.78,385),(38.17,-2.25,2.597,448),
                    (32.85,2.61,2.78,325),(38.17,2.25,2.597,445)]:
        area('Recess wash',(x-.61,y-.068,-1.47),(x,y,z),3.7,p,lamps,(.93,.974,1),2.06)
    cameras=collection('Under the fuselage • Camera positions',scene.collection)
    picks=[
     ('Wing wheels',(32.72,-2.78,-3.64),(33.04,-2.758,2.788),33,1.571),
     ('Body wheels',(37.17,-2.85,-3.46),(38.31,-2.42,2.802),33,-1.573),
     ('Nose recess',(3.35,-.2,-2.62),(3.691,0,3.472),36,-1.571),
     ('Complete main gear',(28.46,-5.52,-12.66),(35.436,0,1.95),38,-.57),
     ('Body leg',(35.92,-3.232,.482),(37.38,-2.477,2.852),24,-1.247),
     ('Radial wheel',(32.053,-2.4,.508),(32.169,-2.65,2.314),22,1.462),
     ('Nose linkage',(3.075,-.651,.638),(4.34,0,3.253),31,-.862)]
    for j,(label,eye,aim,lens,roll) in enumerate(picks,1):
        place(scene,cameras,f'Bays {j:02} • '+label,j,eye,aim,lens,roll,.31)
    scene.frame_start=1;scene.frame_end=len(picks);scene.frame_set(1)
    scene.render.filepath='//Flight/Wheel bays/'

def showcase(s,vehicle,nose,main):
    sky=s.world
    propulsors(vehicle)
    coords=silhouette(s)
    cruise(s,vehicle,main,nose,coords)
    evening=bpy.data.scenes.new('02   Twilight')
    cruise(evening,vehicle,main,nose,coords,True)
    bays=bpy.data.scenes.new('03   Stowed gear')
    inspection(bays,s,sky)
    bpy.context.window.scene=s
    s.frame_set(1);bpy.context.view_layer.update()
    doc=bpy.data.texts.new('00   IN FLIGHT')
    doc.write("""A 3 8 0   /   8 4 1                                D – A I M K
CRUISE AND GEAR RETRACTION STUDIES

Keep this file beside A380-841.blend. Press LEFT or RIGHT over the
viewport to step through adjacent cameras. F12 renders the current view.
The two flight scenes share an airframe. The third leaves off the door
panels to show the parked positions of the retracted main and nose gear.

Scale and coordinates match the apron model. Local copies of the wing,
the pylons and the engines describe a loaded shape. Tip rise in this study
is about 2.25 metres. The number is an artistic choice. Local sections
rotate along a spanwise arc and each powerplant is held rigid.

The wheel assemblies reuse the original hubs and axle spacing, now with
round unloaded tyres. Mechanical attachments, well interiors, clearances,
lighting and turbine rotation illustrate a pose. No gear cycle or aircraft
performance is simulated. Disable Motion Blur for a sharp view of the fan.
Both skies were generated specifically for the model.
""")
    for sc in [s,evening,bays]:
        doc.write('\n'+sc.name+'\n')
        sc['Configuration']='Wheels up, cruise wing, static fittings'
        sc['Source']='//A380-841.blend'
        for marker in sorted(sc.timeline_markers,key=lambda m:m.frame):
            doc.write(f'{marker.frame:02d}   {marker.name.split("•")[-1].strip()}\n')
    return doc
