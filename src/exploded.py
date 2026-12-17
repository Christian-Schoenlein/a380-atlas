"""One-to-one assembly study. All mesh data are shared with the parked aircraft."""
from pathlib import Path
import bpy,json,os
import numpy as np
from mathutils import Matrix,Vector
from studio import collection
import rig,anatomy,exhibition,edition
from separation import CTL,FAMILIES,LENGTH,assignments,parts

def controls(scene):
    c=collection('45   Assembly controls',scene.collection)
    c.color_tag='COLOR_03'
    o=bpy.data.objects.new(CTL,None)
    o.empty_display_size=.85
    o.empty_display_type='ARROWS'
    o.location=(33.,0.,5.6)
    c.objects.link(o)
    pairs=[('Separation','Overall spread. At frame 1, zero restores the complete aircraft.'),
           ('Play','Set to zero for manual control away from the first frame.')]
    for key,desc in pairs+[(k,'Relative travel of this set of parts.') for k in FAMILIES]:
        o[key]=1.
        o.id_properties_ui(key).update(min=0.,max=1.,step=1.,precision=3,description=desc,default=1.)
    return o

def channel(obj,key,idx,control,props,expr):
    curve=obj.driver_add(key,idx) if idx is not None else obj.driver_add(key)
    # Blender adds an identity remap keyed at 0 and 1. Its endpoint snap
    # quantises a few micrometres of motion on entering the eased stops.
    # No remap is needed, the expression already returns metres.
    curve.keyframe_points.clear()
    d=curve.driver;d.type='SCRIPTED'
    for k,path in props:
        var=d.variables.new();var.type='SINGLE_PROP';var.name=k;var.targets[0].id=control
        var.targets[0].data_path='["'+path+'"]'
    assert len(expr)<255,expr
    d.expression=expr
    assert d.is_simple_expression,expr
    return d

def block(c,k,group,holder):
    col=collection(f'45.{k+1:02}   '+group['title'],c)
    parent=bpy.data.objects.new(f'Lift {k+1:02}   '+group['title'],None)
    col.objects.link(parent)
    parent.empty_display_size=.07
    parent['Assembly ID']=k
    a,b=group['start'],group['end']
    # The simple expressions are evaluated by Blender even in restricted files.
    t='(1-r*(1-min(1,max(0,(abs(frame-193)-17)/159))))'
    u=f'min(1,max(0,(x*{t}-{a})/{b-a:.6g}))'
    for i,amount in enumerate(group['delta']):
        if amount==0:continue
        expr=f'{amount}*h*{u}*{u}*(3-2*{u})'
        channel(parent,'location',i,holder,[('r','Play'),('x','Separation'),('h',FAMILIES[group['family']])],expr)
    return col,parent

def same(a,b):
    return max(abs(u-v) for r,q in zip(a,b) for u,v in zip(r,q))<.000035

def views(s):
    # First two lenses fit the entire display. The rest study individual tiers.
    return [
        ('Exploded view',(-190,-100,67),(38.4,-5.,9.26),1,51,.23),
        ('All assemblies',(-132,-100,83),(37.9,-4.06,9.3),1,51,.24),
        ('Front elevation',(-200,0,9),(33,0,8),1,51,.27),
        ('Cabin stack',(13.2,-46.8,25.5),(26.9,0,16.5),0,28,.26),
        ('The forward stations',(-20.6,-14.,16.8),(-1.5,0,13.7),0,30,.31),
        ('Suspended cabins',(-5.3,-7.42,24.3),(14.6,.1,18.64),0,30,.34),
        ('Under the ceiling',(9.9,-5.7,13.25),(22.7,-.58,10.48),0,32,.34),
        ('Cargo and crew spaces',(-1.35,-12.1,4.52),(10.1,-1.7,1.26),0,27,.29),
        ('Port wing assembly',(-21.7,-88.4,40.5),(31.4,-58,17.4),0,30,.22),
        ('Between the wing skins',(25.49,-46.96,26.01),(29.027,-52.7,23.98),0,25,.29),
        ('Engines and pylons',(-6.3,-82.41,16.25),(22.9,-63.6,15.42),0,36,.19),
        ('Gear and fairings',(-4.4,-45.7,-27.5),(19.75,0,-20.6),0,31,.31),
        ('Tail assembly',(28.,-56.4,31.72),(84.,0,16.3),0,40,.16),
        ('Skin and structure',(-39.5,-74.7,36.4),(27.,-29.27,1.98),0,35,.2),
        ('Flight deck module',(-16.65,-7.36,15.22),(-7.553,-.214,12.137),0,36,.32),
        ('Bare engine and nacelle',(3.7,-74.6,14.15),(14.85,-58.31,11.57),0,38,.22)
    ]

