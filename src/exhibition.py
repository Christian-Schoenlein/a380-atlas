"""Linked inspection scenes. The master has all panels in place.
One numbered marker per camera, with animated exposure, works offline in Blender.
"""
from studio import *
import bmesh,rig
import json
from section import point,section
from collections import defaultdict

def stage_world(base,name='Daylight • exhibit',color=(.797,.859,.928),power=.86):
    w=base.copy();w.name=name
    nt=w.node_tree
    bg=nt.nodes.get("Background")
    bg.inputs[1].default_value=power
    bg.location=(135,20)
    nt.nodes["World Output"].location=(824,-16)
    lp=nt.nodes.new("ShaderNodeLightPath");lp.location=(140,390)
    mix=nt.nodes.new("ShaderNodeMixShader");mix.location=(580,0)
    plain=nt.nodes.new("ShaderNodeBackground");plain.location=(125,-145)
    plain.inputs[0].default_value=(*color,1)
    nt.links.new(lp.outputs['Is Camera Ray'],mix.inputs[0])
    nt.links.new(bg.outputs[0],mix.inputs[1]);nt.links.new(plain.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes["World Output"].inputs[0])
    return w

def lightbox(detail=False):
    col=bpy.data.collections.new('Studio • Instruments' if detail else 'Studio • Long softboxes')
    sun=bpy.data.lights.new('Sun through silk','SUN')
    sun.energy=.944 if detail else 1.982;sun.angle=.172 if detail else .056;sun.color=(1,.951,.894)
    ob=bpy.data.objects.new('Sun through silk',sun);col.objects.link(ob)
    ob.rotation_euler=Vector((.45,.727,-1.13)).to_track_quat('-Z','Y').to_euler()
    area('Front softbox',(21,-21,29),(25,0,6),67,16300,col,(1.,.945,.84),14)
    area('Broad bounce',(31,-47,17.92),(32,.15,5.8),68,9830,col,(.815,.924,1.),23)
    area('Top edge',(38,22,28),(31,.15,8.05),56,26400,col,(.917,.961,1.),7)
    return col

def infinite_floor(night):
    m=mat('Stage • '+('Carbon' if night else 'Mist'),'404c59' if night else 'a7b2c0', .647 if night else .551,.073)
    nt=m.node_tree;link=nt.links.new
    def add(key,x,y):
        n=nt.nodes.new('ShaderNode'+key);n.location=(x,y);return n
    tc=add('TexCoord',-824,-72)
    r=add('VectorMath',-574,-81);r.operation='DISTANCE';r.inputs[1].default_value=(35,0,0)
    link(tc.outputs['Object'],r.inputs[0])
    q=add('MapRange',-350,-110);q.interpolation_type='SMOOTHERSTEP'
    q.inputs[1].default_value=46.;q.inputs[2].default_value=154.
    link(r.outputs['Value'],q.inputs[0])
    e=add('Emission',0,-761)
    e.inputs[0].default_value=(.043,.075,.122,1) if night else (.797,.859,.928,1)
    mix=add('MixShader',376,175)
    link(q.outputs[0],mix.inputs[0]);link(nt.nodes['Principled BSDF'].outputs[0],mix.inputs[1])
    link(e.outputs[0],mix.inputs[2]);nt.nodes['Material Output'].location=(663,200)
    link(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    return m

def setup(src):
    global master,attached,paths,group,records,display_world,soft,macro,blue
    records={}
    paint()
    master=src;attached={};paths={};group=defaultdict(list)
    def read(col,path):
        for obj in col.objects:
            attached[obj.name]=obj;paths[obj]=path;group[path[0]].append(obj)
        for child in col.children:read(child,path+(child.name,))
    for c in master.collection.children:read(c,(c.name,))
    display_world=stage_world(master.world)
    blue=stage_world(master.world,'Daylight • blue-hour background',(.043,.075,.122),.955)
    soft=lightbox();macro=lightbox(True)

def clip(obj,collection,tag,planes):
    """Make an inspection part from an existing mesh. Positive halfspace survives."""
    bm=bmesh.new();bm.from_mesh(obj.data)
    matrix=obj.matrix_world
    for axis,threshold,sign in planes:
        no=Vector((0,0,0));no[axis]=sign
        center=Vector((0,0,0));center[axis]=threshold
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                             plane_co=matrix.inverted_safe()@center,plane_no=matrix.to_3x3().transposed()@no,
                             clear_inner=True,dist=1.e-6)
    if not bm.faces:bm.free();return
    me=bpy.data.meshes.new(tag+' • '+obj.data.name)
    for ma in obj.data.materials:me.materials.append(ma)
    bm.normal_update();bm.to_mesh(me);bm.free();me.update()
    child=bpy.data.objects.new(tag+' • '+obj.name,me)
    collection.objects.link(child);child.matrix_world=obj.matrix_world.copy()
    child['Source object']=obj.name
    return child

def tour(s,cams):
    s.frame_start=1;s.frame_end=len(cams)
    s.render.resolution_x=2560;s.render.resolution_y=1472
    s.render.resolution_percentage=100
    s.render.filepath='//Renders/'+s.name+'/'
    s.cycles.samples=88;s.cycles.adaptive_threshold=.016
    s.cycles.preview_samples=16
    s.render.use_persistent_data=True
    entries=[]
    for j,c in enumerate(cams,1):
        m=s.timeline_markers.new(c.name,frame=j);m.camera=c
        ev=c.get('exposure',.15)
        s.view_settings.exposure=ev
        s.keyframe_insert(data_path="view_settings.exposure",frame=j)
        entries.append(dict(frame=j,camera=c.name,ev=round(ev,4)))
    s.camera=cams[0];s.frame_set(1)
    records[s.name]=entries
    s['How to explore']='Left and right arrow keys step through the tour in Camera View. F12 renders the current view.'
    print('EXHIBIT',s.name,len(s.objects),'objects',len(cams),'views',flush=True)
    return s

