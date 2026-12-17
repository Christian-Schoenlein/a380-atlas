"""One-session Blender sidebar for A380. No external files or handlers
are required for the model itself. The launcher passes this script to Blender
after loading the aircraft. It can also be run in the Text Editor.
"""
import bpy
import re,json
from math import sqrt
from bpy.props import StringProperty,IntProperty,EnumProperty,BoolProperty,PointerProperty,FloatProperty
from bpy.app.handlers import persistent

bl_info={
    'name':'A380 Inspector','author':'A380 Atlas','version':(1,0,0),
    'blender':(5,2,0),'category':'3D View','location':'3D View > Sidebar > A380',
    'description':'Find views, seats, beds and the built-in aircraft controls',
}
HEAD='A380   |   '
HARD=HEAD+'Controls'
LIGHT=HEAD+'Cabin and flight lighting'
ENGINE=HEAD+'Trent 970'
STACK=HEAD+'Assembly'
SERVICE=HEAD+'Workshop'
COMPLETE=HEAD+'Airframe'
FLIGHT=HEAD+'Flight'
SEAT_SCENES=(29,30,31,32)
WALK_SCENES=(33,34,35,36)
SKIES=(('0','Gate','Parked on the apron'),('1','Day','Daylight cruise'),
       ('2','Dusk','Twilight cruise'),('3','Night','Night flight with cabin lighting'))
SHORTCUTS=(
    ((1,'Aircraft'),(41,'Cutaway')),
    ((4,'Decks'),(45,'Assembly')),
    ((28,'Controls'),(33,'Walk')),
    ((37,'Engine'),(43,'Gear')),
    ((24,'Cruise'),(27,'Night')),
)
SCENES={}
VIEWS=[]
SEATS={}
BEDS={}
LAMPS={}
BUTTONS=[]
IDENTITY=''
def number(scene):
    return int(scene.name[:2]) if scene and scene.name[:2].isdigit() else -1

def index_file():
    global IDENTITY
    SCENES.clear();VIEWS.clear();SEATS.clear();BEDS.clear();LAMPS.clear();BUTTONS.clear()
    IDENTITY=''
    if '00   START HERE' not in bpy.data.texts or '09   FULL-LENGTH BEDS' not in bpy.data.texts:return
    for s in bpy.data.scenes:
        n=number(s)
        if 1<=n<=50:SCENES.setdefault(n,s.name)
    if len(SCENES) not in (47,48,49,50):SCENES.clear();return
    IDENTITY=bpy.data.scenes[SCENES[1]].name
    seen=set()
    for n,name in sorted(SCENES.items()):
        s=bpy.data.scenes[name]
        title=' '.join(s.name[5:].split())
        BUTTONS.append((str(n),f'{n:02d}   {title}',title,n))
        for m in sorted(s.timeline_markers,key=lambda m:m.frame):
            if n==29:SEATS[m.name]=m.frame
            if n==46 and m.frame>16:BEDS[m.camera['View from']]=m.frame
            if n in (30,31,32,34,35,36):continue
            if n in (46,47) and m.frame>16 and n==47:continue
            k=str(n)+'_'+str(m.frame)
            if k in seen:continue
            seen.add(k)
            label=m.name if n!=29 else 'Seat '+m.name
            if n in (46,47) and m.frame>16:label='Pillow '+m.camera['View from']
            VIEWS.append((k,f'{n:02d}   {label}   ·   {title}',f'Frame {m.frame}',len(VIEWS)))
    for light in bpy.data.scenes[SCENES[27]].objects:
        if light.type=='LIGHT' and 'Station' in light and 'Dimmer' in light:
            LAMPS[light['Place']]=light.name

@persistent
def reload_index(*_):prev_clip.clear();index_file()
def here(ctx):
    return bool(SCENES) and IDENTITY in bpy.data.scenes and number(ctx.scene) in SCENES

def state(ctx):return ctx.window_manager.a380_inspector
def code(ctx):return re.sub(r'[^A-Z0-9]','',state(ctx).code.upper())
def sky(ctx):return int(state(ctx).light)
def by_number(n):return bpy.data.scenes.get(SCENES.get(n,''))

