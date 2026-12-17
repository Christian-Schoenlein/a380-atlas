"""Parked aircraft with open service panels. All original assemblies are linked.
Only a cut panel, its opening, or an added linkage needs a separate mesh.
"""
import bpy,json,importlib,os,re
from pathlib import Path
from math import *
from mathutils import Vector
import studio,rig,anatomy,edition,cowls
from studio import collection

CTL='A380   |   Workshop'
BUS='A380   |   Workshop links'
PERIOD=192
KEYS='Workshop / channels'
TITLES={
    'gear_service':'Gear inspection',
    'apu_service':'Tail compartment',
    'nose_service':'Radome and antenna',
    'cowls':'Engine access',
}
def controls(s):
    col=collection('48   Controls',s.collection)
    col.color_tag='COLOR_03'
    def add(name):
        ob=bpy.data.objects.new(name,None)
        ob.empty_display_size=.19
        ob.location=(1.833,0,4.52)
        col.objects.link(ob)
        return ob
    control=add(CTL);links=add(BUS);links.hide_select=True
    control.empty_display_type='ARROWS'
    links.empty_display_size=.02
    return control,links

def variable(d,key,target,prop):
    v=d.variables.new()
    v.type='SINGLE_PROP';v.name=key
    v.targets[0].id=target;v.targets[0].data_path='["'+prop+'"]'

def property_on(o,prop,desc,value=1.):
    o[prop]=float(value)
    o.id_properties_ui(prop).update(min=0.,max=1.,step=1.,precision=3,description=desc,default=float(value))

def panel(controller,links,prop,msg):
    # Remap each slider once. Complex mechanisms still use the same short
    # native expressions that were exercised in the individual pose tests.
    assert prop not in controller,prop
    property_on(controller,prop,msg)
    links[prop]=1.
    curve=links.driver_add('["'+prop+'"]')
    curve.keyframe_points.clear()
    d=curve.driver;d.type='SCRIPTED'
    variable(d,'a',controller,prop)
    variable(d,'k',controller,'Play')
    d.expression=f'a*(1-k)+k*(.5+.5*cos((frame-1)*{tau/PERIOD:.15f}))'
    assert d.is_simple_expression
def make_drive(links):
    def drive(obj,key,index,prop,expr):
        assert prop in links,prop
        curve=obj.driver_add(key) if index is None else obj.driver_add(key,index)
        curve.keyframe_points.clear()
        d=curve.driver;d.type='SCRIPTED';variable(d,'u',links,prop)
        d.expression=expr
        assert d.expression==expr and d.is_simple_expression,(key,index,d.expression,expr)
        return curve
    return drive

def powerplants(scene,root,source,drive):
    # The long cores have a re-profiled fixed duct ahead of the aft doors.
    # Their original source IDs are stored on the replacement shells.
    use={o.get('Refit',key):o for key,o in source.items() if cowls.replace(o.get('Refit',key))}
    assert len(use)==22,len(use)
    assert sum('Refit'in o for o in use.values())==4
    cowls.build(use,root,drive)
    return {o.name:None for o in use.values()}

def choose_systems(names):
    for name in names:
        if name=='cowls':
            props=[]
            cowls.install(lambda k,lo,hi,msg:props.append((k,msg)))
            yield name,props,powerplants
        else:
            module=importlib.import_module(name)
            yield name,module.PROPS,module.build

def retain(parent,base,obsolete):
    """Replace the affected branches while keeping the other collections shared."""
    if not any(o in obsolete for o in base.all_objects):
        parent.children.link(base)
        return
    new=collection('48 · '+base.name,parent)
    new.color_tag=base.color_tag
    new.hide_viewport=base.hide_viewport;new.hide_render=base.hide_render
    for o in base.objects:
        if o not in obsolete:new.objects.link(o)
    for c in base.children:retain(new,c,obsolete)
    if not new.objects and not new.children:bpy.data.collections.remove(new)

def lenses(active):
    yield ('Open airframe',(-72,-107,17.42),(34.717,0,9.795),50,.15,'all')
    yield ('Four open nacelles',(-68,-8.,5.46),(35.2,0,8.94),42,.17,'all')
    if 'nose_service'in active:
        yield ('Radome',(-6.25,-6.7,5.94),(-.32,1.08,4.98),42,.28,'nose_service')
        yield ('Weather array',(-5.6,-.13,4.96),(1.2,0,5.018),32,.23,'nose_service')
        yield ('Antenna drive',(-.46,-2.36,5.8),(.904,0,4.772),41,.34,'nose_service')
        yield ('Attachment sockets',(.30,-1.551,5.20),(1.266,-1.304,5.207),67,.35,'nose_service')
    if 'cowls'in active:
        yield ('Trent 970 access',(15.19,-21.24,2.528),(24.342,-14.664,3.55),31.5,.31,'cowls')
        yield ('Fan case',(24.642,-21.962,1.34),(24.129,-15.908,3.328),38,.46,'cowls')
        yield ('Accessory gearbox',(22.772,-18.561,.986),(24.75,-15.069,1.904),49,.62,'cowls')
        yield ('Inboard reverser',(36.117,-16.213,2.671),(26.606,-14.69,3.371),36,.31,'cowls')
        yield ('Outboard exhaust',(44.18,-29.378,2.564),(34.702,-25.672,4.621),36.6,.35,'cowls')
        yield ('Starboard pair',(10.18,30.064,3.54),(28.402,19.96,4.66),32,.27,'cowls')
    if 'gear_service'in active:
        yield ('Nose wheel bay',(-.32,-3.11,.98),(3.48,0,2.437),33,.42,'gear_service')
        yield ('Forward well',(1.62,-.51,1.336),(3.51,.02,3.54),28,.57,'gear_service')
        yield ('Wing gear doors',(27.497,.29,.514),(32.807,3.04,1.391),30,1.15,'gear_service')
        yield ('Wing gear bay',(31.397,4.196,.663),(32.921,2.732,1.706),28,1.67,'gear_service')
        yield ('Main bays',(44.217,4.958,.86),(38.19,2.607,1.322),34,1.17,'gear_service')
        yield ('Body gear bay',(40.977,2.575,.363),(38.72,2.613,2.215),29,2.08,'gear_service')
    if 'apu_service'in active:
        yield ('Tail doors',(66.18,-4.76,3.54),(66.931,-.26,6.45),35,.75,'apu_service')
        yield ('Under the tail',(66.17,-.747,2.964),(66.915,-.071,7.44),29,.75,'apu_service')
        yield ('PW980',(67.81,-.175,4.52),(66.76,-.04,7.77),29,.75,'apu_service')
        yield ('APU intake',(63.914,1.968,10.00),(65.726,.729,9.341),47,.62,'apu_service')
        yield ('Door structure',(66.443,-.748,5.297),(67.089,1.008,6.575),21,.94,'apu_service')
        yield ('Panel 315BL',(67.011,-2.36,4.083),(68.,-.741,7.329),51,.55,'apu_service')

