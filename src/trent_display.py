"""Four model views for the full-depth Trent cutaway, using one set of meshes."""
from math import pi,tau
import bpy
import sys
import json
from pathlib import Path
from studio import area,ASSET,collection
import trent,exhibition,rig,edition
from trent import STATIC,LP,IP,HP,SHORT
SPEED={LP:3, IP:5, HP:-7}
LEVEL={LP:1.04,IP:-.704,HP:-1.961}
LENGTH=192
CTL='A380   |   Trent 970'
GUIDE='06   TRENT 970'
TITLES={37:'Running cutaway',38:'Axial section',39:'Engine cases',40:'Three rotors'}
# The frame itinerary runs from the inlet to the exhaust in both open views.
views={
37:[
    ('Open engine',(-1.78,-10.07,2.39),(3.00,0,-.116),51),
    ('Fan disc and splitter',(-1.802,-4.95,1.30),(1.749,0,-.06),37),
    ('Eight compressor stages',(1.561,-2.729,.784),(2.866,0,.131),61),
    ('Compressor discharge',(3.055,-1.47,.473),(3.798,0,.183),62),
    ('Opposite rotation',(4.272,-1.88,.568),(4.826,0,.098),55),
    ('Five turbine stages',(6.448,-2.93,1.209),(5.289,0,0),37),
    ('Tail bearing carrier',(8.991,-3.381,1.551),(5.316,0,-.065),41)
],
38:[
    ('Centreline',(3.434,-10,-.103),(3.434,0,-.103),52,6.89),
    ('Fan hub',(.785,-3.167,.597),(1.599,0,.086),52),
    ('IP load path',(2.69,-3.29,.061),(2.69,0,.061),52,2.36),
    ('Roller race',(1.873,-.489,.186),(2.142,0,.121),52),
    ('Spool location',(3.54,-.715,.167),(3.281,0,.115),51),
    ('Three concentric shafts',(4.01,-1.546,-.219),(3.522,0,.002),48),
    ('High pressure rotor',(3.671,-1.878,.273),(3.671,0,.273),52,1.043),
    ('Flame tube',(4.112,-1.342,.624),(4.306,.076,.326),53),
    ('Injector ring',(4.369,-.555,.476),(4.103,.079,.337),60),
    ('Turbine discs',(4.776,-2.165,.083),(4.776,0,.083),52,1.793),
    ('Exhaust frame',(5.533,-2.938,.876),(5.619,0,.012),37),
    ('Drive shaft',(1.769,-3.316,-.97),(2.841,0,-1.146),46)
],
39:[
    ('Casework',(-1.755,-10.69,2.429),(3.032,0,-.108),52),
    ('Exhaust flange',(8.316,-5.736,1.498),(4.312,0,0),52),
    ('Bypass and struts',(5.487,-4.711,1.8),(2.094,0,.077),34),
    ('Variable vanes',(2.754,-1.192,-.825),(2.547,-.512,-.368),29),
    ('Fuel manifolds',(3.753,-1.608,.782),(4.269,-.334,.156),48),
    ('Service units',(1.531,-3.498,-2.699),(2.207,-.265,-1.677),52)
],
40:[
    ('Three shafts',(-1.91,-12.1,1.03),(3.036,0,.063),44),
    ('Low pressure',(-1.96,-8.746,2.023),(3.133,0,1.10),48),
    ('Intermediate pressure',(1.663,-5.963,-.358),(3.548,0,-.739),57),
    ('High pressure',(2.144,-4.195,-1.703),(4.09,0,-1.963),63),
    ('Counter-rotation',(7.806,-4.636,.187),(5.151,0,-.032),24)
]}

def globe():
    w=bpy.data.worlds.new('Trent • Light field')
    w.use_nodes=True
    nt=w.node_tree
    sky=nt.nodes.new("ShaderNodeTexEnvironment")
    sky.image=bpy.data.images.load(str(ASSET/'afternoon.hdr'),check_existing=True)
    nt.links.new(sky.outputs[0],nt.nodes['Background'].inputs[0])
    sky.location=(-293,141)
    finished=exhibition.stage_world(w,'Trent • Dark studio',(.025,.037,.057),.531)
    bpy.data.worlds.remove(w)
    return finished