def frame_views(s):
    layout=anatomy.Install(s)
    folder=layout.col('Views')
    outline=layout.silhouette()
    sequences=[]
    for i,(name,eye,aim,fit,lens,ev) in enumerate(views(s)):
        if fit:eye=Vector(aim)+Vector(eye)
        cam=rig.camera(folder,f'45.{i+1:02} • '+name,eye,aim,lens,w=150. if fit else None)
        cam['focus']=list(aim);cam['exposure']=ev
        if fit:layout.frame(cam,outline,.053 if i==0 else .045)
        f=1 if i==0 else LENGTH+1+(i-1)*96
        if i==0:s.camera=cam
        s.timeline_markers.new(name,frame=f).camera=cam
        s.view_settings.exposure=ev
        s.keyframe_insert(data_path='view_settings.exposure',frame=f)
        sequences.append((i,name,f,cam))
    s.frame_end=f+95;s.frame_start=1
    s.frame_set(1)
    result=[]
    for i,name,f,cam in sequences:
        d=cam.data;bpy.context.view_layer.update()
        result.append(dict(name=name,frame=i+1,native=f,world=[v for r in cam.matrix_world.transposed() for v in r],
            focus=list(cam['focus']),ortho=d.ortho_scale if d.type=='ORTHO' else 0.,lens=d.lens,
            sx=d.shift_x,sy=d.shift_y,ev=cam['exposure']))
    print('Lenses',[(r['name'],r['native']) for r in result],flush=True)
    return result

def handbook(s,groups):
    note="""EXPLODED ASSEMBLY    /    Scene 45

The complete parked aircraft separates into independently selectable
assemblies. The mesh data are shared with scene 01. Edit the shape once
to update both. Use the Outliner to hide or isolate one of the groups.

Press Space at frame 1. The separated aircraft closes, pauses at the
exact parked positions, then opens again. The first cycle lasts 16 s.
The other cameras remain on the open display. The camera index lists
the frame for each angle.

Select A380   |   Assembly. Press N and expand Custom Properties in Item.
At frame 1, move Separation from 1 to 0 to slide everything back together.
Use the eight group sliders to adjust the relative spacing by system.
Set Play to 0 to keep a manual setting as you change frames.

The distances and trajectories have been chosen for an unobstructed
view. Pieces can pass through one another during the transition. These
are visual groupings for study, unrelated to actual factory handling.
The original object name is recorded in each part's Source part field.

ASSEMBLY                                          PARTS
"""
    for fam,head in enumerate(FAMILIES):
        note+='\n'+head.upper()+'\n'
        for i,row in enumerate(groups,1):
            if row['family']==fam:note+=f'    {i:02}   {row["title"]:<40} {row["size"]:>5}\n'
    edition.write('08   EXPLODED VIEW',note)
    s['Assembly guide']='Text Editor > 08   EXPLODED VIEW'

def build(master,out):
    ctx=bpy.context
    ctx.window.scene=master;master.frame_set(1)
    ctx.view_layer.update()
    refs=parts()
    groups,ids=assignments(refs)
    s=anatomy.fresh('45   Exploded assembly',master)
    s.render.fps=24;s.render.filepath='//Renders/45 – '
    s.collection.children.link(exhibition.lightbox())
    holder=controls(s)
    families=[]
    for j,key in enumerate(FAMILIES):
        c=collection(f'45   {j+1}   '+key,s.collection)
        c.color_tag='COLOR_0'+str(j+1)
        families.append(c)
    folders=[block(families[row['family']],i,row,holder) for i,row in enumerate(groups)]
    placements=[]
    count=0;bad=0;seen=set()
    for i,(p,k) in enumerate(zip(refs,ids)):
        nm=p['name'].removeprefix('Running ')
        ref=master.objects[nm]
        assert ref not in seen and ref.type=='MESH',nm
        seen.add(ref)
        m=ref.matrix_world.copy()
        goal=Matrix(np.asarray(p.get('matrix',np.eye(4).ravel())).reshape(4,4).T)
        if not same(goal,m):
            print('Different input pose',i,nm,flush=True)
            bad+=1
        col,par=folders[k]
        o=ref.copy();o.name=f'45.{k+1:02} • '+nm
        o.animation_data_clear();o.constraints.clear()
        o.parent=par;o.matrix_parent_inverse=Matrix.Identity(4)
        o.matrix_basis=m
        o['Source part']=nm;o['Assembly offset']=i
        o.hide_render=False;o.hide_viewport=False
        col.objects.link(o)
        count+=len(o.data.loop_triangles)
        placements.append(o)
    assert count==50214903 and bad==0,(count,bad)
    ctx.window.scene=s
    ctx.view_layer.update();s.frame_set(1)
    ctx.view_layer.objects.active=holder;holder.select_set(True)
    for k,(g,(col,par)) in enumerate(zip(groups,folders)):
        assert (par.location-Vector(g['delta'])).length<.00001,(g['code'],par.location[:],g['delta'])
    print('Assembly',len(groups),'groups,',len(placements),'placements,',count,'triangles',flush=True)
    shots=frame_views(s)
    handbook(s,groups)
    meta=dict(groups=groups,families=list(FAMILIES),membership=ids,frames=LENGTH,fps=s.render.fps,
              scenes={'45':dict(title='Exploded assembly',cameras=shots,placed=count)})
    Path(out).write_text(json.dumps(meta,allow_nan=False,ensure_ascii=False,separators=(',',':')))
    return s
