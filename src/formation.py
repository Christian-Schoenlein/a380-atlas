"""The complete in-flight airframe, mounted on one adjustable pose rig.

One metre per unit in the same aircraft datum as the parked studies.
The scene has its own controllers. Edits here cannot change the workshop,
the illustrated cockpit poses or the dedicated landing gear animation.
"""
from pathlib import Path
import math,re,os,json,time
from collections import Counter
import bpy,numpy as np
from mathutils import Matrix,Vector as V
from studio import collection
from airliner import empty,animate,SPEED
from workshop import variable
import pose,airborne,airflex,air_study,rig

NAME='50   Departure • D-AIMK'
CTL='A380   |   Flight'
DEMO='A380   |   Departure'
VALUES='A380   |   Flight links'
PLAY='Play'
CLOCK='Gear travel'
LOAD='Wing load'
LENGTH=576
OPTIONS={
    CLOCK:(0.,1.,0.,'Wheel and door travel. 0 is down and unloaded. 1 is folded away.'),
    LOAD:(0.,1.,1.,'Flex the wing, its internal structure and the four powerplant mounts together.'),
    'High lift':(0.,1.,0.,'Extend the leading and trailing surfaces and droop the ailerons.'),
    'Ailerons':(-1.,1.,0.,'Roll the six outboard ailerons. Move the captain’s sidestick.'),
    'Elevator':(-1.,1.,0.,'Pitch the four elevator panels. Move the captain’s sidestick.'),
    'Rudder':(-1.,1.,0.,'Deflect the two rudders and both pairs of pedals.'),
    'Spoilers':(0.,1.,0.,'Raise the spoiler panels. Use for inspection of the linkage.'),
    'Thrust':(0.,1.,.72,'Move the four throttle levers in the flight deck.'),
    'Fan turns':(-1000.,1000.,0.,'Rotate all four complete engines, in turns of their LP shafts.'),
}
for j in range(1,5):
    OPTIONS['Fan '+str(j)]=(-1.,1.,0.,'Add a phase offset to the three rotors on engine '+str(j)+'.')

SEQUENCE={
    CLOCK:[(1,0),(32,0),(272,1),(LENGTH,1)],
    LOAD:[(1,.31),(43,.875),(88,.721),(143,.89),(201,.937),(261,.808),
          (287,.92),(327,.864),(387,.972),(420,.936),(477,1.),(545,.943),(LENGTH,1.)],
    'High lift':[(1,.435),(262,.435),(441,0),(LENGTH,0)],
    'Ailerons':[(1,0),(33,.11),(55,-.094),(106,0),(188,-.142),(236,0),(322,.041),
                (401,.0),(442,-.365),(486,-.102),(528,.107),(LENGTH,0)],
    'Elevator':[(1,.323),(57,.135),(115,-.036),(208,.018),(296,.063),(389,-.027),(447,.081),(526,.026),(LENGTH,0)],
    'Rudder':[(1,-.078),(66,.096),(140,.0),(236,-.038),(392,0),(449,-.132),(504,.067),(LENGTH,0)],
    'Thrust':[(1,.875),(202,.875),(315,.637),(441,.71),(LENGTH,.723)],
    'Fan turns':[(1,0),(220,37.44),(332,54.36),(LENGTH,92.)],
}
# Independent initial clocking prevents the four spinners from forming a pattern.
for j,angle in enumerate([.14,.43,.70,.91],1):
    SEQUENCE['Fan '+str(j)]=[(1,angle),(LENGTH,angle+.04*j-1.0*(angle>.8))]

def fcurves(o):
    a=o.animation_data
    if not a or not a.action:return
    for layer in a.action.layers:
        for track in layer.strips:
            group=track.channelbag(a.action_slot)
            if group:yield from group.fcurves

def ease(o):
    for fc in fcurves(o):
        for p in fc.keyframe_points:
            p.interpolation='LINEAR' if fc.data_path=='["Gear travel"]' else 'BEZIER'
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
            if fc.data_path=='["Fan turns"]':
                p.handle_left_type=p.handle_right_type='AUTO'
        fc.update()

