"""A continuous nose-to-tail section and a full installation of the detailed cores.

The study borrows existing meshes from the closed aircraft, the sectional
views, and the engine exhibits. Only cut surfaces and edge reveals are new.
"""
from pathlib import Path
from math import *
import bpy,bmesh,numpy as np
from mathutils import Matrix,Vector
from studio import area,collection,mat,Batch
from section import section,surface
import exhibition,rig
from collections import defaultdict

def by_path(s):
    out={}
    def enter(c,prev):
        path=(*prev,c.name)
        for o in c.objects:
            if o.type in ('MESH','LIGHT'):out[o]=path
        for child in c.children:enter(child,path)
    for c in s.collection.children:enter(c,())
    return out

def visible(s,original):
    return {o for o in s.objects if o.type=='MESH' and o in original}

def fresh(name,base,bright=False):
    s=bpy.data.scenes.new(name)
    rig.configure(s,80)
    s.use_fake_user=True
    s.world=exhibition.stage_world(base.world,'Anatomy • daylight',(.793,.844,.88) if bright else (.033,.056,.087),.735)
    s.render.fps=1
    s.cycles.adaptive_threshold=.012
    s.render.use_persistent_data=False
    s.render.resolution_x=3840;s.render.resolution_y=2208
    s['Aircraft']='A380-841 / Lufthansa / 509 places'
    s['Units']='One metre per Blender unit'
    return s