class Show:
    def __init__(self,id,title,detail=True,floor=None,night=False):
        self.id=f'{id:02}'
        self.s=s=bpy.data.scenes.new(self.id+'   '+title)
        rig.configure(s,88)
        s.world=blue if night else display_world
        self.libraries={};self.cams=[]
        self.library('Views')
        s.collection.children.link(macro if detail else soft)
        if floor is not None:
            c=self.library('Backdrop')
            material=infinite_floor(night)
            mesh('Seamless • pearl grey',[(x,y,floor) for x,y in [(-1450,-1450),(1450,-1450),(1450,1450),(-1450,1450)]],[(0,1,2,3)],c,material,False)
        self.linked=set()
    def library(self,name):
        if name not in self.libraries:self.libraries[name]=collection(self.id+' • '+name,self.s.collection)
        return self.libraries[name]
    def include(self,ob,where):
        if ob in self.linked:return
        self.library(where).objects.link(ob);self.linked.add(ob)
    def filter(self,fn):
        for ob,parts in paths.items():
            if ob.type=='CAMERA' or parts[0].startswith(('Studio •','Views •')):continue
            val=fn(ob,ob.name,parts[0],parts)
            if val:self.include(ob,val if isinstance(val,str) else parts[0])
    def source(self,name):
        c=attached[name];self.include(c,'Views');self.cams.append(c)
        return c
    def add(self,name,eye,target,lens=40,ev=.15,w=None,dx=0,shift=0):
        c=rig.camera(self.library('Views'),name,eye,target,lens,w=w,dx=dx,shift=shift);c['exposure']=ev
        c['focus']=tuple(target)
        self.cams.append(c)
        return c
    def finish(self):
        return tour(self.s,self.cams)

def studio_view():
    v=Show(2,'Studio',False,floor=-.004,night=True)
    v.filter(lambda o,n,k,p:True)
    for key in ['Hero','Aerial','Tail quarter','Starboard','Apron','Taxi','Nose quarter','Trent 970']:v.source(key)
    v.add('Catalogue',(-33,-95,32),(35,0,6.809),50.1,dx=.057,shift=.049)
    v.add('Three-quarter plan',(-39,-78,91),(35,0,6.65),48,dx=.05)
    v.add('Over the wing',(88,-94,50),(36,-2,7.23),46.12,dx=.095,shift=-.044)
    v.add('Taxiway',(-132,-38,30.5),(35,0,5.5),61,dx=.08)
    v.finish()

def shell():
    """Open the port side while leaving the nose, tail and opposite wing intact."""
    v=Show(3,'Longitudinal section',False,floor=-.004)
    def visible(o,n,k,p):
        if k.startswith('01'):
            if 'Starboard' in p[1]:return True
            return n.startswith(('Windshield','Radome','Forward crane','STAR ·','M1L'))
        if k.startswith('02'):
            return 'Starboard' in p[1] or n.startswith('M1L')
        if k.startswith(('03','04')):return 'Starboard' in p[1]
        if k.startswith('11'):return 'Port' not in p[1]
        if k.startswith(('Engines','Engine accessories')):return n.startswith(('E3','E4'))
        if k.startswith('Main gear bays'):return '–L' not in n
        if k.startswith('Landing gear'):return 'WLG–L' not in n and 'wing roots' not in p[1]
        if k.startswith('09'):
            if n.startswith('Berth ') and 7<=int(n[6:8])<=12:return False
            return 'port impact panels' not in n and not n.startswith('CCRC • carpeting')
        if k.startswith('Cabin • Lavatories'):
            if n.startswith('WC U1L') and n.endswith(('Side panels','Headliner')):return False
            if n.startswith('WC U2L') and n.endswith(('Rear panel','Headliner','Window sill')):return False
            if n.startswith(('WC M','WC U3')) and 'L •' in n and n.endswith(('Portal','Door')):return False
        if n.startswith(('GM12','GM43','GU12','GU22','GU31','GU41')):return False
        if k.startswith('Centre wing'):return 'AGU 1' not in p[-1] and '21   Port' not in p[-1]
        if 'floor & side' in k and n.startswith(('ML','UL')):return False
        if 'Headliners' in k:
            if 'Ceiling' in n or n.startswith(('MLO','ULO','F • Sculpted')):return False
        return True
    v.filter(visible)
    l=v.library('Section returns')
    clip(attached['CCRC • carpeting, end returns, lockers & interphone'],l,'Bunks',[(1,-1.487,1)])
    clip(attached['F • Sculpted pelmets, call keys & reading lamps'],l,'Lamp shelf',[(1,0.,1)])
    clip(attached['WC U1L • Side panels'],l,'Bathroom',[(1,-1.38,1)])
    for n in ('Port • Cut skin','One-piece cabin return • LH','Air data probes • bonding strips • access panels'):
        ob=attached[n]
        clip(ob,l,'Forward',[(0,7.405,-1)])
        clip(ob,l,'Aft',[(0,54.515,1)])
    clip(attached['Port • Cut skin'],l,'Keel',[(0,7.405,1),(0,54.515,-1),(2,2.911,-1)])
    clip(attached['Port • Cut skin'],l,'Crown',[(0,7.405,1),(0,54.515,-1),(2,10.357,1)])
    for tag in ('M','U'):
        for sub in ('Ceiling & curved outboard panels','Ceiling mouldings'):
            clip(attached[tag+' • '+sub],l,'Aisle',[(1,-1.169,1)])
    # Cut edges and curved end cheeks make the wall thickness explicit.
    from skin import lpos
    b=Batch()
    edge=mat('Section • Amber edge','e19a4a',.386,.3)
    rib=mat('Section • Amber return','ac7143',.388,.27)
    for x in (7.405,54.515):
        a,beta=section(x)[1:3]
        from section import angle
        low=angle(x,2.911);high=angle(x,10.357)
        curve=[lpos(x,t,-1) for t in np.linspace(low,high,96)]
        inside=[lpos(x,t,-1,.182) for t in np.linspace(low,high,96)]
        b.grid([curve,inside],rib,rev=x<20)
        b.tube(curve,.019,edge,8)
    for z in (2.911,10.357):
        from section import angle
        pts=[lpos(x,angle(x,z),-1) for x in np.linspace(7.405,54.515,300)]
        inside=[lpos(x,angle(x,z),-1,.157) for x in np.linspace(7.405,54.515,300)]
        b.tube(pts,.019,edge,8);b.grid([pts,inside],rib,rev=z>6)
    b.finish('Wall thickness • port section',l)
    v.add('Broadside',(26.12,-106,20.44),(36.13,0,10.94),w=77.9)
    v.add('Across three decks',(10.1,-54.3,18.86),(28.89,0,6.994),35.8)
    v.add('Cabin section',(22.2,-59.2,14.31),(30.801,0,6.579),w=53)
    v.add('Cabin entrance',(7.05,-20.3,10.157),(12.48,0,6.372),47.8)
    v.add('Forward section',(11.55,-18.477,8.62),(17.196,0,6.224),44.17)
    v.add('Crew compartment',(18.02,-8.355,4.132),(20.14,-.27,4.076),39)
    v.add('Mid section',(21.66,-18.62,8.32),(27.23,0,6.182),41.18)
    v.add('Aft section',(57.919,-19.31,10.65),(47.57,0,6.669),42.57)
    v.finish()