def panel(s):
    c=collection('50   Flight controls',s.collection)
    c.color_tag='COLOR_03'
    ctl=empty(c,CTL,(2.51,0,7.88));demo=empty(c,DEMO);mix=empty(c,VALUES)
    ctl.empty_display_type='CIRCLE'
    ctl.empty_display_size=.34
    ctl.show_in_front=True;ctl.hide_select=False
    ctl.lock_location=ctl.lock_rotation=ctl.lock_scale=(True,True,True)
    fields={PLAY:(0.,1.,1.,'Use the 24-second timeline demonstration or switch to independent controls.'),**OPTIONS}
    for k,(lo,hi,value,desc) in fields.items():
        ctl[k]=value
        ctl.id_properties_ui(k).update(min=lo,max=hi,default=value,step=1.,precision=3,description=desc)
        if k=='Fan turns':ctl.id_properties_ui(k).update(soft_min=0.,soft_max=6.)
        if k==PLAY:continue
        demo[k]=value
        mix[k]=value
        animate(mix,'["'+k+'"]',None,'a+(b-a)*t',[('a',ctl,k),('b',demo,k),('t',ctl,PLAY)])
        for frame,v in SEQUENCE.get(k,[]):
            demo[k]=float(v)
            demo.keyframe_insert(data_path='["'+k+'"]',frame=frame,group='Departure')
    ease(demo)
    c.hide_render=False
    return ctl,mix

def motion(bus):
    def drive(ob,key,index,prop,expr):
        args=[]
        if prop:args.append(('u',bus,prop))
        if re.search(r'\bf\b',expr):args.append(('f',bus,LOAD))
        if re.search(r'\bh\b',expr):args.append(('h',bus,'High lift'))
        return animate(ob,key,index,expr,args)
    return drive

def clock(original,new,mix):
    """Retain the actual sampled motion as an editable driver F-curve.

    The F-curve input is the fractional frame on the source undercarriage
    rather than global time. One slider can now be scrubbed in both directions
    at any frame of the flight, independently of other previous scenes.
    """
    count=0
    for fc in fcurves(original):
        c=new.driver_add(fc.data_path,fc.array_index)
        d=c.driver;d.type='SCRIPTED'
        variable(d,'p',mix,CLOCK);d.expression='1+240*p'
        for m in list(c.modifiers):c.modifiers.remove(m)
        points=fc.keyframe_points
        assert points and not fc.modifiers
        c.keyframe_points.clear()
        c.keyframe_points.add(len(points))
        for pt,src in zip(c.keyframe_points,points):
            pt.co=src.co
            pt.interpolation='LINEAR'
        c.update();count+=1
    return count

def gear(scene,base,mix):
    index={}
    body=collection('50   Retracting undercarriage',scene.collection)
    body.color_tag='COLOR_04'
    records=0
    def branch(c,d):
        sub=collection('Flight • '+c.name.replace('43  ',''),d)
        for o in c.objects:
            if o not in index:
                n=o.copy()
                n.name='Flight • '+o.name
                n.animation_data_clear()
                n['Flight gear']=o.name
                index[o]=n
            sub.objects.link(index[o])
        for child in c.children:branch(child,sub)
    for c in base.collection.children:
        if c.name.startswith(('43  Nose','43  Wing','43  Body')):branch(c,body)
    for o,n in index.items():
        if o.parent:
            n.parent=index[o.parent]
            n.matrix_parent_inverse=o.matrix_parent_inverse.copy()
            n.matrix_basis=o.matrix_basis.copy()
        for con in n.constraints:
            for field in ('target','pole_target','space_object'):
                src=getattr(con,field,None)
                if src in index:setattr(con,field,index[src])
        if o.animation_data:
            assert not o.animation_data.drivers
            records+=clock(o,n,mix)
    assert len(index)==395 and records>500,(len(index),records)
    print('Landing gear',len(index),'objects',records,'mapped channels',flush=True)
    return index

