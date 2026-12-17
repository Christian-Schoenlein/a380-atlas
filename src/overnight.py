"""Lighting console for a linked A380 at night. All changes to the aircraft's
finishes are local object material slots. No linked geometry is modified."""
import bpy,math,os,sys,hashlib
import numpy as np
from pathlib import Path
from math import *
from mathutils import Vector as V,Matrix
from studio import Batch,collection,mat,srgb,ASSET
import illumination,air_study,rig

ROOTS=['01    Aircraft • Cruise','02    Nose gear • Forward fold','03    Main gear • Wheels up']
gold=(1.,.471,.139)
soft=(1.,.745,.458)
custom={
 'First':(.081,1.,'First Class coves'),
 'Business':(.049,1.,'Business Class overhead strips'),
 'Premium':(.065,1.,'Premium Economy coves'),
 'Economy':(.046,1.,'Both Economy cabins'),
 'Sidewalls':(.052,1.,'Cool outboard wall wash'),
 'Stairs':(.22,1.,'Stair treads and entries'),
 'Galleys':(.29,1.,'Service work lights'),
 'Signs':(.34,1.,'Aisle guides, signs and door lights'),
 'Reading':(1.,2.,'Multiplier on 509 ceiling and eight wall lamps'),
 'Roses':(.83,2.,'Spotlights above all eight First Class roses'),
 'Screens':(.76,2.,'Brightness of the active passenger displays'),
 'Flight deck':(.125,1.,'Panel flood, table and floor lights'),
 'Instruments':(.53,2.,'Flight instruments and internal backlights'),
 'Tail':(.82,2.,'Logo lights on both horizontal stabilisers'),
 'Navigation':(.74,2.,'Port, starboard and white lights'),
 'Beacons':(.54,2.,'Red upper and lower beacon intensity'),
 'Wing lights':(.0,1.,'Fixed inspection lights on the fuselage'),
 'Moon':(1.,2.,'Exterior key light'),
 'Sky':(1.,2.,'Night environment intensity'),
}
def control(obj,k,level,hi,desc):
    obj[k]=float(level)
    obj.id_properties_ui(k).update(min=0.,max=float(hi),soft_min=0.,soft_max=float(hi),step=1.,precision=3,description=desc,default=float(level))
def console():
    global master,display
    c=collection('00    Lighting controls')
    c.color_tag='COLOR_03'
    master=bpy.data.objects.new('A380   |   Cabin and flight lighting',None)
    c.objects.link(master)
    master.empty_display_size=.15
    master.location=(11.75,0,9.45)
    for k,v in custom.items():control(master,k,*v)
    display=collection('05    Passenger reading lights')
    display.color_tag='COLOR_05'
    return master
def driver(o,path,channel,power,local=None,ix=None):
    f=o.driver_add(path) if ix is None else o.driver_add(path,ix)
    d=f.driver;d.type='SCRIPTED'
    def add(key,holder,k):
        v=d.variables.new();v.type='SINGLE_PROP';v.name=key
        v.targets[0].id=holder
        v.targets[0].data_path='["'+k+'"]'
    add('a',master,channel)
    if local:add('b',local,'Dimmer')
    d.expression=f'a*{float(power):.7g}'+('*b' if local else '')
    return d

def luminaire(col,name,power,loc,channel,color=soft,r=.012,aim=None,size=.32,softness=.55,local=None):
    data=bpy.data.lights.new(name,'POINT' if aim is None else 'SPOT')
    ob=bpy.data.objects.new(name,data)
    col.objects.link(ob)
    ob.location=V(loc)
    data.color=color
    data.energy=power
    data.shadow_soft_size=r
    if aim is not None:
        aim=V(aim)
        direction=aim-V(loc)
        ob.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
        data.spot_size=2*atan(size/direction.length)
        data.spot_blend=softness
        data.show_cone=False
        ob['Aim']=tuple(aim)
    if local is not None:control(ob,'Dimmer',local,1.,'0  Off   ·   1  Full reading light')
    driver(data,'energy',channel,power,ob if local is not None else None)
    return ob