def passenger_plan(level):
    up=level=='U'
    alias='Upper' if up else 'Main'
    id=5 if up else 6
    height=7.9 if up else 5.15
    v=Show(id,alias+' deck',True)
    voids=v.library(alias+' • Section edges')
    def include(o,n,k,p):
        if o.type!='MESH':return False
        if k.startswith('Seats'):return k=='Seats • '+alias
        if k.startswith(alias+' • Cabin floor'):return True
        if k.startswith('Service • Galleys'):return n.startswith('G'+level)
        if k.startswith('Cabin • Lavatories'):return n.startswith('WC '+level) and 'Headliner' not in n
        if k.startswith('Cabin • Partitions'):return p[1].startswith(alias)
        if k.startswith('Stairs'):
            if n.startswith(('F03','F04','M • Raised')):return False
            if n.startswith(('R01','R02','F02')):
                clip(o,voids,level+' stairs',[(2,8.94 if up else 7.59,-1)])
                return False
            if n.startswith(('F01','R03')):return True
            return n.startswith('U •')==up
        if k.startswith('Flight crew') and not up:
            if ('Low • mattress' in n or 'vacuum unit' in n or 'basin,' in n):return True
            if 'passage, doors' in n or 'Low • reading' in n or 'return and lockers' in n:
                clip(o,voids,'Rest',[(2,7.248,-1)])
            return False
        if k.startswith('Flight deck') and not up:
            if 'FD   04' in p[1] or 'Crown header' in n or 'Centre post' in n or 'Aft trim' in n:return False
            if 'Forward pressure shell return' in n:
                clip(o,voids,'Sill',[(2,6.805,-1)])
                return False
            return True
        if k.startswith('02'):
            if n.startswith('One-piece cabin return'):
                clip(o,voids,level+' wall',[(2,height-.158,1),(2,height+1.431,-1)]+([(0,7.385,1)] if up else []))
                return False
            if n.startswith(level) and 'bustle' in n:
                clip(o,voids,level+' • vestibule',[(2,height+1.431,-1)])
                return False
            return n.startswith(level)
        if k.startswith('01'):
            if 'Cut skin' in n:
                clip(o,voids,level+' • sill',[(0,7.424 if up else 5.49,1),(0,56.605,-1),(2,height-.098,1),(2,height+1.431,-1)])
                return False
            if n.startswith(level) and ('plug door' in n or 'Fixed portal' in n):
                clip(o,voids,level+' • door',[(2,height+1.431,-1)])
                return False
            return n.startswith(level) and any(t in n for t in ('rims','panes'))
        return False
    v.filter(include)
    from section import at_z
    b=Batch()
    tag=mat('Section • Enamel cut ring','d59458',.355,.248)
    liner=mat('Section • Floor surround','dee3e7',.438,.18)
    for s in (-1,1):
        ps=[at_z(x,height+1.432,s,-.18) for x in np.linspace(7.424 if up else 5.49,56.605,380)]
        b.tube(ps,.017,tag,9)
        for z in (height-.067,height+1.432):
            rows=[[(x,y,z),(x,y+.16*s,z),(x,y+.168*s,z-.032)] for x,y,_ in [at_z(p[0],z,s,-.182) for p in ps]]
            b.grid(rows,liner,rev=s<0)
    b.finish(alias+' • Plan rail',voids)
    # Neutral inclination across the passenger floor, no camera-dependent annotations.
    x=32.202 if up else 29.454
    v.add(alias+' overhead',(x,-.001,74.16),(x,0,height),w=53.581 if up else 58.609)
    v.add(alias+' balcony',(x-16.88,-22.3,36.09),(x+.867,.033,height+.489),w=52.721 if up else 57.87)
    for key,a,l in ([('First layout',12.22,12.9),('Upper pantry',20.59,12.48),('Business layout',31.111,16.912),('Tail layout',50.191,15.224)]
                    if up else [('Cockpit layout',5.51,9.79),('Premium layout',12.716,14.485),('Economy layout',26.144,14.765),('Aft layout',49.813,16.339)]):
        v.add(key,(a,-.015,36.2),(a,0,height),w=l)
    if up:
        v.add('First suites',(9.735,-4.55,14.776),(14.151,-.15,8.236),32)
        v.add('Aft stair section',(52.686,-2.962,16.414),(55.366,-.055,7.246),36)
    else:
        v.add('Double aisle',(24.835,-7.376,12.76),(28.89,-.53,6.12),31)
        v.add('Emergency aisle',(27.132,-5.22,12.26),(31.319,-.472,6.143),32)
    v.finish()
    return v

def lower_plan():
    v=Show(7,'Lower deck',True)
    def keep(o,n,k,p):
        if o.type!='MESH':return False
        if k.startswith('09'):return 'Roof' not in p[-1]
        if k.startswith('Forward'):return not ('04    Floor' in p[-1] or 'dielectric' in n)
        if k.startswith('Centre'):
            if 'Wing roots' in p[1]:return False
            return not any(t in p[-1] for t in ('Upper','Floor cradles'))
        if 'tanks' in p[-1]:return True
        return False
    v.filter(keep)
    v.add('Lower overhead',(26.79,-.014,39),(26.79,0,3.994),w=55.972)
    v.add('Below the cabin',(12.54,-26.36,26.847),(27.45,0,3.766),w=52.831)
    v.add('Forward freight',(11.52,-.003,20.11),(11.52,0,3.812),w=11.351)
    v.add('Bunk layout',(19.871,-.14,14.433),(19.871,0,3.711),w=8.918)
    v.add('Baggage layout',(47.262,-.001,32.33),(47.262,0,3.314),w=13.346)
    v.add('Freight dollies',(17.933,-4.756,8.281),(11.867,0,3.694),31)
    v.add('Containers',(36.929,6.045,9.699),(43.618,0,3.719),31)
    v.add('Pallet straps',(50.015,-3.451,7.449),(46.759,.038,3.861),31)
    v.finish()
    return v