def fit_view(area):
    sp=area.spaces.active
    v=sp.region_3d
    if not v or not area.width or not area.height:return
    def size(kind):
        r=next((x for x in area.regions if x.type==kind),None)
        return r.width if r and r.width>2 else 0
    left=size('TOOLS') if sp.show_region_toolbar else 0
    right=size('UI') if sp.show_region_ui else 0
    # Blender's perspective camera border grows with the square of view zoom.
    w=max(1,area.width)
    scale=max(.19,min(.86,.95*(w-left-right)/w,.87*area.height/w/.575))
    v.view_camera_zoom=max(-30,min(80,(2*sqrt(scale)-sqrt(2))*50))
    v.view_camera_offset=((right-left)/(w*4*scale),0)

def camera_view(ctx,s):
    for area in ctx.screen.areas:
        if area.type!='VIEW_3D':continue
        sp=area.spaces.active
        sp.use_local_camera=False;sp.camera=s.camera
        v=sp.region_3d
        if not v:continue
        v.view_perspective='CAMERA';fit_view(area)
        if s.camera:v.view_rotation=s.camera.matrix_world.to_quaternion()
        area.tag_redraw()

def go(ctx,n,f=1):
    s=by_number(n)
    if not s:raise ValueError(n)
    f=max(s.frame_start,min(s.frame_end,f))
    if ctx.screen.is_animation_playing:bpy.ops.screen.animation_cancel(restore_frame=False)
    if ctx.window.scene!=s:
        if state(ctx).section:state(ctx).section=False
        ctx.window.scene=s
    s.frame_set(f)
    if n in SEAT_SCENES or n in WALK_SCENES:state(ctx).light=str((n-29)%4)
    if 24<=n<=25 or n==27:state(ctx).light=str({24:1,25:2,27:3}[n])
    if n in (46,47):state(ctx).light='0' if n==46 else '3'
    if n in SEAT_SCENES and s.camera:state(ctx).code=s.camera.get('Seated at',state(ctx).code)
    if n in (46,47) and f>16:state(ctx).code=s.camera['View from']
    camera_view(ctx,s)

def seat(ctx,lying=False):
    key=code(ctx)
    if lying and key in BEDS:
        return (47 if sky(ctx)==3 else 46),BEDS[key]
    if not lying and key in SEATS:return 29+sky(ctx),SEATS[key]
    raise ValueError('Choose a First or Business seat' if lying else 'No passenger seat matches that code')

def controller(s):
    return next((s.objects.get(q)for q in (HARD,STACK,ENGINE,LIGHT,SERVICE,FLIGHT) if q in s.objects),None)

def categories(o):
    keys=[key for key in o.keys()if isinstance(o[key],(float,int)) and
          (o.id_properties_ui(key).as_dict().get('description') or key in ('Play','Play example'))]
    if o.name==HARD:
        groups=[
            ('Surfaces and steering',['High lift','Spoilers','Ailerons','Elevator','Rudder','Steering','Thrust']),
            ('Cabin',['Cabin service','Main bins','Upper bins','Main shades','Upper shades','Economy trays','Premium trays','First beds','Business beds']),
            ('Doors',['Passenger doors','Freight doors']+[k for k in keys if re.fullmatch(r'[MU][1-5][LR]|C[123]',k)]),
            ('Engines',[k for k in keys if k.startswith('Fan ')or re.match('^E[1-4] ',k)])]
        skip={'Play example'}
    elif o.name==LIGHT:
        groups=[('Cabin lighting',['First','Business','Premium','Economy','Sidewalls','Stairs','Galleys','Signs','Reading','Roses','Screens']),
                ('Flight deck',['Flight deck','Instruments'])]
        skip=set()
    elif o.name==SERVICE:
        registry=json.loads(by_number(48)['Workshop / channels'])
        groups=[(row['title'],row['props'])for row in registry.values()]
        skip={'Play'}
    elif o.name==COMPLETE:
        registry=json.loads(by_number(48)['Workshop / channels'])
        groups=[(row['title'],row['props'])for name,row in registry.items() if name!='cowls']
        groups+=[('Shaft trim',[k for k in keys if k.startswith(('IP ','HP '))])]
        skip=set()
    elif o.name==FLIGHT:
        groups=[('Flight configuration',['Gear travel','Wing load','High lift']),
                ('Flight controls',['Ailerons','Elevator','Rudder','Spoilers','Thrust']),
                ('Powerplants',[k for k in keys if k.startswith('Fan ')])]
        skip={'Play'}
    elif o.name==STACK:
        groups=[('Assembly',['Separation'])]
        skip={'Play'}
    else:
        groups=[('Spool angles',[k for k in keys if k.endswith(' angle')])]
        skip={'Play'}
    result=[]
    for title,subset in groups:
        parts=[k for k in subset if k in keys and k not in skip]
        if parts:result.append((title,parts));skip.update(parts)
    left=[k for k in keys if k not in skip]
    if left:result.append(({STACK:'Systems',LIGHT:'Outside',ENGINE:'Spool speed'}.get(o.name,'More'),left))
    return result