def zone(x,z):
    if z<7.9:return 'Premium' if x<16.45 else 'Economy'
    return 'First' if x<18 else 'Business' if x<49.28 else 'Economy'

def cabin_lamp(ob):
    loc=ob.matrix_world.translation
    if 'Side wash' in ob.name:k,clr='Sidewalls',(.491,.651,1.)
    elif 'Cove' in ob.name:
        k=zone(loc.x,loc.z)
        clr={'First':(1.,.425,.128),'Business':(1.,.581,.312),'Economy':(1.,.650,.425),'Premium':(1.,.57,.246)}[k]
    elif ob.name.startswith('FD '):k,clr='Flight deck',(1.,.62,.4)
    elif ob.name.startswith('WC '):k,clr='Galleys',(1.,.711,.482)
    elif ob.name.startswith(('F0','R0')) or 'tread' in ob.name.lower() or 'stair' in ob.name.lower():k,clr='Stairs',soft
    else:k,clr='Galleys',None
    cp=ob.copy();cp.data=ob.data.copy()
    cp.data.name='Night • '+ob.data.name
    if clr:cp.data.color=clr
    driver(cp.data,'energy',k,ob.data.energy)
    return cp
def emitting(m):
    if not m or not m.use_nodes:return
    shader=m.node_tree.nodes.get('Principled BSDF')
    if shader:
        value=shader.inputs.get('Emission Strength')
        if value and value.default_value>0:return shader

def panel_code(o):
    code=o.get('seat_id',o.get('Facing seat',''))
    if code in ('1A','1G','12A','11A','10A','10D','53D','71A','70A','70B','74C','76B','92A','95D','98G'):return 'north-atlantic'
    if code in ('1D','2K','12C','21C','53E','71B','69A','72F','79K','95G'):return 'moon-clock'
    h=int.from_bytes(hashlib.sha256(o.name.encode()).digest()[:2],byteorder='little')%100
    return 'asleep' if h<72 else 'moon-clock' if h<81 else 'north-atlantic' if h<97 else 'summit'