def decks():
    u=passenger_plan('U');m=passenger_plan('M');b=lower_plan()
    v=Show(4,'Three decks',True,night=True)
    for basis,d,label in [(u,1,'Upper'),(m,0,'Main'),(b,-1,'Lower')]:
        root=v.library(label+' deck')
        for component,sub in basis.libraries.items():
            if component in ('Views','Backdrop'):continue
            empty=bpy.data.objects.new(label+' • '+component,None)
            empty.empty_display_size=.142
            empty.location=(0,d*9.144,d*3.122)
            empty.instance_type='COLLECTION';empty.instance_collection=sub
            root.objects.link(empty)
    v.add('Decks',(29.024,-39.55,54.92),(29.024,0,6.658),w=59.535)
    v.add('Deck plans',(29.024,-.002,66.1),(29.024,0,6.658),w=59.535)
    v.add('Three levels',(-3.728,-55.93,50.891),(31.82,0,6.884),w=72.52)
    v.add('Forward tiers',(16.913,-47,53.62),(17.116,0,6.665),w=53.294)
    v.finish()


def powerplant():
    # Engines 2 and 3 share the same stations but show different disassembly states.
    v=Show(10,'Trent 970 • core',night=True)
    v.filter(lambda o,n,k,p:k=='Engines' and n.startswith('E2  ') and n[4:6] in ('06','07','08','10','11','12','13','14','15','16'))
    v.add('Open rotor',(22.334,-26.003,6.182),(26.871,-14.761,3.257),43.5)
    v.add('Compressor train',(26.61,-22.61,4.14),(27.011,-14.721,3.164),w=8.861)
    v.add('Turbines',(31.416,-19.44,4.743),(27.66,-14.652,3.145),42)
    v.add('Combustor',(28.144,-17.905,4.513),(27,-14.725,3.036),50)
    v.add('Fan boss',(19.43,-16.563,3.423),(23.95,-14.635,3.244),38)
    v.source('Engine core')
    v.finish()

    v=Show(11,'Trent 970 • fan case',night=True)
    def inside(o,n,k,p):
        if not n.startswith(('E2  ','E3  ')):return False
        return k in ('Engines','Engine accessories') and n[4:6] not in ('02','04','05') and 'Inboard vortex chine' not in n
    v.filter(inside)
    v.add('Cowl off',(20.6091,21.93583,4.21841),(24.8917,15.25349,3.03578),44)
    v.add('Oil system',(25.61972,18.85335,3.60142),(24.86429,16.45318,3.22575),43)
    v.add('Sight glass',(24.59308,17.56659,3.65009),(24.86522,16.51322,3.36573),55)
    v.add('Engine control',(23.87412,-18.72853,4.85243),(24.93969,-16.24505,3.79461),42)
    v.add('Gearbox',(23.11996,-15.56814,-1.66387),(24.94787,-14.69475,1.43480),43)
    v.add('Reverser',(30.414,22.966,3.671),(26.03,14.964,3.027),47)
    v.finish()

def spars():
    v=Show(8,'Airframe',False,night=True)
    def keep(o,n,k,p):
        if k.startswith(('11   ','Forward','Tailplane','Section 19','Centre','Main gear','Cabin ventilation')):return 'access markings' not in p[-1] and 'dielectric' not in n
        if k.startswith('Landing gear'):return 'doors' not in n and 'Landing and taxi' not in p[-1]
        if k.startswith('03'):return any(w in p[-1] for w in ('Wing structure','mechanisms','Edge structure','Integral tank fittings'))
        if k.startswith('01') and 'Windshield • bonded frames' in n:return True
        if k.startswith('Flight crew') and n.startswith('Upper avionics'):return True
        if k.startswith('09'):return 'Underfloor structure' in p[-1]
        if k=='Engines':return ('Pylon' in p[-1] or n[4:6] in ('06','07','08','10','11','12','13','14','15','16'))
        return False
    v.filter(keep)
    v.add('Bare airframe',(-24.55,-98.07,63.752),(35.079,0,8.483),49.84,dx=.051,shift=.016)
    v.add('Airframe plan',(36.216,-65.332,93.936),(36.11,0,7.757),w=113.475)
    v.add('Frame elevation',(35.344,-82.657,14.631),(35.354,0,11.347),w=76.302)
    v.add('Frames and stringers',(5.455,-11.241,9.279),(13.314,-1.501,6.903),37)
    v.add('Window doublers',(11.22,-5.875,7.442),(13.176,-3.373,6.576),33.7)
    v.add('Floor beams',(36.827,-.711,6.313),(24.913,-.398,6.421),23)
    v.add('Pressure dome',(50.787,-.218,6.501),(57.1,0,6.235),25)
    v.add('Cockpit framework',(-1.112,-6.49,9.321),(3.657,-.322,5.376),38)
    v.add('Keel tanks',(35.277,-7.622,2.025),(32.567,-1.385,4.572),36)
    v.finish()
    v=Show(9,'Wing structure',True,night=True)
    def retained(o,n,k,p):
        if not (k.startswith('03') and p[1].startswith('Port')):return False
        if 'Flight controls' in p[-1] and ('Spoiler' in n or 'Slat' in n):return False
        if any(m in n for m in ['upper cover','Field, seams','Top blade','Movement caution','Flap track fairing']):return False
        return True
    v.filter(retained)
    v.add('Inside the wing',(2.221,-35.664,55.537),(35.65,-19.3,5.653),40,dx=.031,shift=-.011)
    v.add('Spar caps',(23.5,-17.4,14.1),(33.5,-18.48,6.11),48)
    v.add('Rib lightening holes',(32.67,-22.53,8.666),(35.87,-21.51,6.528),56)
    v.add('Wing from above',(20.1,-21.71,45.83),(35.61,-20.4,6.2),31)
    v.add('Flap carriages',(30.42,-20.38,1.19),(42.331,-17.67,5.674),45)
    v.add('Slat tracks',(26.887,-18.89,6.981),(31.563,-17.784,6.041),37)
    v.add('Spoiler actuator',(40.917,-20.11,7.237),(40.468,-21.276,6.42),39)
    v.add('Electrohydrostatic drive',(43.854,-27.537,7.685),(43.5,-27.354,6.828),37)
    v.add('Control bays',(46.037,-24.497,11.771),(42.092,-24.491,6.676),39)
    v.add('Slat heating',(37.453,-24.049,7.721),(34.029,-21.877,6.721),41)
    v.add('Flap drive',(37.099,-18.513,2.015),(39.69,-17.734,5.68),38)
    v.finish()