def frame_views(s,active,manual=False):
    layout=anatomy.Install(s)
    folder=layout.col('Views')
    outline=None
    for i,(name,eye,aim,lens,ev,system) in enumerate(lenses(active)):
        cam=rig.camera(folder,f'48.{i+1:02} • '+name,eye,aim,lens)
        cam['focus']=list(aim);cam['exposure']=ev;cam['System']=system
        if system=='all':
            if outline is None:outline=layout.silhouette()
            layout.frame(cam,outline,.052)
        if not i:s.camera=cam
        f=i*PERIOD+1
        s.timeline_markers.new(name,frame=f).camera=cam
        s.view_settings.exposure=ev
        s.keyframe_insert(data_path='view_settings.exposure',frame=f)
    s.frame_start=1;s.frame_end=(i+1)*PERIOD
    s.frame_set(1)
    for layer in s.animation_data.action.layers:
        for st in layer.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:key.interpolation='CONSTANT'
    s.frame_set(1)

def build(master,names):
    ctx=bpy.context
    ctx.window.scene=master;master.frame_set(1);ctx.view_layer.update()
    assert master.name.startswith('01 ')
    core={o.name:o for o in master.objects if o.type=='MESH'}
    assert len(core)==4257
    studio.paint()
    s=anatomy.fresh('48   Workshop • Open panels',master,True)
    s.world=master.world;s.render.fps=24
    s.render.filepath='//Renders/48 – '
    s.view_settings.look=master.view_settings.look
    originals=[c for c in master.collection.children if not c.name.startswith('Views')]
    for c in originals:s.collection.children.link(c)
    ctx.window.scene=s
    ctrl,bus=controls(s)
    property_on(ctrl,'Play','Set to zero to control each mechanism by hand.')
    drive=make_drive(bus)
    source=core.copy()
    obsolete=set();systems={};added=[];records={}
    # Blender caches the driver array on first dependency-graph evaluation.
    # Declare all the channels before any builder can request an update.
    modules=list(choose_systems(names))
    for key,props,install in modules:
        assert key in TITLES
        for prop,msg in props:panel(ctrl,bus,prop,msg)
    ctrl.update_tag();bus.update_tag()
    for ix,(key,props,install) in enumerate(modules):
        c=collection('48   '+TITLES[key],s.collection);c.color_tag='COLOR_0'+str(ix+1)
        ctx.view_layer.update()
        repl=install(s,c,source,drive)
        assert set(repl)<=set(source),set(repl)-set(source)
        ob_names=set(c.all_objects.keys())
        for n,o in repl.items():
            previous=source[n]
            if previous!=core[n]:
                for group in list(previous.users_collection):
                    assert any(previous.name in branch.all_objects for branch in added)
                    group.objects.unlink(previous)
            else:obsolete.add(previous)
            if o is None:del source[n]
            else:
                assert o.name in ob_names and o!=previous and o.type=='MESH',(n,o)
                source[n]=o
        added.append(c)
        systems[key]={'title':TITLES[key],'collection':c.name,'props':[p[0]for p in props]}
        records[key]={name:v.name if v else None for name,v in repl.items()}
        print('Inspection',key,len(repl),'old surfaces,',len(c.all_objects),'new pieces',flush=True)
    for c in originals:
        s.collection.children.unlink(c)
        retain(s.collection,c,obsolete)
    for n,o in source.items():
        if o!=core[n]:o['Workshop / replaces']=n
    s[KEYS]=json.dumps(systems,ensure_ascii=False)
    s['Workshop / removed']=json.dumps(sorted(o.name for o in obsolete),ensure_ascii=False)
    s['Workshop / footprint']=json.dumps(records,ensure_ascii=False)
    for group in added:
        for obj in group.all_objects:
            if obj.type=='MESH' and obj.data.users==0:raise ValueError(obj.name)
    s.frame_set(1);ctx.view_layer.update()
    ctrl.select_set(True);ctx.view_layer.objects.active=ctrl
    frame_views(s,names)
    assert set(s.objects).isdisjoint(obsolete)
    assert all(v.name in s.objects for v in source.values())
    print('Inspection complete',len(s.objects),'objects,',len(s.timeline_markers),'cameras,',len(ctrl.keys()),'controls',flush=True)
    return s