class Finishes:
    def __init__(self):
        self.by={};self.art={}
    def change(self,ob,m):
        shader=emitting(m)
        if not shader:return None
        name=m.name
        sr=shader.inputs['Emission Strength'].default_value
        k,val,rgb,picture='Signs',sr,None,None
        if name.startswith('FD ·'):k='Instruments'
        elif name.startswith('Galley') or name.startswith('LD •') or name.startswith('Lav •'):k='Galleys'
        elif 'IFE •' in name:
            picture=panel_code(ob)
            k='Screens'
            val=.526 if picture!='summit' else .112
        elif 'Sill lighting' in name or 'Step LEDs' in name:k='Stairs';val=sr*.75
        elif 'Status LED' in name or 'Photoluminescent track' in name:val=sr*.61
        elif 'Cove light' in name or 'Light guide' in name:
            if ob.name.startswith('F •'):k,val,rgb='First',sr*1.41,'ffbc69'
            else:k,val,rgb=('Economy' if ob.name.startswith('M') else 'Business'),sr*1.34,'ffd09b'
        elif name=='Lamp • Quartz':
            if 'Hinge detailing' in ob.name:k,val='Tail',11.
            elif 'tip fence' in ob.name:k,val='Navigation',6.
            elif 'tailpipe' in ob.name or 'Fin' in ob.name:k,val='Navigation',16.
            elif 'aerials' in ob.name:k,val='Wing lights',6.
            elif ob.name.startswith('F •'):k,val,rgb='First',1.18,'ffc58a'
            else:k,val,rgb='Galleys',.696,'ffcc94'
        elif name.startswith('Nav •'):k,val='Navigation',78.
        elif name.startswith('Beacon'):k,val='Beacons',40.
        elif name.startswith('A380 • Bulb'):k,val='Wing lights',6.
        elif 'Lightboxes' in name:val=sr*.415
        elif 'Backlit crane' in name:val=sr*.62
        key=(m.name,k,round(val,3),rgb,picture)
        if key in self.by:return self.by[key]
        new=m.copy()
        new.name= ('IFE • '+picture if picture else 'Night • '+k+' • '+name)
        nodes=new.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        if rgb:bs.inputs['Emission Color'].default_value=(*srgb(rgb),1.)
        s=bs.inputs['Emission Strength']
        if picture=='asleep':
            for socket in ('Base Color','Emission Color'):
                port=bs.inputs[socket]
                for link in list(port.links):new.node_tree.links.remove(link)
                port.default_value=(.0015,.0029,.0054,1.)
            bs.inputs['Roughness'].default_value=.194
            s.default_value=0.
            new.diffuse_color=(.004,.008,.014,1.)
        else:
            if picture in ('moon-clock','north-atlantic'):
                if picture not in self.art:
                    art=bpy.data.images.load(str(ASSET/'night'/(picture+'.png')),check_existing=True)
                    art.pack();self.art[picture]=art
                next(n for n in nodes if n.type=='TEX_IMAGE').image=self.art[picture]
                new.diffuse_color=(.016,.052,.082,1.)
            s.default_value=val
            driver(s,'default_value',k,val)
        self.by[key]=new
        return new
    def apply(self,o):
        if o.type=='LIGHT':return cabin_lamp(o)
        if o.type!='MESH':return o
        new=None
        for i,slot in enumerate(o.material_slots):
            m=self.change(o,slot.material)
            if not m:continue
            if new is None:
                new=o.copy()
                new['Overnight source']=o.name
            new.material_slots[i].link='OBJECT'
            new.material_slots[i].material=m
        return new or o

def clone(roots):
    finishes=Finishes()
    copy={}
    def step(c,p):
        n=collection(c.name,p)
        n.color_tag=c.color_tag
        n.hide_render=c.hide_render;n.hide_viewport=c.hide_viewport
        for obj in c.objects:
            if obj not in copy:copy[obj]=finishes.apply(obj)
            n.objects.link(copy[obj])
        for child in c.children:step(child,n)
        return n
    for c in roots:step(c,bpy.context.scene.collection)
    bpy.context.view_layer.update()
    print('Aircraft',len(copy),'objects,',sum(o!=q for o,q in copy.items()),'dimmable copies,',len(finishes.by),'modified finishes',flush=True)
    return {o.name:q for o,q in copy.items()}


def glass(col):
    # The alpha channel of each object controls its own lit lens. A single
    # pair of meshes and one material serve all 525 positions.
    ma=mat('Night • Reading lens','f6e2b9',.147,.198,emit=3.,coat=.34)
    nt=ma.node_tree
    bs=nt.nodes.get('Principled BSDF')
    info=nt.nodes.new('ShaderNodeObjectInfo');info.location=(-534,-313)
    gain=nt.nodes.new('ShaderNodeMath');gain.operation='MULTIPLY';gain.location=(-281,-321)
    gain.inputs[1].default_value=15.
    nt.links.new(info.outputs['Alpha'],gain.inputs[0]);nt.links.new(gain.outputs[0],bs.inputs['Emission Strength'])
    g=Batch()
    g.ball((0,0,0),(.0059,.0059,.0013),ma,16,5)
    ob=g.finish('LED • Lens template',col);mesh=ob.data
    bpy.data.objects.remove(ob,do_unlink=True)
    return mesh