def wells():
    v=Show(12,'Landing gear',True,night=True)
    def select(o,n,k,p):
        if k=='Main gear bays':
            if 'Door backs' in n:return False
            if 'WLG–R' in n and n[7:9] in ('03','04','05'):return False
            return True
        if k=='Landing gear':return 'Parked' not in n and 'Landing and taxi' not in p[-1]
        if k.startswith('Forward'):return 'Wheel well' in p[1]
        return False
    v.filter(select)
    v.add('Main trucks',(19.72,14.405,4.399),(35.101,1.319,1.991),51,dx=.09)
    v.add('Steering',(.36,-4.776,2.644),(4.531,0,1.63),31)
    v.add('Wing pintle',(32.025,4.848,2.259),(33.482,6.228,3.707),34,.63)
    v.add('Drag brace',(40.814,3.98,1.24),(38.986,2.733,2.847),42,.67)
    v.add('Main bay',(37.823,-.891,-3.004),(38.155,-2.449,2.373),28,.85)
    v.add('Side stay',(32.789,4.034,1.167),(32.935,5.624,3.681),27,.49)
    v.add('Bogie',(43.807,8.005,.228),(38.097,2.632,1.643),33,.42)
    v.add('Hydraulic lines',(39.906,2.312,1.628),(39.691,1.726,2.464),42,.93)
    v.finish()


def equipment():
    v=Show(13,'Forward equipment',True,night=True)
    v.filter(lambda o,n,k,p:k.startswith('Forward') and 'dielectric' not in n and 'EQ 05    LH' not in p[-1])
    v.add('Avionics',(-2.52,-9.41,5.82),(3.75,0,4.245),43)
    v.add('Weather array',(-3.75,-1.29,4.94),(1,0,4.625),42)
    v.add('Equipment racks',(2.816,-3.527,4.753),(3.715,-1.425,4.508),33)
    v.add('Line replaceable units',(2.845,-2.116,4.544),(3.053,-1.437,4.396),40,.39)
    v.add('Nose gear well',(2.25,-1.94,.085),(3.461,0,3.98),30,.49)
    v.finish()

    v=Show(14,'Centre section',True,night=True)
    def keep(o,n,k,p):
        if not k.startswith('Centre'):return False
        return not any(x in p[-1] for x in ('21   Upper','21   Floor cradles','21   Port')) and 'End frame • Diagonal clips' not in n
    v.filter(keep)
    v.add('Centre wing box',(32.412,-9.7,8.35),(27.77,0,3.759),42)
    v.add('Cross-bracing',(26.617,-3.86,5.226),(26.968,-1.699,3.951),40,.41)
    v.add('Shear ties',(26.55,-4.1,4.18),(27.22,-.3,3.72),39,.63)
    v.add('Packs',(18.94,-8.32,2.6),(23.78,-5.435,4.31),40)
    v.add('Refrigeration',(29.49,-6.29,-.39),(27.136,-1.45,2.174),41,.52)
    v.finish()

    v=Show(15,'Tail compartment',True,night=True)
    def retain(o,n,k,p):
        if 'Tail services' not in k:return False
        return 'access markings' not in p[-1] and ('Port' not in p[-1] or 'hanger' in n)
    v.filter(retain)
    v.add('Tail bay',(59.05,-14.5,9.98),(63.325,0,7.411),40)
    v.add('Auxiliary power',(63.447,-4.524,9.789),(67.239,0,8.055),40,.4)
    v.add('Pitch trim',(56.225,-4.456,8.742),(60.282,0,7.959),34,.41)
    v.add('Starter and gearbox',(64.649,-2.931,9.031),(66.651,.04,8.123),46,.38)
    v.finish()

    v=Show(16,'Tail structure',True,night=True)
    def show(o,n,k,p):
        return k.startswith('Tailplane') and not any(q in n for q in ('Near • Hat','Upper cover','Upper • Hat'))
    v.filter(show)
    v.add('Open tail',(41.92,-37.254,29.272),(63.825,0,14.301),39,dx=.052,shift=.019)
    v.add('Rudder',(78.79,-7.353,19.408),(66.281,0,16.912),25.7)
    v.add('Rudder drive',(65.46,-2.015,15.31),(64.586,0,14.78),45)
    v.add('Upper fin',(61,-5.7,21.5),(65.8,0,18.09),43)
    v.add('Tailplane',(79,23.8,27.8),(65.6,6.6,8.35),32)
    v.add('Trim tank',(65.71,-.115,14.55),(62.948,3.306,7.79),35)
    v.add('Inner elevator',(64.985,2.725,9.599),(65.058,3.143,7.863),49)
    v.add('Surge bay',(63.417,4.88,10.38),(63.38,4.92,7.75),44)
    v.finish()