class Install:
    def __init__(self,s):
        self.s=s;self.k=int(s.name[:2]);self.collections={};self.used=set()
    def col(self,name):
        if name not in self.collections:
            self.collections[name]=collection(str(self.k)+'   '+name,self.s.collection)
        return self.collections[name]
    def retain(self,o,name):
        if o in self.used:return
        self.col(name).objects.link(o);self.used.add(o)
    def silhouette(self):
        # Exclude the airport and sample the true outline in each perspective.
        # Box corners alone would include empty air beyond swept wing tips.
        points=[]
        stage={o for c in self.s.collection.children if c.name.startswith('Studio') for o in c.all_objects}
        for o in self.s.objects:
            if o.type!='MESH' or o in stage:continue
            u=np.asarray(o.matrix_world,dtype='f')
            a=np.asarray(o.bound_box,dtype='f')@u[:3,:3].T+u[:3,3]
            lo=a.min(0);hi=a.max(0)
            if lo[0]>6 and hi[0]<57 and lo[1]>-22 and hi[1]<22 and lo[2]>1.8:continue
            v=np.empty((len(o.data.vertices),3),'f')
            o.data.vertices.foreach_get('co',v.ravel())
            points.append(v[::max(1,len(v)//7200)]@u[:3,:3].T+u[:3,3])
        return np.concatenate(points)
    def frame(self,cam,outline,border):
        a=np.array(cam.rotation_euler.to_matrix())
        coords=(outline-np.asarray(cam.location))@a
        flat=coords[:,:2]
        lens=cam.data
        ortho=lens.type=='ORTHO'
        if not ortho:flat=flat/-coords[:,2:3]
        lo=flat.min(0);hi=flat.max(0)
        span=hi-lo
        width=max(span[0],span[1]/.575)/(1-2*border)
        if ortho:lens.ortho_scale=width
        else:lens.lens=lens.sensor_width/width
        lens.shift_x,lens.shift_y=(hi+lo)*.5/width
    def show(self,views):
        c=self.col('Views')
        s=self.s
        outline=self.silhouette()
        for j,(name,eye,aim,span,lens,ev) in enumerate(views,1):
            cam=rig.camera(c,f'{self.k}.{j:02} • '+name,eye,aim,lens,w=span)
            cam['focus']=list(aim);cam['exposure']=ev
            if j<=(4 if self.k==41 else 3):self.frame(cam,outline,.044 if self.k==41 else .054)
            if j==1:s.camera=cam
            s.timeline_markers.new(name,frame=j).camera=cam
            s.view_settings.exposure=ev
            s.keyframe_insert(data_path='view_settings.exposure',frame=j)
        s.frame_start=1;s.frame_end=len(views);s.frame_set(1)
        s.render.filepath='//Renders/'+str(self.k)+' – '
        obs=[o for o in s.objects if o.type=='MESH']
        print('Sectional',s.name,len(obs),'placements',sum(len(o.data.loop_triangles) for o in obs),'triangles',len(views),'lenses',flush=True)

def halve(o,c,basis):
    """Retain the starboard half of one housing in the tilted engine frame."""
    m=o.data.copy();m.name='Shell section • '+o.data.name
    bm=bmesh.new();bm.from_mesh(m)
    to_local=o.matrix_world.inverted_safe()
    normal=o.matrix_world.to_3x3().transposed()@(basis.to_3x3()@Vector((0,1,0)))
    bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
        plane_co=to_local@basis.translation,plane_no=normal,dist=.000001,clear_inner=True)
    bmesh.ops.dissolve_degenerate(bm,edges=bm.edges[:],dist=.000002)
    bm.normal_update();bm.to_mesh(m);bm.free();m.update()
    if not m.polygons:
        bpy.data.meshes.remove(m)
        return
    ob=bpy.data.objects.new('Section • '+o.name,m)
    c.objects.link(ob)
    ob.matrix_world=o.matrix_world.copy()
    ob['Source object']=o.name
    return ob

def engine(dst,base,core,j,open_side=False):
    prefix='E'+str(j)+'  '
    pieces=[o for o in base.objects if o.type=='MESH' and o.name.startswith(prefix)]
    axis=next(o for o in pieces if o.name.startswith(prefix+'06  ')).matrix_world.copy()
    c_name='Trent 970 • Engine '+str(j)
    c=dst.col(c_name)
    c.color_tag='COLOR_02'
    import shrouds
    for o in pieces:
        name=o.name[len(prefix):]
        o=shrouds.fit(o,axis)
        if name.startswith(('06  ','07  ','08  ','09  Rear bearing','11  ','12  ','13  ','14  ','15  ','16  ','19  ')):
            continue
        if name.startswith(('Wing junction','Fasteners, hinges')):
            dst.retain(o,'Pylons')
        elif not open_side:
            dst.retain(o,c_name)
        elif name.startswith(('17e ','17f ')):
            dst.retain(o,c_name)
        elif name.startswith(('01  ','02  ','03  ','04  ','05  ','09  Core','10  ','18  ')):
            halve(o,c,axis)
    for o in core.objects:
        if o.type!='MESH':continue
        # The aircraft already has a fitted external gearcase and units.
        if o['Piece'] in ('Lower accessory drive','Starter, generators and pumps'):continue
        part=bpy.data.objects.new(f'P{dst.k} E{j} '+o.name[3:],o.data)
        c.objects.link(part)
        part.matrix_world=axis@o.matrix_world
        part['Engine']=j
        part['Study mesh']=o.data.name
        for key in ('Half','Layer','Spool','Assembly','Piece','Count per ring'):
            if key in o:part[key]=o[key]
    return axis

def rim(c):
    # The source mesh ends at y=0 all the way from the radome to the APU.
    b=Batch()
    edge=mat('Atlas • section line','d3a460',.381,.41)
    cut=mat('Atlas • skin reveal','bd8160',.367,.40)
    for upper in (True,False):
        outer=[];inside=[]
        for x in np.r_[np.linspace(.06,3,121)[:-1],np.linspace(3,56,348)[:-1],np.linspace(56,70.346,183)]:
            z=surface(x,0,upper)
            t=min(.162,section(x)[0]*.103)
            outer.append((x,0.,z))
            inside.append((x,.004,z+(-t if upper else t)))
        b.tube(outer,.012,edge,n=7)
        b.tube(inside,.0065,cut,n=7)
        b.grid([outer,inside],cut,rev=not upper)
    return b.finish('Pressure shell • cut edges',c)

def sectioned(sc):
    master=sc[1]
    s=fresh('41   Nose to tail',master)
    dst=Install(s)
    original=by_path(master)
    deck=by_path(sc[3])
    study={k:visible(sc[k],original) for k in (9,13,15,16,18)}
    for o,p in deck.items():
        name=o.name;k=p[0]
        if k.startswith(('Studio •','03 • Backdrop')):continue
        if o.type=='LIGHT':
            if not k.startswith('Studio'):dst.retain(o,'Cabin lights')
            continue
        if o not in original:
            if not k.startswith('03 • Section returns'):continue
            if name.startswith(('Forward •','Aft •','Keel •','Crown •','Wall thickness')):continue
            dst.retain(o,'Cabin edges');continue
        path=original[o];k=path[0]
        if k.startswith('01') and 'Starboard' not in path[1] and name!='Radome • apex':continue
        if k.startswith('02') and 'Starboard' not in path[1]:continue
        if k.startswith('Forward') and o not in study[13]:continue
        if k.startswith(('Flight deck','Flight crew')) and o not in study[18]:continue
        if k.startswith('11') and path[-1]=='Flight deck frames' and o not in study[18]:continue
        if k.startswith('Section 19') and o not in study[15]:continue
        if k.startswith('Tailplane') and path[-1].startswith('Port') and o not in study[16]:continue
        if k.startswith('05') and name.startswith(('Port • Fixed tailplane',)):continue
        if k.startswith(('Engine accessories','Engines')):continue
        dst.retain(o,k)
    for o,p in by_path(sc[18]).items():
        if o not in original and p[0].startswith('18 • Nose section edges') and o.type=='MESH':
            dst.retain(o,'Flight crew • Section returns')
    for o,p in original.items():
        if o.type!='MESH':continue
        k=p[0];name=o.name
        if k.startswith('03') and o in study[9]:dst.retain(o,k)
        if k.startswith('Landing gear') and name.startswith('WLG–L'):dst.retain(o,k)
        if k.startswith('Main gear bays') and '–L' in name:dst.retain(o,k)
    rim(dst.col('Cabin edges'))
    engine(dst,master,sc[37],1,True)
    engine(dst,master,sc[38],2,True)
    for j in (3,4):engine(dst,master,sc[39],j)
    s.collection.children.link(exhibition.lightbox())
    c=dst.col('Section light')
    area('Section • wing leading edge',(26,-40,19),(28,-16,3),23,6402,c,(1.,.959,.924),6)
    area('Section • cabin wash',(19,-12,7.88),(19,0,6.6),40,1906,c,(1.,.941,.878),5.25)
    area('Section • tail reflector',(57,-11,11),(59,0,6),24,2842,c,(.91,.956,1),6.3)
    dst.show([
        ('Nose to tail',(-26,-137,63.75),(35.2,0,9.37),73.38,52,.17),
        ('Forward quarter',(-56.82,-100.8,53.42),(34,0,10.168),None,59.45,.17),
        ('Profile section',(35.48,-166,50.43),(35.978,0,10.02),76.8,52,.17),
        ('Wing and decks',(18.7,-76.843,89.954),(34.14,0,8.33),None,41.53,.1),
        ('Flight crew',(-3.64,-11.717,8.934),(5.011,0,6.075),None,42,.35),
        ('Avionics to First',(1.95,-18.767,10.372),(9.05,0,6.55),None,36,.32),
        ('Bunks and cabins',(11.319,-15.268,8.912),(19.39,0,6.013),None,40,.34),
        ('Inboard section',(20.12,-26.387,5.57),(25.654,-14.403,3.10),None,51,.24),
        ('Outboard section',(25.817,-40.601,8.674),(33.295,-25.529,4.337),None,54,.24),
        ('Aft service bays',(50.219,-20.127,9.91),(59.52,0,7.281),None,36,.32),
        ('Tail unit',(60.811,-12.347,9.947),(66.02,0,8.171),None,41,.37)
    ])
    return s

def complete(sc):
    master=sc[1]
    s=fresh('42   Four fitted Trents',master,True)
    s.world=master.world
    dst=Install(s)
    for c in master.collection.children:
        if c.name.startswith(('Engines','Engine accessories','Views')):continue
        s.collection.children.link(c)
    for j in range(1,5):engine(dst,master,sc[39],j)
    dst.show([
        ('Installed engines',(-93,-38,11.06),(34.717,0,9.795),None,53.35,.15),
        ('On the ramp',(-81,-110,16),(34.717,0,9.795),None,56.12,.15),
        ('From the threshold',(-23.09,-2.36,8.516),(29.98,0,6.9),None,24.91,.15),
        ('Inlet ring',(14.699,-16.17,3.613),(23.37,-14.69,3.227),None,41.4,.15),
        ('Primary nozzle',(34.592,-16.399,2.822),(28.184,-14.826,3.053),None,33.62,.39)
    ])
    return s

def build(sc):
    import shrouds
    shrouds.reset()
    for k in (1,3,9,13,15,16,18,37,38,39):sc[k].frame_set(1)
    return {41:sectioned(sc),42:complete(sc)}
