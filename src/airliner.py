"""One airframe carrying the fitted engine cores, articulated access panels,
flight controls and working cabins. Reuse shared meshes, copy moving frames.
"""
from pathlib import Path
import math, json, os, re, bpy
from mathutils import Matrix
import anatomy,workshop,panel_limits
from studio import collection

MAIN='A380   |   Controls'
DEMO='A380   |   Demonstration'
EXTRA='A380   |   Airframe'
BRIDGE='A380   |   Airframe links'
EXAMPLE='A380   |   Airframe demonstration'
TRAVEL='Play example'
SPEED={'LP':1.,'IP':5/3,'HP':-7/3}
RATE={'IP':'IP speed','HP':'HP speed'}
LENGTH=1800

def empty(c,name,location=(0,0,0)):
    o=bpy.data.objects.new(name,None)
    c.objects.link(o)
    o.empty_display_size=.02;o.hide_select=True
    o.location=location
    return o

def animate(o,path,idx,expr,sources):
    fc=o.driver_add(path) if idx is None else o.driver_add(path,idx)
    fc.keyframe_points.clear()
    d=fc.driver
    d.type='SCRIPTED'
    for tag,obj,key in sources:workshop.variable(d,tag,obj,key)
    d.expression=expr
    assert expr==d.expression and d.is_simple_expression
    return d

def controllers(scene,a,w):
    c=collection('49   Additional controls',scene.collection)
    c.color_tag='COLOR_03'
    controls=a.objects[MAIN];demo=a.objects[DEMO]
    new=empty(c,EXTRA,(1.27,0,4.817))
    new.empty_display_type='CIRCLE'
    new.hide_select=False;new.empty_display_size=.30
    new.lock_location=new.lock_rotation=new.lock_scale=(True,True,True)
    other=empty(c,EXAMPLE);mix=empty(c,BRIDGE)
    def prop(name,value,lo,hi,msg):
        new[name]=float(value)
        new.id_properties_ui(name).update(min=lo,max=hi,step=1.,precision=3,description=msg,default=float(value))
    scene['Panel clearances']=json.dumps(panel_limits.LIMITS)
    for k in w.objects[workshop.BUS].keys():
        if k in controls:
            l,r=controls,demo
        else:
            description=w.objects[workshop.CTL].id_properties_ui(k).as_dict()['description']
            prop(k,0.,0.,1.,description)
            other[k]=0.;l,r=new,other
        mix[k]=0.
        sources=[('a',l,k),('b',r,k),('k',controls,TRAVEL)]
        if k in panel_limits.LIMITS:
            sources.extend([('c',controls,'High lift'),('d',demo,'High lift')])
        animate(mix,'["'+k+'"]',None,'min('+panel_limits.expression(k)+',max(0,a+b*k))',sources)
    for tag,control in RATE.items():
        prop(control,1.,0.,2.,'Scale '+tag+' rotation relative to fan turns. Use zero to adjust by hand.')
        for j in range(1,5):
            name=tag+' '+str(j)
            prop(name,0.,-1000.,1000.,'Additional turns on the '+tag+' shaft of engine '+str(j)+'.')
            new.id_properties_ui(name).update(soft_min=-1.,soft_max=1.)
    assert len(new.keys())==18
    sequences={
        'Radome':[(1321,0),(1393,1),(1732,1),(1793,0)],
        'Weather antenna':[(1382,0),(1426,.25),(1490,.75),(1510,1)],
        'Weather tilt':[(1382,0),(1430,.25),(1484,.75),(1510,1)],
        'Nose gear doors':[(1468,0),(1527,1),(1735,1),(1795,0)],
        'Wing gear doors':[(1512,0),(1573,1),(1726,1),(1786,0)],
        'Body gear doors':[(1549,0),(1610,1),(1723,1),(1783,0)],
        'APU doors':[(1608,0),(1660,1),(1735,1),(1795,0)],
        'APU intake':[(1656,0),(1700,1),(1738,1),(1780,0)]}
    assert set(other.keys())==sequences.keys()
    for k,row in sequences.items():
        for f,v in [(1,0.),*row]:
            other[k]=float(v)
            other.keyframe_insert(data_path='["'+k+'"]',frame=f,group='Additional panels')
    for layer in other.animation_data.action.layers:
        for st in layer.strips:
            for ch in st.channelbags:
                for fc in ch.fcurves:
                    for p in fc.keyframe_points:
                        p.interpolation='BEZIER'
                        p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
    return mix,new

def replace_in_drivers(owner,old,new):
    if not owner or not owner.animation_data:return
    for f in owner.animation_data.drivers:
        for v in f.driver.variables:
            for t in v.targets:
                if t.id==old:t.id=new