def equip(source):
    upper=collection('Upper • Individual passenger lights',display)
    main=collection('Main • Individual passenger lights',display)
    extra=collection('First • Flowers and adjustable reading lamps',display)
    mods=collection('Forward stair • Supplemental service units',display)
    meshes=collection('Reading • Mounted lenses',display)
    spare=glass(meshes)
    # First centre row on the lower deck is tucked under the stair.
    # Rotate the fittings with the cladding using its actual gradient.
    for sign,bank in [(-1,'MLC'),(1,'MRC')]:
        k=bank+' • Services 52'
        ob=source[bank+' • Services 53'].copy();ob.name=k
        if 'Overnight source' in ob:del ob['Overnight source']
        mods.objects.link(ob)
        ob.matrix_world=Matrix(illumination.stair_mount(sign))
        source[k]=ob
    bpy.context.view_layer.update()
    units={n:np.array(o.matrix_world) for n,o in source.items() if ' • Services ' in n}
    seats={o['seat_id']:(np.array(o.matrix_world),o['travel_class']) for o in source.values() if 'seat_id' in o}
    readings=illumination.lamps(seats,units)
    extras=illumination.accents(seats)
    # The lamp housing cantilevers from the top of the forward suite panel.
    bronze=mat('Night • Satin champagne','c5b29d',.29,.649,coat=.29)
    ceramic=mat('Night • Ivory inserts','ede4d9',.38,coat=.23)
    zinc=mat('Night • Recess lining','161827',.32,.68)
    mount=Batch()
    on=set('1D 2A 10A 11D 15K 18C 20G 21H 24A 50A 52E 54C 57H 61G 63K 65C 68H 71A 73J 76D 79G 81K 83C 86H 89B 92D 94K 95H 97A 99E'.split())
    assert on<=set(seats),on-set(seats)
    def lens(obj,p,k,holder,scale=1.,normal=(0,0,-1)):
        o=bpy.data.objects.new('Lens • '+k,spare);meshes.objects.link(o)
        o.location=V(p)
        o.scale=(scale,scale,1.)
        o.rotation_euler=V(normal).to_track_quat('Z','Y').to_euler()
        driver(o,'color',holder,1.,obj if obj and 'Dimmer' in obj else None,3)
        return o
    for code,(a,b,unit) in readings.items():
        zone_name=seats[code][1]
        power=np.linalg.norm(a-b)**2*7.42
        row=upper if seats[code][0][2,3]>7. else main
        obj=luminaire(row,code+' • Reading',power,a,'Reading',soft,.009,b,.226,.64,1. if code in on else 0.)
        obj['Station']=unit
        obj['Place']=code
        n=units[unit][:3,2] if unit in units else np.array((0,0,1.))
        lens(obj,a+n*.0019,code,'Reading',1.68 if zone_name=='First' else 1.,-n)
    for k,(a,b,code) in extras.items():
        rose='Rose' in k
        size=.089 if rose else .249
        power=np.linalg.norm(a-b)**2*(35.3 if rose else 8.6)
        name='Roses' if rose else 'Reading'
        ob=luminaire(extra,k,power,a,name,(1.,.693,.315) if rose else soft,.006,b,size,.68,None if rose else float(code in ['1A','2G']))
        ob['Place']=code
        if rose:
            x,y,z=a
            mount.box((x-.212,y,z-.076),(.026,.054,.072),bronze,.008,seg=3)
            mount.box((x-.198,y,z-.064),(.012,.036,.048),zinc,.004,seg=2)
            mount.box((x-.204,y,z-.011),(.015,.028,.092),bronze,.004,seg=2)
            mount.box((x-.102,y,z+.031),(.228,.026,.014),bronze,.004,seg=2)
            mount.box((x-.098,y,z+.039),(.198,.021,.005),ceramic,.002,seg=2)
            mount.cylinder((x,y,z+.039),(x,y,z+.007),.021,bronze,36,.024)
            mount.cylinder((x,y,z+.006),(x,y,z+.003),.0219,zinc,28)
            mount.ring((x,y,z+.005),(0,0,1),.0226,.0023,bronze,28,8)
            lens(ob,(x,y,z+.002),k,name,2.38)
        else:
            side=1 if code[-1] in 'DK' else -1
            lens(ob,a+np.array((0,side*.003,0)),k,name,2.78,(0,-side,0))
    mount.finish('First • Flower spotlights and satin brackets',extra)
    print('Reading circuits',len(readings),'on',len(on),'accents',len(extras),flush=True)