def boxes():
    c=bpy.data.collections.new('970 • Reflection cards')
    area('Silverbox • Fore',(-1.73,-3.636,2.823),(1.643,0,0),2.65,356,c,(1,.958,.896),1.69)
    area('Silverbox • Top',(3.3,-1.63,3.985),(3.19,0,0),6.31,548,c,(1,.975,.959),1.13)
    area('Silverbox • Below',(3.38,-2.78,-2.828),(3.288,0,-.06),5.83,371,c,(.756,.861,1),.815)
    area('Silverbox • Lip',(3.172,2.909,2.682),(3.321,0,.08),5.869,565,c,(.776,.905,1),1.341)
    area('Silverbox • Flange',(8.264,-1.482,1.723),(4.789,0,0),2.12,269,c,(1,.879,.716),1.391)
    area('Silverbox • Strip',(3.282,-4.48,.583),(3.44,0,0),8.06,234,c,(.884,.939,1),.415)
    return c

def control():
    tools=bpy.data.collections.new('970 • Manual rotation')
    tools.color_tag='COLOR_03'
    ob=bpy.data.objects.new(CTL,None)
    tools.objects.link(ob)
    ob.empty_display_size=.142
    ob.location=(.382,0,0)
    def prop(name,v,lo,hi,title):
        ob[name]=float(v)
        ob.id_properties_ui(name).update(min=lo,max=hi,soft_min=lo,soft_max=hi,step=1.,precision=3,description=title,default=float(v))
    prop('Play',1,0.,1.,'Timeline speed. Set to zero for manual control only.')
    for q in SPEED:
        key=SHORT[q]
        prop(key+' angle',0,-360.,360.,q+' assembly, degrees in its normal direction of rotation')
        prop(key+' speed',1,0.,3.,q+' assembly, playback multiplier')
    return tools,ob

def pivot(c,holder,index,q,x):
    tag=SHORT[q]
    ob=bpy.data.objects.new(f'970.{index}  {tag} • '+q+' rotor',None)
    ob.empty_display_type='ARROWS'
    ob.empty_display_size=.199
    ob.location.z=x
    c.objects.link(ob)
    f=ob.driver_add('rotation_euler',0)
    d=f.driver;d.type='SCRIPTED'
    for k,key in [('run','Play'),('a',tag+' angle'),('rate',tag+' speed')]:
        v=d.variables.new();v.type='SINGLE_PROP';v.name=k
        v.targets[0].id=holder
        v.targets[0].data_path='["'+key+'"]'
    # Phase is continuous. Trigonometric reduction is left to Blender.
    d.expression=f'a*{pi/180*(1 if SPEED[q]>0 else -1):.12g}+run*rate*(frame-1)*{tau*SPEED[q]/LENGTH:.12g}'
    ob['RPM sign']=1 if SPEED[q]>0 else -1
    ob['Spool']=tag
    return ob

def create_scene(k,w,lights,tools,holder,blank=None):
    s=blank or bpy.data.scenes.new('Trent 970')
    s.name=f'{k}   Trent 970 • '+TITLES[k]
    s.use_fake_user=True
    s.world=w
    s.collection.children.link(lights)
    s['Datum']='Metres from the installation inlet, X aft, shaft at Y=Z=0'
    s['Study']=TITLES[k]
    s['Aircraft model']='A380-841 / Trent 970'
    rig.configure(s,64)
    s.cycles.adaptive_threshold=.015
    s.render.resolution_x=2560;s.render.resolution_y=1472
    s.render.filepath=f'//Renders/{k} – '
    s.render.use_persistent_data=False
    moves=k in (37,40)
    s.render.fps=24 if moves else 1
    s.frame_start=1
    s.frame_end=len(views[k])*(LENGTH if moves else 1)
    if moves:
        s.collection.children.link(tools)
        layer=s.view_layers[0]
        layer.objects.active=holder
        holder.select_set(True,view_layer=layer)
    s.view_settings.exposure=-.08
    return s