def copy_panels(s,w,mix):
    # Reuse the local mesh of each cover. Duplicate object-level poses so
    # the independent 8-second study can still be controlled in scene 48.
    initial=w.objects[workshop.BUS];link={}
    def branch(c,dest,code):
        q=collection('49 · '+c.name.removeprefix('48   '),dest)
        q.color_tag=c.color_tag
        q.hide_render=c.hide_render;q.hide_viewport=c.hide_viewport
        for o in c.objects:
            assert o not in link,o.name
            a=o.copy()
            a.name='Rig • '+o.name
            a['Source / 48']=o.name
            a['Rig system']=code
            if a.type=='LIGHT':
                a.data=o.data.copy()
                replace_in_drivers(a.data,initial,mix)
            else:assert a.type in ('MESH','EMPTY'),(a.name,a.type)
            replace_in_drivers(a,initial,mix)
            q.objects.link(a)
            link[o]=a
        for sub in c.children:branch(sub,q,code)
    systems=json.loads(w[workshop.KEYS])
    for key,entry in systems.items():branch(bpy.data.collections[entry['collection']],s.collection,key)
    for o,a in link.items():
        if o.parent:
            # Blender resets the parent inverse when the parent ID changes.
            # The imported hinge geometry uses the original world-space datum.
            a.parent=link[o.parent]
            a.matrix_parent_inverse=o.matrix_parent_inverse.copy()
        for con in a.constraints:
            for field in ('target','pole_target','space_object'):
                if hasattr(con,field) and getattr(con,field) in link:setattr(con,field,link[getattr(con,field)])
        if a.animation_data:
            for fc in a.animation_data.drivers:
                for v in fc.driver.variables:
                    for t in v.targets:
                        if t.id in link:t.id=link[t.id]
    return link

def engines(s,a,b,w,new):
    # The original LP drive is coincident with the fitted axis of all
    # three spools. New IP and HP frames stay in the same local datum.
    act=a.objects[MAIN];demo=a.objects[DEMO]
    extra=collection('49   Four complete Trent 970s',s.collection)
    extra.color_tag='COLOR_04'
    nmesh=0
    for j in range(1,5):
        c=collection('49   Powerplant '+str(j),extra)
        fan=a.objects['Shaft • E'+str(j)]
        axis=fan.parent
        pins={'LP':fan}
        for tag,k in RATE.items():
            rod=empty(c,'Rig • E'+str(j)+' / '+tag)
            rod.parent=axis;rod['Rig axis']=tag;rod['Engine']=j
            field='Fan '+str(j)
            expr='((a+c+(b+d)*k)*f*'+str(SPEED[tag])+'+t)*'+str(math.tau)
            animate(rod,'rotation_euler',0,expr,[('a',act,'Fan turns'),('b',demo,'Fan turns'),
                ('c',act,field),('d',demo,field),('k',act,TRAVEL),('f',new,k),('t',new,tag+' '+str(j))])
            pins[tag]=rod
        shells=b.collection.children['Detailed • Trent 970 • Engine '+str(j)]
        middle=b.collection.children['Detailed • Pylons']
        source=[*shells.objects,*(o for o in middle.objects if o.name.startswith('E'+str(j)+' '))]
        for o in source:
            if o.name not in w.objects:continue
            if o.get('Spool') in pins:
                fixed=o.copy()
                fixed.name='Rig • '+o.name
                fixed.parent=pins[o['Spool']]
                fixed.matrix_parent_inverse=Matrix.Identity(4)
                fixed.matrix_basis=axis.matrix_world.inverted_safe()@o.matrix_world
                fixed['Source / 01']=o.name
            else:fixed=o
            c.objects.link(fixed)
            nmesh+=1
    return nmesh


def retain(c,root,drop):
    if not any(o in drop for o in c.all_objects):
        root.children.link(c)
        return
    child=collection('49 · '+c.name,root)
    child.color_tag=c.color_tag
    child.hide_viewport=c.hide_viewport
    child.hide_render=c.hide_render
    for o in c.objects:
        if o not in drop:child.objects.link(o)
    for branch in c.children:retain(branch,child,drop)
    if not child.objects and not child.children:bpy.data.collections.remove(child)