def servicing():
    """Parked aircraft with all cargo doors and four entry doors open.
    Leaf positions approximate Airbus AC 2-7-0 sheets 4–8.
    """
    from section import half,at_z
    from outlines import door,CARGO
    from kinematics import transform
    v=Show(19,'Boarding and loading',False)
    v.s.collection.children.unlink(soft)
    v.s.world=master.world
    for c in master.collection.children:
        if c.name in ('Studio • Sun & sky','Studio • Apron'):v.s.collection.children.link(c)
    moving=('M1L','M2L','U1L','M5R','C1','C2','C3')
    v.filter(lambda o,n,k,p:o.get('leaf_id') not in moving)
    leaves=v.library('Open doors')
    arms=v.library('Hinges and trunnions')
    def shift(key,mat):
        for o in paths:
            if o.get('leaf_id')!=key:continue
            clone=o.copy();clone.name='Open • '+o.name
            leaves.objects.link(clone)
            clone.matrix_world=mat@o.matrix_world
            clone['Source object']=o.name
    for door_id in moving:
        b=Batch()
        mat=transform(door_id,1.)
        shift(door_id,mat)
        if door_id=='C3':
            import hatch
            hatch.linkage(b,mat)
        elif door_id[0]!='C':
            s=-1 if door_id[2]=='L' else 1
            x,z,w,h=door(door_id[0],int(door_id[1])-1)
            k=door_id[0]=='U'
            # Forged gooseneck arm, pivot boss, nested strut and two small
            # guide links. Independently selectable for close-ups.
            for j,h0 in enumerate([-.264,.372]):
                scale=1 if j==0 else .44
                a0=Vector(at_z(x-w*.476,z+h0,s,-.102))
                b0=a0+Vector((.122,.023*s,.04))
                q=mat@Vector(at_z(x-.134,z+h0,s,-.265))
                c0=Vector((b0.x-.091,q.y-.108*s,q.z+.024))
                k0=q+Vector((.272,-.038*s,.009))
                zz=Vector((0,0,.113*scale))
                for u,vv in [(a0,b0),(b0,c0),(c0,k0),(k0,q)]:
                    b.beam(u,vv,.078*scale,.151*scale,P.white2,.014*scale,hint=(0,0,1))
                    b.beam(u+zz*.48,vv+zz*.48,.081*scale,.012*scale,P.sill,.004*scale,hint=(0,0,1))
                for t in (a0,b0,c0,k0,q):
                    for low,high,r,m in [(-.75,.75,.054,P.white),(-.86,-.75,.058,P.al),(.75,.86,.058,P.al),(.86,.939,.031,P.trim)]:
                        b.cylinder(t+zz*low,t+zz*high,r*scale,m,18)
                if j==0:
                    a=a0+zz*.976;d=c0+zz*.996
                    b.cylinder(a,a.lerp(d,.64),.034,P.trim)
                    b.cylinder(a.lerp(d,.62),d,.018,P.nickel)
                    for f in (.055,.177,.594):b.ring(a.lerp(d,f),d-a,.035,.005,P.al,16,6)
            # A wide aluminium threshold follows the fuselage flare.
            floor=7.902 if k else 5.152
            run=np.linspace(x-.493,x+.493,17)
            b.grid([[(f,s*(half(f,floor)-d),floor+offset) for d,offset in ((.035,.001),(.364,.003),(.367,-.017),(.036,-.018))] for f in run],P.al,True,s=False,rev=s>0,cap=True)
            for xx in np.linspace(x-.48,x+.48,18):
                b.cylinder((xx,s*(half(xx,floor)-.059),floor+.004),(xx,s*(half(xx,floor)-.337),floor+.005),.0035,P.ink,8)
        else:
            i=int(door_id[1])-1
            x,lo,w,h=CARGO[i];z=lo+h
            for d in (-1,1):
                for v0 in (.373,.124):
                    xx=x+d*v0*w
                    y=half(xx,z)
                    p=Vector((xx,y-.095,z-.034))
                    q=mat@Vector((xx,y-.098,z-.054))
                    u=p.lerp(q,.344)+Vector((0,.012,.08));r=(q-p).normalized()
                    for stride in (-1,1):
                        l=Vector((stride*.057,0,0))
                        b.beam(p+l,u+l,.045,.089,P.al,.008)
                        b.beam(u+l,q+l,.042,.08,P.trim,.008)
                    for t in (p,q,u):
                        for l0,l1,rad,m in [(-.095,.095,.044,P.trim),(-.103,-.092,.029,P.nickel),(.092,.103,.029,P.nickel)]:
                            b.cylinder(t+Vector((l0,0,0)),t+Vector((l1,0,0)),rad,m,16)
                    b.cylinder(p,p.lerp(q,.634),.031,P.trim)
                    b.cylinder(p.lerp(q,.62),q,.017,P.nickel)
                    b.tube([p,(xx-.084,y+.045,z+.054),(xx-.124,u.y,u.z+.021),q-Vector((.091,.083,0)),q],.011,P.gasket,9)
            # The fixed transfer sill catches light under the cargo canopy.
            for d in (-1,1):
                xx=x+d*w*.452
                p=Vector((xx,half(xx,z-.265)-.083,z-.265))
                a=mat@Vector((xx,half(xx,z-.364)-.176,z-.364))
                b.cylinder(p,p.lerp(a,.578),.038,P.al,18)
                b.cylinder(p.lerp(a,.564),a,.022,P.nickel,18)
                b.cylinder(p,p.lerp(a,.106),.041,P.trim,20)
                for u in [p,a]:
                    b.cylinder(u-Vector((.057,0,0)),u+Vector((.057,0,0)),.04,P.trim,18)
        b.finish(door_id+' • Articulated supports and threshold',arms)
    area('Baggage transfer light',(51.213,3.825,2.053),(51.08,.857,4.114),1.41,94,arms,(1.,.945,.879),.819)
    v.add('At the stand',(-10.321,-28.379,8.05),(14.361,-3.242,6.722),52,.17)
    v.add('Boarding door',(8.215,-8.742,6.557),(5.918,-2.62,6.27),42,.18)
    v.add('On the threshold',(6.63,-3.911,6.541),(7.247,-.687,6.462),22,.57)
    v.add('Upper entrance',(22.63,-8.226,9.847),(20.583,-3.167,8.876),36,.31)
    v.add('Door carriage',(6.677,-2.468,6.68),(5.372,-3.026,6.315),25,.93)
    v.add('Service side',(-16.79,31.861,6.112),(12.079,2.411,4.619),53,.17)
    v.add('Forward cargo door',(7.718,10.116,2.071),(11.658,3.717,4.334),34,.63)
    v.add('Loading sill',(11.238,5.587,4.214),(11.674,1.857,3.88),27,.88)
    v.add('Aft freight',(53.453,10.708,2.837),(48.37,3.146,4.134),43,.54)
    v.add('Inside the hold',(48.035,-1.23,4.131),(48.063,3.315,4.123),30,.14)
    v.add('Bulk hatch',(52.28,5.544,1.678),(51.083,1.833,3.542),55,.88)
    v.add('Luggage net',(51.479,1.795,3.687),(50.875,.563,4.038),23,.9)
    v.finish()