def cluster_points(ob,material):
    """Use the bounds of the glazed inserts after the loaded wing deformation."""
    me=ob.data
    index=next(i for i,slot in enumerate(me.materials) if slot and slot.name==material)
    v=set()
    for face in me.polygons:
        if face.material_index==index:v.update(face.vertices)
    p=np.array([ob.matrix_world@me.vertices[i].co for i in v])
    assert len(p)>0,ob.name
    return p
def centre(coords):return (coords.min(axis=0)+coords.max(axis=0))*.5
def external(source):
    c=collection('06    Navigation, recognition and logo lighting')
    c.color_tag='COLOR_01'
    for sign,mark,part,material in [(-1,'L','Port','Nav • Ruby'),(1,'R','Starboard','Nav • Emerald')]:
        ob=source[mark+' • Wingtip fence, nav lens & strobe']
        nav=centre(cluster_points(ob,material))
        white=centre(cluster_points(ob,'Lamp • Quartz'))
        luminaire(c,part+' • Navigation',5.65,nav+np.array((-.049,.124*sign,.036)),'Navigation',
                  (1.,.001,.005) if sign<0 else (.001,1.,.383),.077)
        luminaire(c,part+' • White tip light',1.68,white+np.array((.06,.062*sign,0)),'Navigation',(.871,.931,1.),.053)
        body=source[part+' • Hinge detailing & logo lamp']
        mount=centre(cluster_points(body,'Lamp • Quartz'))
        # Aim at the middle of the circular crane decal on each side.
        luminaire(c,part+' • Logo flood',294.,mount+np.array((0,0,.043)),'Tail',(.956,.968,1.),.085,
                  (66.21,.41*sign,17.13),5.41,.532)
    luminaire(c,'Tail • White position',3.65,(70.573,0,8.898),'Navigation',(.861,.915,1.),.047)
    top=source['Blade aerials, SATCOM, Wi-Fi fairing, strobes & sensors']
    beacons=cluster_points(top,'Beacon • vermilion')
    for j,x in enumerate((24.558,25.107,23.553)):
        pts=beacons[np.abs(beacons[:,0]-x)<.165]
        p=centre(pts)
        side=1. if p[2]>8 else -1.
        luminaire(c,'Red beacon • %02d'%(j+1),9.2,p+np.array((0,0,.079*side)),'Beacons',(1.,.007,.003),.044)
    probes=cluster_points(top,'Lamp • Quartz')
    for sign in (-1,1):
        for j,x in enumerate((17.51,7.62,43.67)):
            pts=probes[(np.abs(probes[:,0]-x)<.18)&(probes[:,1]*sign>0)]
            if not len(pts):continue
            p=centre(pts)
            luminaire(c,'Inspection %d • %d'%(sign,j+1),15.,p+np.array((0,.017*sign,0)),'Wing lights',(.99,.901,.72),.022,
                (26,14.4*sign,5.86) if j==0 else (18.1,5.1*sign,5.2) if j==1 else (47,28*sign,9.3),7.2,.746)
    data=bpy.data.lights.new('Night • Moon','SUN')
    moon=bpy.data.objects.new(data.name,data);c.objects.link(moon)
    moon.rotation_euler=V((.734,.55,-.389)).to_track_quat('-Z','Y').to_euler()
    data.angle=.013;data.color=(.507,.659,1.)
    data.energy=.192
    driver(data,'energy','Moon',.192)
    scene=bpy.context.scene
    scene.world=air_study.lightprobe('night')
    night=scene.world.node_tree
    image=next(n.image for n in night.nodes if n.type=='TEX_ENVIRONMENT')
    image.pack()
    driver(night.nodes.get('Background').inputs[1],'default_value','Sky',1.07)