# The viewport clip is deliberately local. It never cuts vertices, changes
# materials, hides collections or clips a render. Save an existing Alt-B box
# before the first move and restore it as the user leaves this inspection.
prev_clip={}
def section_range(scene,axis):
    n=number(scene)
    if n==45:return ((-16.,92.),(-82.,82.),(-39.,63.))[axis]
    if n in (37,38,39,40):return ((-1.,9.),(-3.,3.),(-4.,4.))[axis]
    if n in (4,20):return ((0.,72.73),(-40.,40.),(-4.,42.))[axis]
    return ((-.01,72.74),(-39.88,39.88),(-.74,24.11))[axis]

def plane(ctx):
    nav=state(ctx)
    axis='XYZ'.index(nav.axis)
    low,high=section_range(ctx.scene,axis)
    position=low+(high-low)*nav.station
    sign=1 if nav.keep_far else -1
    vec=[0.,0.,0.,-sign*position]
    vec[axis]=sign
    return position,tuple(vec)

def set_clip(v,eqs):
    # The array is nested in RNA, except on some older Blender builds.
    if isinstance(v.clip_planes[0],(int,float)):
        v.clip_planes=tuple(d for row in eqs for d in row)
    else:v.clip_planes=eqs

def restore_clip():
    for v,clip,enabled in list(prev_clip.values()):
        try:set_clip(v,clip);v.use_clip_planes=enabled
        except ReferenceError:pass
    prev_clip.clear()

def section_changed(nav,ctx):
    if not ctx.screen:return
    if not nav.section:restore_clip()
    if not bpy.app.background:
        # A new scene update invalidates Workbench's accumulated image. A
        # redraw alone changes the overlay but can keep the old section.
        ctx.scene.update_tag()
    for a in ctx.screen.areas:
        if a.type!='VIEW_3D':continue
        v=a.spaces.active.region_3d
        if not v:continue
        if nav.section:
            ident=v.as_pointer()
            if ident not in prev_clip:
                cur=v.clip_planes[:]
                if isinstance(cur[0],(int,float)):cur=[cur[i:i+4]for i in range(0,len(cur),4)]
                prev_clip[ident]=(v,tuple(tuple(e)for e in cur),v.use_clip_planes)
                # The renderer also requires a clipping volume, created by
                # Blender's native Alt-B operator. Plane values alone do not
                # initialise that region-local volume.
                if not bpy.app.background and not v.use_clip_planes:
                    window=next((x for x in a.regions if x.type=='WINDOW'),None)
                    if window and window.width>2 and window.height>2:
                        with ctx.temp_override(area=a,region=window):
                            if bpy.ops.view3d.clip_border.poll():
                                bpy.ops.view3d.clip_border('EXEC_DEFAULT',xmin=0,ymin=0,
                                    xmax=window.width-1,ymax=window.height-1)
            _,vec=plane(ctx)
            set_clip(v,(vec,)*6)
            v.use_clip_planes=True
        # Workbench caches the last draw until its view matrix is invalidated.
        # Tag every window region even when only a clip coefficient changed.
        if not bpy.app.background:
            v.update()
            for r in a.regions:
                if r.type=='WINDOW':r.tag_redraw()
        a.tag_redraw()