def engines(s,master,running,mix,drive):
    root=collection('50   Four complete Trent 970s',s.collection)
    root.color_tag='COLOR_02'
    labels=Counter()
    for j,y in enumerate((-25.7,-14.8,14.8,25.7),1):
        col=collection('50   Engine '+str(j),root)
        bearing=empty(col,'Flight • Mount '+str(j))
        bearing['Flex station']=y
        home=airflex.pivot(drive,bearing,y)
        labels['Mounts']+=1
        ref=running.objects[f'E{j} • Local engine axis'].matrix_world.copy()
        axis=empty(col,'Flight • Engine axis '+str(j))
        axis.parent=bearing
        back=Matrix.Translation(-V(home))
        axis.matrix_basis=back@ref
        shafts={}
        for tag,ratio in SPEED.items():
            shaft=empty(col,'Flight • E'+str(j)+' / '+tag)
            shaft.parent=axis;shaft['Flight shaft']=tag;shaft['Engine']=j
            animate(shaft,'rotation_euler',0,f'(a+b)*({ratio*math.tau:.14f})',
                    [('a',mix,'Fan turns'),('b',mix,'Fan '+str(j))])
            shafts[tag]=shaft
        core=master.collection.children['Detailed • Trent 970 • Engine '+str(j)]
        supports=master.collection.children['Detailed • Pylons']
        parts=[*core.objects,*(o for o in supports.objects if o.name.startswith('E'+str(j)+' '))]
        for o in parts:
            n=o.copy()
            n.name='Flight • '+o.name
            col.objects.link(n)
            n['Engine source']=o.name;n['Powerplant']=j
            spin=o.get('Spool')
            labels[spin or 'Fixed']+=1
            if spin in shafts:
                n.parent=shafts[spin]
                n.matrix_basis=ref.inverted_safe()@o.matrix_world
            else:
                n.parent=bearing
                n.matrix_basis=back@o.matrix_world
    assert sum(labels.values())==954,labels
    print('Engines',labels,flush=True)


def wing(scene,source,moving,drive):
    from studio import paint
    paint()
    import rootfit
    out=collection('50   Flexible wing',scene.collection)
    out.color_tag='COLOR_06'
    work=collection('50   High lift and spoilers',out)
    tabs=collection('50   Airfoils, controls and skin',out)
    structure=collection('50   Wing boxes, tanks and circuits',out)
    counts=Counter()
    def show(n,prop,active):
        expr='u<.0001' if active else 'u>=.0001'
        for field in ('hide_viewport','hide_render'):drive(n,field,None,prop,expr)
        n['Flight switch']=prop;n['Extended']=active
    live=moving.collection.children['05    Extended wing systems']
    names={}
    for o in moving.collection.children['02    Linked aircraft'].all_objects:
        if 'Source object'in o and o.animation_data and o.animation_data.drivers:
            names[o['Source object']]=o
    original=list(source.all_objects)
    extended=list(live.all_objects)
    print('Wing inventory',source.name,len(original),len(extended),flush=True)
    assert len(original)==279 and len(extended)==126
    for o in original:
        tag=o.get('Source object',o.name.removeprefix('Travel • '))
        is_aileron=pose.selection(tag)=='Ailerons'
        skin=tag.startswith(('Starboard','Port','Fixed','Inboard','Outboard'))or tag in names or is_aileron
        parent=tabs if skin else structure
        if 'Source object'not in o and not is_aileron and tag not in names:
            parent.objects.link(o);counts['Roots']+=1
            continue
        n=o.copy()
        n.name='Flight • '+tag
        n['Bent from']=o.name
        n['Panel name']=tag
        parent.objects.link(n)
        twin=names.get(tag)
        if twin:
            show(n,'Spoilers' if 'Spoiler'in tag else 'High lift',False)
            counts['Stowed']+=1
        n.data=o.data.copy()
        n.matrix_world=o.matrix_world.copy()
        airborne.deform(n.data,n.matrix_world,airflex.unbend)
        if tag in ('Port • Inner flap','Starboard • Inner flap'):
            for cuff in rootfit.fixed(n,work):
                show(cuff,'High lift',True)
                counts['Flex keys']+=airflex.keys(cuff,drive,[])
                counts['Bay covers']+=1
        old=[]
        if is_aileron:
            mesh=n.data
            port=airflex.coords(mesh.vertices)@np.array(n.matrix_world)[:3,:3].T+np.array(n.matrix_world)[:3,3]
            side=-1. if np.mean(port[:,1])<0. else 1.
            def control(block,key,index,prop,expr):
                # Apply opposite-signed commands around mirrored axes to
                # lower both trailing edges as high lift extends.
                expr=re.sub(r'\bu\b','(u-('+str(side*.57)+')*h)',expr)
                old.append((block,prop,expr))
                drive(block,key,index,prop,expr)
            pose.sculpt(n,'Ailerons',control,tag)
            if mesh.users==0:bpy.data.meshes.remove(mesh)
            if old:counts['With ailerons']+=1
        counts['Flex keys']+=airflex.keys(n,drive,old)
        counts['Wing members']+=1
    print('Flight wing',dict(counts),flush=True)
    for o in extended:
        assert o.type=='MESH'
        fit='Inner flap extended'in o.name or 'Inboard flap support'in o.name
        if fit:
            n=rootfit.replacement(o,work)
            counts['Fitted to wells']+=1
        else:
            n=o.copy();n.name='Flight • '+o.name
            n['Lift source']=o.name
            n.animation_data_clear()
            work.objects.link(n)
        prop=json.loads(o.animation_data.drivers[0].driver.variables['a'].targets[0].data_path)[0]
        assert prop in ('High lift','Spoilers'),prop
        show(n,prop,True)
        if not fit:
            n.data=o.data.copy()
            n.matrix_world=o.matrix_world.copy()
        old=[]
        keys=n.data.shape_keys
        if keys:
            assert keys!=o.data.shape_keys
            if keys.animation_data:keys.animation_data_clear()
            for block in list(keys.key_blocks)[1:]:
                j,steps=map(int,re.findall(r'\d+',block.name))
                expr=f'max(0,1-abs({steps}*u-{j}))'
                drive(block,'value',None,prop,expr)
                old.append((block,prop,expr))
        counts['Travel keys']+=len(old)
        counts['Flex keys']+=airflex.keys(n,drive,old)
        counts['Extended']+=1
    print('Flight wing with deployed controls',dict(counts),flush=True)
    assert counts['Stowed']==92 and counts['Extended']==126
    assert counts['With ailerons']==14 and counts['Fitted to wells']==counts['Bay covers']==4
    return counts