def primary():
    master.name='01   A380-841 • D-AIMK'
    attached['Plan'].data.ortho_scale=150.
    attached['Aerial'].data.lens=43.2
    attached['Nose quarter'].data.lens=44.5
    attached['Port door'].data.lens=39.3
    attached['Flight windows'].data.lens=81.
    route=[
        'Hero','Runway','Flight line','Aerial','Taxi','Starboard','Portrait','Tail quarter','Approach','Nose quarter','Radome','Flight windows','Fuselage',
        'Port door','Boarding','Entrance','Stairs','Landing','Welcome','First entrance','Saloon','First','Suite','First window','First washroom','Vanity',
        'Coffee','Ovens','Business','Business aisle','Cabin lights','Jumpseats','Rear cabin','Aft landing','Aft stair',
        'Aisle 84','Standard lavatory','Accessible','Cabin bags','Seat 71A','Economy','Economy aisle','Main panorama','Aisle 64','Carts',
        'Premium','Premium aisle','Flight deck','Captain','Overhead','Sidestick','Thrust quadrant','Observer seats','Flight corridor','Pilot berth','Crown berth','Pilot lavatory',
        'Ladder','Crew rest','Bunk','LD3','Pallet','Baggage','Nose gear','Fan','Trent 970','Wing gear','Body gear','Tracks','Tail','Behind','Apron','Arrival']
    cams=[attached[n] for n in route]
    lens=bpy.data.collections['Views • Camera tour']
    for name,eye,target,f,ev in [
        ('Window surround',(9.211,-4.432,6.382),(9.199,-3.436,6.193),37,.19),
        ('Painted fasteners',(8.169,-3.953,6.051),(7.949,-3.346,6.213),34.2,.24),
        ('Door handle',(6.129,-3.927,6.555),(6.468,-3.019,6.398),34.6,.18),
        ('Stepped cockpit glazing',(-.234,-3.415,7.595),(2.513,-1.233,7.08),43,.26),
        ('Upper windows',(22.647,-4.867,9.61),(24.125,-2.759,8.955),53,.26),
        ('Registration',(46.479,-10.712,5.144),(47.122,-3.431,5.614),48,.25),
        ('Reverse view',(87.114,10.627,8.925),(66.951,0,9.818),42,.19),
    ]:
        c=rig.camera(lens,name,eye,target,f)
        c['exposure']=ev
        cams.append(c)
    tour(master,cams)

def more():
    v=Show(17,'Cabin air and cooling',night=True)
    v.filter(lambda o,n,k,p:k.startswith('Centre') and not p[1].startswith('Section 21'))
    v.add('Climate systems',(17.364,-14.175,15.892),(26.226,-.485,3.158),45)
    v.add('Cooling plant',(27.545,-.001,-22.416),(27.545,0,2.561),ev=.52,w=14.462)
    v.add('Air generation unit',(19.923,-6.294,5.488),(23.73,-5.063,4.231),38,.22)
    v.add('Coolant loops',(31.177,-3.589,4.377),(28.445,-1.605,2.008),43,.29)
    v.add('Belly heat exchangers',(24.616,-3.484,-.317),(27.984,-1.447,2.086),39,.49)
    v.finish()

    v=Show(18,'Flight crew and nose section',night=True)
    c=v.library('Nose section edges')
    def include(o,n,k,p):
        if k.startswith('Forward'):
            return 'dielectric' not in n and 'EQ 05    LH' not in p[-1]
        if k.startswith('Flight crew'):
            if n.startswith('Pilot rooms • passage'):
                clip(o,c,'Rooms',[(1,-1.417,1)])
                return False
            if 'crown vault' in n:
                clip(o,c,'Crown',[(1,-.027,1),(2,8.52,-1)])
                return False
            if 'High • reading' in n or 'Low • reading' in n:
                clip(o,c,'Rest equipment',[(0,4.646,1)])
                return False
            return True
        if k.startswith('Flight deck'):
            if 'Forward pressure shell return' in n:
                clip(o,c,'Flight deck',[(1,0.,1)])
                return False
            return True
        if 'Flight deck frames' in p:return n.startswith('Starboard')
        if k.startswith('01') and 'Starboard' in p[1] and n.startswith('Windshield'):return True
        return False
    v.filter(include)
    v.add('Nose section',(-.478,-12.753,8.666),(3.471,-.124,5.932),37)
    v.add('Crew spaces',(1.062,-6.277,9.999),(4.167,-.073,6.809),32)
    v.add('Forward crown',(3.129,-2.007,10.157),(4.674,.06,8.031),29)
    v.add('Upper electronics',(6.704,-2.254,9.515),(6.199,-.631,8.695),38)
    v.add('Panel installation',(3.835,-3.625,7.867),(2.711,.094,6.765),37)
    v.add('Pressure floor',(2.488,-6.228,5.396),(3.481,.175,5.57),36)
    v.finish()