def lenses(s,a,w,park):
    views=collection('49   Camera positions',s.collection)
    service={m.name:m.camera for m in w.timeline_markers}
    entries=[]
    for m in sorted(a.timeline_markers,key=lambda m:m.frame):
        cam=m.camera
        if m.frame==1:
            cam=park.camera.copy();cam.name='Rig • At rest'
            cam['exposure']=park.view_settings.exposure
        entries.append((m.frame,m.name,cam))
    tour=[(1321,'Radome'),(1397,'Weather array'),(1440,'Antenna drive'),
          (1483,'Nose wheel bay'),(1531,'Wing gear doors'),(1572,'Main bays'),
          (1615,'Tail doors'),(1650,'Under the tail'),(1682,'APU intake'),
          (1718,'Open airframe')]
    for f,k in tour:entries.append((f,k,service[k]))
    for f,k,cam in entries:
        if cam.name not in views.objects:views.objects.link(cam)
        s.timeline_markers.new(k,frame=f).camera=cam
        if f==1:s.camera=cam
        s.view_settings.exposure=cam.get('exposure',.15)
        s.keyframe_insert(data_path='view_settings.exposure',frame=f)
    for layer in s.animation_data.action.layers:
        for st in layer.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:key.interpolation='CONSTANT'
    s.frame_set(1)

def build(sc):
    ctx=bpy.context
    park,a,w=sc[1],sc[28],sc[48]
    for view in (park,w,a):
        ctx.window.scene=view;view.frame_set(1);ctx.view_layer.update()
    old=set(json.loads(w['Workshop / removed']))
    # Remove the compact engines including their original 28 covers, but
    # retain the four independently driven shaft frames in the joints layer.
    panels=next(c for c in a.collection.children if c.name.startswith('07    Engine panels'))
    retired=set(panels.all_objects)
    roots=tuple('E'+str(j)+'  'for j in range(1,5))
    old_engine={o for o in a.objects if o.type=='MESH' and o.name.startswith(roots)}
    retired|=old_engine
    remap={k for k in old if not k.startswith(('E1 ','E2 ','E3 ','E4 '))}
    assert remap<=set(a.objects.keys()),('Missing removed objects',remap-set(a.objects.keys()))
    retired.update(a.objects[n]for n in remap)
    assert all(not o.animation_data for o in (a.objects[n]for n in remap))
    assert not any('seat_id' in o for o in retired)
    # A shallow branch copy retains original controllers, armatures, shape
    # keys and materials without any dependency on a linked external file.
    s=anatomy.fresh('49   Complete rig • D-AIMK',park,True)
    s.world=a.world;s.view_settings.look=a.view_settings.look
    s.frame_start=1;s.frame_end=LENGTH;s.render.fps=24
    s.render.resolution_x=1920;s.render.resolution_y=1104
    s.render.filepath='//Renders/49 – '
    s.render.use_persistent_data=False
    for c in a.collection.children:
        if c==panels or c.name.startswith('06    Camera positions'):continue
        retain(c,s.collection,retired)
    ctx.window.scene=s
    ctx.view_layer.update()
    links,additional=controllers(s,a,w)
    n=engines(s,a,park,w,additional)
    assembly=copy_panels(s,w,links)
    lenses(s,a,w,park)
    s.frame_set(1);ctx.view_layer.update()
    master=s.objects[MAIN];master.select_set(True);ctx.view_layer.objects.active=master
    s['Control banks']=json.dumps([MAIN,EXTRA])
    s['Control count']=len(master.keys())+len(additional.keys())
    # The outer lips, mounts and other stationary components shared by both
    # engine variants return through the full-detail branch, once apiece.
    shared=retired.intersection(s.objects)
    assert shared<=old_engine and all(not o.animation_data and o.name in w.objects and o.name in park.objects for o in shared),[o.name for o in shared if o not in old_engine or o.animation_data or o.name not in w.objects or o.name not in park.objects][:10]
    print('Retained stationary engine shells',len(shared),flush=True)
    retired-=shared
    s['Retired 28']=json.dumps(sorted(o.name for o in retired if o.type=='MESH'),ensure_ascii=False)
    s['Workshop sources']=len(assembly)
    s['How to use']='Frame 1 for manual poses. Use Controls and Airframe. Both are in Custom Properties in the Item tab.'
    assert not retired.intersection(s.objects)
    assert set(o for o in w.objects if o.type=='MESH' and o in assembly)=={o for o in assembly if o.type=='MESH'}
    assert len({o['seat_id']for o in s.objects if 'seat_id' in o})==509
    assert len({o['leaf_id']for o in s.objects if 'leaf_id' in o})==19
    assert len(s.timeline_markers)==39
    count=sum(o.type=='MESH'for o in s.objects)
    expected=sum(o.type=='MESH' and o not in retired for o in a.objects)+n-len(shared)+sum(o.type=='MESH'for o in assembly)
    assert count==expected,(count,expected)
    print('Complete rig',s['Control count'],'controls,',len(retired),'retired,',len(old_engine),'original engine parts,',
          n,'detailed engine pieces,',len(assembly),'maintenance components,',count,'meshes,',len(s.objects),'objects',flush=True)
    return s