def assembly(s,k,parts,holder):
    groups={}
    top=collection(f'97.{k}  '+TITLES[k],s.collection)
    top.color_tag='COLOR_04'
    parents={}
    if k in (37,40):
        controls=collection(f'{k}   Driven shafts',top)
        parents={q:pivot(controls,holder,k,q,LEVEL[q] if k==40 else 0) for q in SPEED}
    def add(p,side):
        if p.group not in groups:
            c=collection(f'{k}   '+p.group,top);c.color_tag='COLOR_04'
            groups[p.group]=c
        # Include the hand before the part name so long labels stay unique.
        n=f'{k} {"L" if side else "R" if p.half else " "}   '+p.name
        ob=bpy.data.objects.new(n,p.mesh)
        groups[p.group].objects.link(ob)
        ob['Piece']=p.name
        ob['Assembly']=p.group
        ob['Layer']=p.layer
        ob['Spool']=SHORT[p.spool]
        ob['Half']=('Near' if side else 'Far') if p.half else 'Single'
        if p.count:ob['Count per ring']=p.count
        ob.rotation_euler.x=pi if side else 0
        if k==39 and side and p.name.startswith('Inspection •'):
            # Remove a wedge of the bypass only on the vane-actuator plate.
            # No changes propagate to the closed aircraft installations.
            for f,hidden in ((1,False),(4,True),(5,False)):
                for key in ('hide_render','hide_viewport'):
                    setattr(ob,key,hidden)
                    ob.keyframe_insert(data_path=key,frame=f)
        if p.spool in parents:ob.parent=parents[p.spool]
    for p in parts:
        if k==38 and p.side=='full' or k!=38 and p.side=='slice':continue
        if k==40 and p.spool==STATIC:continue
        add(p,False)
        if p.half and (k==39 or k in (37,40) and p.spool!=STATIC):
            add(p,True)

def focus(s,k):
    c=collection(f'970 • {k}   Lenses',s.collection)
    rows=[]
    for j,spec in enumerate(views[k],1):
        title,eye,aim,lens,*params=spec
        cam=rig.camera(c,f'{k}.{j:02} • '+title,eye,aim,lens,*params)
        cam.data.clip_start=.003
        cam.data.display_size=.04
        cam['focus']=list(aim)
        cam['exposure']=s.view_settings.exposure
        frame=1+(j-1)*(LENGTH if k in (37,40) else 1)
        s.timeline_markers.new(title,frame=frame).camera=cam
        if j==1:s.camera=cam
        rows.append(dict(name=title,frame=frame,ev=cam['exposure']))
    s.frame_set(1)
    return rows

def handbook(scenes):
    lines="""TRENT 970     /     Rolls-Royce three-shaft engine study
─────────────────────────────────────────────────────────────────────
37   Running cutaway. Play the timeline at 24 fps. Each new view runs
     eight seconds. The fan, compressor and turbine discs turn. Observe
     the stationary guides between the rotors.
38   Axial section. Step with Left and Right Arrow. The cut exposes the
     nested drives, rolling elements and internal support structure.
39   Engine cases. Inspect the assembled engine without the nacelle.
40   Three rotors. The displaced shaft axes show the connection between
     the fan and the last five turbine stages. Play as in scene 37.

Select A380   |   Trent 970 and open N › Item › Custom Properties.
Set Play to 0 for manual control. Each angle works in degrees. Speed 0
holds the associated rotor still. The controls apply to scenes 37 and 40.

LP   Blue steel          Fan and five low-pressure turbine stages
IP   Pale brass          Eight compressors and one turbine stage
HP   Copper nickel       Six compressors and one turbine stage

The LP and IP spools turn anticlockwise when seen from behind. The HP
spool turns clockwise. Playback uses three, five and seven turns over
eight seconds, respectively, so you can follow the individual rows.
At frame 4 of scene 39 a sector of the bypass duct lifts out for a
clear view of the three vane controls. It returns for the next plate.

These are visual demonstration speeds. The outer cowl, pylon and ducts
belong to the complete aircraft. The small fittings, sections, vanes,
bearings and service routes are visual reconstructions. The port shell
has been removed for viewing. Use the right half to read cut surfaces.
"""
    for k,s in scenes.items():
        lines+='\n'+s.name+'\n'
        for m in sorted(s.timeline_markers,key=lambda x:x.frame):
            lines+=f'  {m.frame:>4}    {m.name}\n'
    return edition.write(GUIDE,lines)

def build(empty=None):
    parts=trent.build()
    w=globe();lights=boxes();tools,holder=control()
    scenes={};records={}
    for k in TITLES:
        s=create_scene(k,w,lights,tools,holder,empty if k==37 else None)
        scenes[k]=s
        assembly(s,k,parts,holder)
        records[k]=focus(s,k)
        obs=[o for o in s.objects if o.type=='MESH']
        print('Trent',k,len(obs),'objects',sum(len(o.data.loops)-2*len(o.data.polygons) for o in obs),'triangles',flush=True)
    for image in bpy.data.images:
        if image.source=='FILE' and image.users and not image.packed_file:image.pack()
    return scenes,handbook(scenes),records