def fixed(s,air,drive):
    loc=collection('50   Body and empennage',s.collection)
    loc.color_tag='COLOR_05'
    controls=collection('50   Flight deck, rudders and elevators',loc)
    activated=Counter()
    def adjust(o):
        if o.type!='MESH':return None
        name=o.get('Source object',o.name)
        use=pose.selection(name)
        return use if use in {'Rudder','Elevator','Sidestick','Thrust','Pedals','Flap lever','Spoiler lever'} else None
    def branch(c,d):
        if not any(adjust(o) for o in c.all_objects):
            d.children.link(c)
            return
        group=collection('Flight • '+c.name,d)
        for o in c.objects:
            kind=adjust(o)
            if not kind:
                group.objects.link(o)
                continue
            n=o.copy()
            n['Control source']=o.name
            n.name='Flight • '+o.name
            controls.objects.link(n)
            n.matrix_world=o.matrix_world.copy()
            count=pose.sculpt(n,kind,drive,o.get('Source object',o.name))
            if count:activated[kind]+=1
        for child in c.children:branch(child,group)
    for c in air.children:
        if c.name.startswith(('03   Wings','Engines.','Engine accessories.','Cruise • Fan axes')):continue
        branch(c,loc)
    assert not list(air.objects)
    assert set(activated)=={'Rudder','Elevator','Sidestick','Thrust','Pedals','Flap lever','Spoiler lever'},activated
    print('Tail and flight deck',dict(activated),flush=True)
    return activated

# These are successive fixed lenses carried in aircraft coordinates. Their
# rolling horizons reference a common cruise sky, without changing the model.
SHOTS=[
 (1,'Departure',(-38.3,-70.27,-8.33),(30.43,0,6.38),0,-.077,.025),
 (65,'Fan and inboard slats',(6.02,-23.9,2.1),(26.53,-13.1,4.23),37,.005,.23),
 (102,'Nose gear fold',(-2.41,-5.61,-2.05),(4.5,-.05,1.3),35,.061,.41),
 (139,'Wing and body gear',(45.16,-12.58,-5.749),(35.143,-3.711,2.28),31,-.084,.58),
 (176,'Across the centreline',(32.03,-.023,-16.88),(34.843,0,2.59),28,.025,.59),
 (223,'The last wheels',(29.33,-12.31,-6.27),(34.459,-3.71,2.88),35,-.056,.51),
 (265,'Flap carriages',(51.3,-31.74,2.381),(37.279,-16.95,6.06),41,.083,.32),
 (313,'Inboard droop nose',(12.16,-14.963,9.636),(26.312,-9.491,5.58),51,.018,.02),
 (355,'Over the wing',(21.98,-3.671,9.637),(31.86,-21.481,7.77),29,.04,-.01),
 (395,'Control pedestal',(3.29,-.244,6.908),(2.935,0,6.407),39,0.,1.95),
 (429,'Ailerons',(51.54,-37.72,15.78),(42.12,-29.38,8.48),40,.112,.032),
 (459,'Rudders and elevators',(92.53,-19.073,17.13),(65.318,0,14.61),30,.115,-.024),
 (501,'Wing deflection',(-58.913,4.35,5.511),(29.706,0,6.91),0,.074,-.028),
 (535,'En route',(106.565,-73.816,43.014),(34.365,0,8.1),0,.075,-.02)
]