class A380_PG_navigation(bpy.types.PropertyGroup):
    section:BoolProperty(name='Section',description='Cut away one side in the viewport. Rendering stays intact.',
                         default=False,options={'SKIP_SAVE'},update=section_changed)
    station:FloatProperty(name='Position',description='Drag the cut from end to end',min=0.,max=1.,default=.5,
                          precision=4,step=1,options={'SKIP_SAVE'},update=section_changed)
    axis:EnumProperty(name='Axis',items=(('X','Length','Nose to tail'),('Y','Width','Port to starboard'),
                                         ('Z','Height','Ground to fin')),default='Y',options={'SKIP_SAVE'},update=section_changed)
    keep_far:BoolProperty(name='Flip',description='Keep the other side',default=True,options={'SKIP_SAVE'},update=section_changed)
    code:StringProperty(name='Place',default='1A',maxlen=8,options={'SKIP_SAVE'},description='Enter a seat such as 71A or 10D')
    light:EnumProperty(name='Environment',items=SKIES,default='0',options={'SKIP_SAVE'})

class A380_OT_go(bpy.types.Operator):
    bl_idname='a380.go'
    bl_label='Go to camera'
    bl_description='Jump to this scene and use its own camera'
    scene_id:IntProperty(min=1,max=50)
    frame:IntProperty(default=1,min=1)
    def execute(self,ctx):
        if not here(ctx):return {'CANCELLED'}
        go(ctx,self.scene_id,self.frame)
        return {'FINISHED'}

class A380_OT_place(bpy.types.Operator):
    bl_idname='a380.place'
    bl_label='View from this place'
    bl_description='Use the camera at this seat or on its pillow'
    lying:BoolProperty(default=False)
    def execute(self,ctx):
        if not here(ctx):return {'CANCELLED'}
        try:n,f=seat(ctx,self.lying)
        except ValueError as exc:
            self.report({'WARNING'},str(exc))
            return {'CANCELLED'}
        go(ctx,n,f)
        return {'FINISHED'}

class A380_OT_scene(bpy.types.Operator):
    bl_idname='a380.scene'
    bl_label='Find an A380 scene'
    bl_property='item'
    item:EnumProperty(items=lambda self,ctx:BUTTONS)
    def execute(self,ctx):
        if not here(ctx):return {'CANCELLED'}
        go(ctx,int(self.item))
        return {'FINISHED'}
    def invoke(self,ctx,_event):
        ctx.window_manager.invoke_search_popup(self)
        return {'RUNNING_MODAL'}

class A380_OT_find(bpy.types.Operator):
    bl_idname='a380.find'
    bl_label='Find an A380 camera'
    bl_property='item'
    item:EnumProperty(items=lambda self,ctx:VIEWS)
    def execute(self,ctx):
        if not here(ctx):return {'CANCELLED'}
        n,f=map(int,self.item.split('_'));go(ctx,n,f)
        return {'FINISHED'}
    def invoke(self,ctx,_event):
        ctx.window_manager.invoke_search_popup(self)
        return {'RUNNING_MODAL'}

class A380_OT_step(bpy.types.Operator):
    bl_idname='a380.step'
    bl_label='Adjacent view'
    bl_description='Go to a neighbouring camera or waypoint in this scene'
    delta:IntProperty(min=-1,max=1)
    def execute(self,ctx):
        s=ctx.scene;n=number(s)
        if not here(ctx):return {'CANCELLED'}
        frames=sorted({m.frame for m in s.timeline_markers})
        if not self.delta:go(ctx,n,s.frame_current)
        elif frames:
            if self.delta<0:f=next((k for k in reversed(frames)if k<s.frame_current),frames[-1])
            else:f=next((k for k in frames if k>s.frame_current),frames[0])
            go(ctx,n,f)
        return {'FINISHED'}