def sections():
    """Short transverse modules. Whole fittings remain linked to the aircraft."""
    from skin import lpos
    from section import half,angle
    v=Show(20,'Cross sections',night=True)
    lozenge=mat('Section • Honeycomb','afa88b',.448,.12)
    edge=mat('Section • Amber edge','e19a4a',.386,.3)
    coords={}
    for o,p in paths.items():
        if p[0].startswith(('Studio','Views','03','04','05','06','Main gear','Landing','Engines','Engine accessories','Forward','Tailplane','Flight','Section 19')):continue
        if o.type=='MESH':
            corners=np.array([tuple(o.matrix_world@Vector(a)) for a in o.bound_box])
            coords[o]=[corners.min(0),corners.max(0)]
        if o.type=='LIGHT':coords[o]=[o.location,o.location]
    for x0,x1,y,name in [(12.45,15.657,12.602,'A • First and Premium'),(24.064,27.816,0.,'B • Business and Economy'),(49.605,52.988,-12.602,'C • Rear cabins')]:
        c=v.library(name)
        moved=Matrix.Translation((-x0,y,0.))
        for o,(low,high) in coords.items():
            if low[0]>=x1 or high[0]<=x0 or low[1]>3.57 or high[1]<-3.57:continue
            if paths[o][0].startswith('Centre') and not paths[o][1].startswith('Section 21'):continue
            if paths[o][0].startswith('Cabin • Partitions') and x0>20:continue
            inside=low[0]>x0-.008 and high[0]<x1+.008
            if 'Seats •' in paths[o][0]:
                if (low[0]+high[0])*.5<x0 or (low[0]+high[0])*.5>x1:continue
                inside=True
            if inside or o.type=='LIGHT':
                child=o.copy();c.objects.link(child);child.name=name[0]+' • '+o.name
            else:
                child=clip(o,c,name[0],[(0,x0,1),(0,x1,-1)])
                if not child:continue
            child.matrix_world=moved@o.matrix_world
            child['Source object']=o.name
        b=Batch()
        for x in [x0,x1]:
            for s in (-1,1):
                def q(t,depth=0.):
                    p=lpos(x,t,s,depth)
                    return (p[0]-x0,p[1]+y,p[2])
                arc=np.linspace(-pi/2,pi/2,163)
                b.grid([[q(t,depth) for t in arc] for depth in (0,.174)],lozenge,rev=(x==x0)==(s<0))
                b.tube([q(t) for t in arc],.017,edge,9)
                b.tube([q(t,.176) for t in arc],.011,P.sill,8)
            for z0 in [5.15,7.9]:
                a=half(x,z0)-.16
                b.box((x-x0,y,z0-.085),(.037,a*2,.146),lozenge)
                b.box((x-x0,y,z0-.018),(.048,a*2,.035),P.al,.005)
                b.box((x-x0,y,z0-.151),(.043,a*2,.012),P.trim)
                for yy in np.arange(-a+.083,a-.057,.31):
                    b.box((x-x0,y+yy,z0-.084),(.041,.045,.112),P.al)
        # A removable neutral backing reveals the cabin depth from straight
        # on. It belongs to the exhibit only, never the main assembly.
        rim=[(x1-x0+.007,y+q[1],q[2]) for s in (1,-1) for q in (
            lpos(x1,t*s,s,.121) for t in np.linspace(-pi/2,pi/2,109,endpoint=False))]
        b.poly(rim,P.wall,False,rev=True)
        b.finish(name+' • Exposed laminates',c)
    v.add('Cross sections',(-32.71,-.005,8.86),(1.528,.015,6.615),w=35.755)
    v.add('Three stations',(-22.284,-12.616,18.145),(1.487,0,6.496),w=32.176)
    for name,y in [('First over Premium',12.602),('Above the centre box',0.),('Economy over baggage',-12.602)]:
        v.add(name,(-34.63,y,7.863),(1.,y,6.515),w=16.72,ev=.445)
    v.add('Cut barrel',(-10.741,8.22,10.273),(1.24,12.606,6.56),26,.379)
    v.add('Rows 10 and 66',(-4.75,.335,8.48),(.397,0.,7.737),21,.598)
    v.add('Two cabins',(-4.54,-12.545,7.779),(.954,-12.61,7.774),20.75,.625)
    v.finish()

def orthographic():
    v=Show(21,'Orthographic views',False)
    v.filter(lambda o,n,k,p:True)
    v.source('Profile');v.source('Front');v.source('Plan')
    v.add('Starboard profile',(36.4,164,12.05),(36.4,0,12.05),w=79)
    v.add('Belly view',(36.4,.001,-130),(36.4,0,0),w=150.,ev=.96)
    v.add('Rear view',(158,-.003,12.05),(36.4,0,12.05),w=85.)
    v.add('Horizon plan',(36.4,-121,105),(36.4,0,6.003),w=101.41)
    v.finish()


def deployment():
    import sys,deployed
    deployed.build(sys.modules[__name__])


def ventilation():
    v=Show(23,'Cabin services • separated decks',night=True)
    def select(o,n,k,p):
        if k.startswith('Cabin ventilation'):return True
        if k.startswith(('Upper • Headliners','Main • Headliners')):
            return 'Ceiling &' in n or 'Ceiling mouldings' in n or 'Cross-aisle lamps' in n or 'Services' not in n
        if k.startswith('Seats •'):return True
        if k.startswith(('Main • Cabin floor','Upper • Cabin floor')):
            return n[0] in 'MU' and n[1]==' '
        if k.startswith('Service • Galleys'):return True
        if k.startswith('Cabin • Lavatories'):return True
        return False
    field=bpy.data.collections.new('23 • Lowered main deck • fittings')
    lowered=bpy.data.objects.new('Lowered main deck',None)
    lowered.instance_type='COLLECTION';lowered.instance_collection=field
    lowered.location=(0,0,-1.546);lowered.empty_display_size=.061
    v.library('Main deck display').objects.link(lowered)
    def include(o,n,k,p):
        if not select(o,n,k,p):return False
        if 'Main' in k or (k.startswith('Cabin ventilation') and p[1].startswith('Main')) or n.startswith(('GM','WC M')):
            field.objects.link(o);return False
        return True
    v.filter(include)
    v.add('Above the cabin',(16.71,-15.218,16.498),(28.818,-.024,9.472),30)
    v.add('Supply trunks',(24.043,-2.698,12.668),(27.124,-.18,10.45),41,-.093)
    v.add('Cable trays',(25.49,-.572,10.966),(26.101,-.29,10.387),42,-.19)
    v.add('Upper branches',(37.081,-1.336,11.027),(36.406,-.566,10.364),41,-.125)
    v.add('Main deck services',(25.745,-3.117,7.472),(27.029,-1.317,6.097),35,.68)
    v.add('Interdeck',(22.945,-7.469,7.759),(26.565,-.247,6.944),40,.215)
    v.finish()