def lenses(s):
    cams=collection('50   Departure lenses',s.collection)
    ctxt=bpy.context
    sight=[]
    for f in (1,70,200,LENGTH):
        s.frame_set(f);ctxt.view_layer.update()
        for o in s.objects:
            if o.type!='MESH' or o.hide_render:continue
            if 'Engine source'in o and o.get('Spool'):continue
            if not (o.get('Bent from') or o.get('Engine source') or o.get('Flight gear')
                or o.get('Lift source') or 'Cut skin'in o.name or 'rudder'in o.name.lower()
                or 'Crane'in o.name or 'Fin'in o.name or 'tail'in o.name.lower()
                or 'elevator'in o.name.lower() or 'tip'in o.name or 'Radome'in o.name):continue
            lo=np.array(o.bound_box)
            mat=np.array(o.matrix_world)
            sight.extend(lo@mat[:3,:3].T+mat[:3,3])
    # Wide lenses include all metric extremities, even with no visible window.
    bounds=np.array([*sight,(0.,0.,5.46),(72.73,0.,10.4),(65.9,0.,24.1)])
    for i,(frame,name,p,q,mm,roll,ev) in enumerate(SHOTS,1):
        cam=air_study.place(s,cams,f'50.{i:02} • '+name,frame,p,q,mm or 42.,roll,ev,
                            None if mm else bounds,.06)
        if not mm:cam['Entire airframe']=True
    for fc in fcurves(s):
        for p in fc.keyframe_points:p.interpolation='CONSTANT'
    s.frame_set(1);ctxt.view_layer.update()

def build(sc):
    ctx=bpy.context
    s=bpy.data.scenes.new(NAME)
    s.use_fake_user=True
    air=sc[43]
    for original in (sc[1],sc[28],sc[42],air):
        ctx.window.scene=original
        original.frame_set(1)
        ctx.view_layer.update()
    s.world=air.world
    ctx.window.scene=s
    rig.configure(s,72)
    s.render.fps=24;s.frame_start=1;s.frame_end=LENGTH
    s.render.resolution_x=2560;s.render.resolution_y=1472
    s.render.filepath='//Renders/50 – '
    s.render.use_persistent_data=False
    s.render.use_motion_blur=True;s.render.motion_blur_shutter=.245
    s.cycles.adaptive_threshold=.012
    s.view_settings.look='AgX - High Contrast'
    s.sync_mode='FRAME_DROP'
    s['Aircraft']='A380-841 / Lufthansa / 509 places'
    s['Study']='Departure, full control linkage, engine installation and elastic wing'
    s['Nominal tip rise (m)']=airborne.LIFT
    s.collection.children.link(next(c for c in air.collection.children if c.name.startswith('Daylight')))
    ctl,bus=panel(s)
    drive=motion(bus)
    s.frame_set(1);ctx.view_layer.update()
    gear(s,air,bus)
    crew=next(c for c in air.collection.children if c.name.startswith('01    Aircraft'))
    fixed(s,crew,drive)
    engines(s,sc[1],sc[42],bus,drive)
    wing(s,next(c for c in crew.children if c.name.startswith('03   Wings')),sc[28],drive)
    ctx.view_layer.update()
    lenses(s)
    ctx.view_layer.objects.active=ctl
    ctl.select_set(True)
    s.frame_set(1);ctx.view_layer.update()
    count=Counter(o.type for o in s.objects)
    tri=sum(len(o.data.loops)-2*len(o.data.polygons) for o in s.objects if o.type=='MESH' and not o.hide_render)
    print('Airborne',dict(count),tri,'visible triangles',flush=True)
    assert sum('seat_id'in o for o in s.objects)==509
    return s