def update(ctx,o):
    o.update_tag()
    ctx.view_layer.update()
    for a in ctx.screen.areas:
        if a.type=='VIEW_3D':a.tag_redraw()

class A380_OT_reset(bpy.types.Operator):
    bl_idname='a380.reset_controls'
    bl_label='Reset this controller'
    bl_options={'UNDO'}
    bl_description='Restore the sliders on this panel to their original values'
    def execute(self,ctx):
        o=controller(ctx.scene)
        if not o:return {'CANCELLED'}
        keys=[key for _,subset in categories(o) for key in subset]
        if o.name!=LIGHT:keys.append('Play example' if o.name==HARD else 'Play')
        for key in keys:o[key]=o.id_properties_ui(key).as_dict()['default']
        if number(ctx.scene)==49:
            extra=ctx.scene.objects[COMPLETE]
            for key in extra.keys():extra[key]=extra.id_properties_ui(key).as_dict()['default']
            extra.update_tag()
        update(ctx,o)
        return {'FINISHED'}

class A380_OT_drive(bpy.types.Operator):
    bl_idname='a380.drive'
    bl_label='Change playback'
    bl_description='Use the animated example or take manual control at the current camera'
    bl_options={'UNDO'}
    enabled:BoolProperty()
    def execute(self,ctx):
        o=controller(ctx.scene)
        if not o or o.name==LIGHT:return {'CANCELLED'}
        key='Play example' if o.name==HARD else 'Play'
        o[key]=float(self.enabled)
        update(ctx,o)
        return {'FINISHED'}


def label_for(s):
    mark=max((m for m in s.timeline_markers if m.frame<=s.frame_current),key=lambda m:m.frame,default=None)
    return mark.name if mark else s.camera.name if s.camera else s.name

def draw_panel(layout,ctx):
    s=ctx.scene;n=number(s)
    state_ui=state(ctx)
    top=layout.row(align=True)
    top.operator('a380.scene',text='Scenes',icon='SCENE_DATA')
    top.operator('a380.find',text='Cameras',icon='VIEWZOOM')
    layout.label(text=s.name)
    row=layout.row(align=True)
    row.operator('a380.step',text='',icon='PREV_KEYFRAME').delta=-1
    row.operator('a380.step',text=label_for(s),icon='CAMERA_DATA').delta=0
    row.operator('a380.step',text='',icon='NEXT_KEYFRAME').delta=1
    row=layout.row(align=True)
    row.prop(s,'frame_current',text='Frame')
    playing=ctx.screen.is_animation_playing
    row.operator('screen.animation_play',text='Pause' if playing else 'Play',icon='PAUSE' if playing else 'PLAY')
    layout.separator()
    second=(49,'Full rig') if 49 in SCENES else (44,'Bogie view')
    pairs=SHORTCUTS+(((48,'Workshop'),second),) if 48 in SCENES else SHORTCUTS
    if 50 in SCENES:pairs+=(((50,'Departure'),(47,'Beds')),)
    for pair in pairs:
        row=layout.row(align=True)
        for k,title in pair:
            target=k+sky(ctx) if k==33 else k
            op=row.operator('a380.go',text=title,depress=target==n)
            op.scene_id=target
            op.frame=1
    layout.separator()
    layout.prop(state_ui,'light',text='Light')
    row=layout.row(align=True)
    row.prop(state_ui,'code',text='Seat')
    key=code(ctx)
    sit=row.row(align=True);sit.enabled=key in SEATS
    sit.operator('a380.place',text='Sit').lying=False
    bed=row.row(align=True);bed.enabled=key in BEDS
    bed.operator('a380.place',text='Bed').lying=True
    if key and key not in SEATS:layout.label(text='Try 1A, 10D or 71A',icon='INFO')
    elif key in BEDS and sky(ctx) in (1,2):layout.label(text='Beds use gate or night lighting')
    lamp=s.objects.get(LAMPS.get(key,''))
    if lamp:layout.prop(lamp,'["Dimmer"]',text=key+' reading light',slider=True)
    if n not in SEAT_SCENES and n not in WALK_SCENES or state_ui.section:
        row=layout.row(align=True)
        row.prop(state_ui,'section',text='Section',toggle=True)
        if state_ui.section:
            row.prop(state_ui,'keep_far',text='Flip',toggle=True)
            layout.row(align=True).prop(state_ui,'axis',expand=True)
            position,unused=plane(ctx)
            layout.prop(state_ui,'station',text=f'{position:.2f} m',slider=True)
    ctl=controller(s)
    if not ctl:return
    layout.separator()
    layout.label(text=ctl.name[len(HEAD):],icon='PREFERENCES')
    row=layout.row(align=True)
    if ctl.name!=LIGHT:
        auto=ctl['Play example' if ctl.name==HARD else 'Play']>.5
        row.operator('a380.drive',text='Manual',depress=not auto).enabled=False
        row.operator('a380.drive',text='Timeline',depress=auto).enabled=True
    row.operator('a380.reset_controls',text='Reset',icon='LOOP_BACK')
    controllers=[ctl]
    if n==49:controllers.append(s.objects[COMPLETE])
    for bank in controllers:
        for i,(category,keys) in enumerate(categories(bank)):
            ident='a380_'+re.sub('[^a-z0-9]','',bank.name.lower()+category.lower())
            header,body=layout.panel(ident,default_closed=i!=0 or bank!=ctl)
            header.label(text=category)
            if body:
                col=body.column(align=True)
                for k in keys:col.prop(bank,'["'+k+'"]',text=k,slider=True)

class A380_PT_inspector(bpy.types.Panel):
    bl_idname='A380_PT_inspector'
    bl_label='A380  •  D-AIMK'
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='A380'
    @classmethod
    def poll(cls,ctx):return here(ctx)
    def draw(self,ctx):draw_panel(self.layout,ctx)

CLASSES=(A380_PG_navigation,A380_OT_go,A380_OT_place,A380_OT_scene,A380_OT_find,
         A380_OT_step,A380_OT_reset,A380_OT_drive,A380_PT_inspector)

def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.WindowManager.a380_inspector=PointerProperty(type=A380_PG_navigation,options={'SKIP_SAVE'})
    bpy.app.handlers.load_post.append(reload_index)
    if hasattr(bpy.data,'scenes'):index_file()
    else:bpy.app.timers.register(index_file,first_interval=.1)

def unregister():
    restore_clip()
    if reload_index in bpy.app.handlers.load_post:bpy.app.handlers.load_post.remove(reload_index)
    if bpy.app.timers.is_registered(index_file):bpy.app.timers.unregister(index_file)
    if bpy.app.timers.is_registered(reveal):bpy.app.timers.unregister(reveal)
    if hasattr(bpy.types.WindowManager,'a380_inspector'):del bpy.types.WindowManager.a380_inspector
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)

tries=0
def reveal():
    """Only for the session launcher. The sidebar can always be opened with N."""
    global tries
    tries+=1
    if not here(bpy.context) or not bpy.context.screen:return
    areas=[a for a in bpy.context.screen.areas if a.type=='VIEW_3D']
    if not areas:return
    area=max(areas,key=lambda a:a.width*a.height)
    area.spaces.active.show_region_ui=True
    area.tag_redraw()
    fit_view(area)
    if tries==1:return .3
    ui=next((r for r in area.regions if r.type=='UI'),None)
    if ui and hasattr(ui,'active_panel_category'):
        try:
            with bpy.context.temp_override(area=area,region=ui):
                ui.active_panel_category='A380'
                if ui.active_panel_category=='A380':return
        except (ValueError,TypeError,RuntimeError,AttributeError):pass
    if tries<4:return .4

if __name__=='__main__' and not hasattr(bpy.types.WindowManager,'a380_inspector'):
    register()
    if not bpy.app.background:bpy.app.timers.register(reveal,first_interval=.5)
