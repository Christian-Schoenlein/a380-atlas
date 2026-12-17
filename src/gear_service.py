"""A380-841 • doors open for inspection, with the original gear under load.

Airbus AC 2-7-0 sheets 010–012 and 2-9-0 sheets 005–007, December 2025.
These are visual kinematics fitted around this model's wheels and compression.
Tracks, goosenecks, cut lines, internal fittings and jack strokes are inferred.
Aircraft axes, metres. Each set of moving parts is built in its own local frame.
"""
from math import cos,sin,pi,radians
import bpy,bmesh,numpy as np
from mathutils import Vector as V
from studio import paint,collection
from section import surface,trans
from belly import keel
from equipment import well_width
from machinery import X,Y,Z,Parts,span,pin,link,circle
import airborne,retracted as up,body_travel

PROPS=[
    ('Nose gear doors','Swing the forward pair to 62°. The rear MK leaves stay open around the deployed nose leg.'),
    ('Wing gear doors','Open both wing wheel pockets to 79° with their auxiliary panels.'),
    ('Body gear doors','Open the two belly bays around the loaded trucks. Inner leaves 94°, outer leaves 99°.'),
]
NOSE,WING,BODY=[q[0] for q in PROPS]
PRIMER='!Grey primer'
RIB='!Chromate'
LINER='!Sealed sandwich'
ENAMEL='!Enamel'
COMPOUND='!Sealing compound'
AMBER='!Yellow circuit'
O=V((0,0,0))

def ramp(a,b):
    # Native expression for a half-cosine with a dwell at either end.
    return f'(.5-.5*cos(pi*min(1,max(0,(u-{a})/{b-a:.6g}))))'

def hollow(mesh,xf,regions):
    # The skin uses custom normals painted per vertex, including the remote
    # tail and livery cuts. Carry the vectors through each local edge split.
    if mesh.has_custom_normals:
        vid=np.empty(len(mesh.loops),np.int32)
        normal=np.empty((len(vid),3),np.float32)
        mesh.loops.foreach_get('vertex_index',vid)
        mesh.corner_normals.foreach_get('vector',normal.ravel())
        vn=np.zeros((len(mesh.vertices),3),np.float32)
        vn[vid]=normal
        attr=mesh.attributes.new('Door cut normals','FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',vn.ravel())
    if regions:airborne.carve(mesh,xf,regions)
    attr=mesh.attributes.get('Door cut normals')
    if attr:
        normals=np.empty((len(mesh.vertices),3),np.float32)
        attr.data.foreach_get('vector',normals.ravel())
        mesh.attributes.remove(attr)
        normals/=np.maximum(1e-10,np.linalg.norm(normals,axis=1)[:,None])
        mesh.normals_split_custom_set_from_vertices(normals.tolist())
        mesh.update()

def remove_pieces(mesh,which):
    # Keep complete islands, including all material slots and texture loops.
    bm=bmesh.new()
    bm.from_mesh(mesh)
    dead=[]
    for seed in bm.verts:
        if seed.tag:continue
        seed.tag=True
        island=[seed]
        for v in island:
            for e in v.link_edges:
                w=e.other_vert(v)
                if not w.tag:
                    w.tag=True
                    island.append(w)
        points=np.array([v.co[:] for v in island])
        if which(*points.min(0),*points.max(0)):dead.extend(island)
    bmesh.ops.delete(bm,geom=dead,context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

def nose_width(x):
    return min(.776,.276+.884*(x-1.417),.72+.224*max(4.14-x,0))

def nose_cuts(s):
    # The two forward leaves meet on the centreline. The after edge steps
    # in at the MK doors. A full opening removes every old seam across it.
    for a,b,w,q in ((1.417,1.983,.276,.776),(1.983,3.89,.776,.776),
                    (3.89,4.14,.776,.72),(4.14,5.873,.72,.72)):
        m=(q-w)/(b-a)
        planes=[(X,a),(-X,-b),(m*X-s*Y,m*a-w),(Z,2.411),(-Z,-3.6)]
        yield planes,(a,-.802 if s<0 else -.04,2.411),(b,.04 if s<0 else .802,3.6),'Chin'

def belly_cuts(s):
    # The aft-outboard step in the main wing panel clears the forward
    # tyre of the body gear, which stays at its full weight-on-wheels pose.
    for a,b,y0,y1 in ((30.91,34.38,1.72,3.917),(34.38,34.86,1.72,2.94),
                      (32.446,34.205,3.916,4.032),(35.784,40.72,.93,2.25),(35.67,40.84,2.249,3.911)):
        planes=[(X,a),(-X,-b),(s*Y,y0),(-s*Y,-y1),(Z,1.51),(-Z,-2.982)]
        yield planes,(a,y0 if s>0 else -y1,1.51),(b,y1 if s>0 else -y0,2.982),'Canoe'

def cuts(root,source):
    out={}
    col=collection('GS • Returned skins and fixed fittings',root)
    def replace(name):
        ob=source[name]
        obj=ob.copy()
        obj.name='GS • '+name
        obj.data=ob.data.copy()
        obj.data.name=obj.name
        obj['Source object']=name
        col.objects.link(obj)
        out[name]=obj
        return obj
    for s,where,side in ((-1,'Port','L'),(1,'Starboard','R')):
        for end in ('Cut skin','Forward crown and cheek rivets','Frame fasteners to FR 35'):
            obj=replace(where+' • '+end)
            hollow(obj.data,obj.matrix_world,list(nose_cuts(s)))
        for end in ('Belly fairing','Pack outlets, saddle & door lines'):
            obj=replace(where+' • '+end)
            hollow(obj.data,obj.matrix_world,list(belly_cuts(s)))
        for name,obj in source.items():
            if name.startswith('Air data probes') and (name.endswith('.001')==(s>0)):
                ob=replace(name)
                hollow(ob.data,ob.matrix_world,list(nose_cuts(s)))
            if name.startswith(where+' • fixed wing lower cover'):
                # Small return under the very front corner of the fairing.
                import wing_travel
                rebate=[reg for reg in wing_travel.cuts(name) if 'rebate' in reg[3]]
                if rebate:
                    ob=replace(name)
                    hollow(ob.data,ob.matrix_world,rebate)
        # Terminate a 1.84 m long chord bridging the discontinuous rails
        # through the nose well, as in the unloaded model (noseup.sills).
        ob=replace('EQ '+side+'H • conformal longitudinal channels')
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        edges=[e for e in bm.edges if e.calc_length()>1.]
        if edges:
            bmesh.ops.delete(bm,geom=edges,context='EDGES')
            bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=8)
        bm.normal_update()
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        bl='BLG–'+side+'  '
        wl='WLG–'+side+'  '
        for name in source:
            if name.startswith((bl+'05  ',bl+'Parked gear doors',wl+'04  ')):
                out[name]=None
            elif name.startswith(bl+'06  '):
                # The hook lock is a fixed part of the ceiling structure.
                ob=replace(name)
                remove_pieces(ob.data,lambda x,y,z,a,b,c:x<40.24)
            elif name.startswith(wl+'05  '):
                # Retain the hydraulic pipe bank and hook, not the static ram.
                ob=replace(name)
                remove_pieces(ob.data,lambda x,y,z,a,b,c:
                              x<33.4 and a>32.262 and max(abs(y),abs(b))>2.707)
            elif name==wl+'Parked gear doors':
                # Entire outer wing-leg shield, links and upper hinged leaf.
                ob=replace(name)
                remove_pieces(ob.data,lambda x,y,z,a,b,c:max(abs(y),abs(b))<4.2)
            elif name.startswith(side+'H • ') and any('Refrigeration & coolant distribution' in c.name for c in source[name].users_collection):
                obj=source[name]
                if max((obj.matrix_world@V(v)).x for v in obj.bound_box)>28.98:
                    # Same local cooling-plant diversion as the airborne well.
                    obj=replace(name)
                    if 'Suspension channels' in name:
                        bm=bmesh.new()
                        bm.from_mesh(obj.data)
                        for x in (29.524,29.766,30.023,30.268,30.51):
                            bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                                                 plane_co=(x,0,0),plane_no=X,dist=1.e-6)
                        bm.to_mesh(obj.data)
                        bm.free()
                        obj.data.update()
                    airborne.deform(obj.data,obj.matrix_world,airborne.fluid)
    ob=replace('NLG  MK • curved aft doors, latches and rams')
    remove_pieces(ob.data,lambda x,y,z,a,b,c:a<4.164)
    return out

class Bay:
    """Construct on the right, reflecting the left before forming any joints."""
    def __init__(self,parent,drive,s,prop):
        self.s=s
        self.drive=drive
        self.prop=prop
        self.prefix='GS '+prop[0]+('L' if s<0 else 'R')+' • '
        self.col=collection(self.prefix+prop,parent)
        self.origin={}
    def point(self,p):
        return V((p[0],self.s*p[1],p[2]))
    def mount(self,ob,p,node):
        if node:
            ob.parent=node
            p=p-self.origin[node]
        ob.location=self.point(p)
        return ob
    def empty(self,name,p,node=None):
        ob=bpy.data.objects.new(self.prefix+name,None)
        self.col.objects.link(ob)
        ob.empty_display_size=.027
        self.origin[ob]=p
        return self.mount(ob,p,node)
    def hinge(self,name,p,turn,sideways=None,vertical=None,node=None):
        ob=self.empty(name,p,node)
        self.drive(ob,'rotation_euler',0,self.prop,f'{self.s}*({turn})')
        if sideways:self.drive(ob,'location',1,self.prop,f'{self.s}*({p.y:.7g}+({sideways}))')
        if vertical:self.drive(ob,'location',2,self.prop,f'{p.z:.7g}+({vertical})')
        return ob
    def mesh(self,g,name,node=None,role=None):
        ob=up.finish(g,self.prefix+name,self.col,self.s)
        self.mount(ob,O,node)
        if role:ob['Inspection']=role
        return ob
    def tube(self,g,name,p,node,target):
        ob=up.finish(g,self.prefix+name,self.col,self.s)
        self.mount(ob,p,node)
        c=ob.constraints.new('DAMPED_TRACK')
        c.target=target
        c.track_axis='TRACK_Z'
        ob['Inspection']='jack'
        return ob
    def jack(self,name,a,b,parent,r,collar=False,node=None):
        # The barrel and rod each remain rigid. Their eyes follow the two
        # pivots independently, so sliding overlap changes continuously.
        head=self.empty(name+' • heel',a,node)
        foot=self.empty(name+' • toe',b,parent)
        length=(b-a).length
        long=length-2.6*r
        casing=Parts()
        rod=Parts()
        def turn(g,i,j,f,k,f2=None):
            g.rod(Z*i,Z*j,r*f,k,20,r*(f2 or f),min(.004,.1*r))
        turn(casing,.4*r,2.45*r,.64,'Titanium',1.04)
        turn(casing,1.9*r,long,1.,'Casting',.89)
        turn(casing,2.5*r,3.1*r,1.081,'Steel')
        turn(casing,long-r*1.12,long,1.,'Titanium')
        turn(casing,long-r*.29,long+r*.13,.965,'Seal')
        for u in (.19,.23,.79):
            turn(casing,long*u,long*u+.28*r,1.03,AMBER if u==.23 else 'Steel')
        turn(rod,r*.38,1.54*r,.786,'Casting')
        turn(rod,1.21*r,long,.585,'Chrome')
        turn(rod,1.23*r,2.05*r,.764,'Titanium')
        turn(rod,2*r,2.33*r,.685,'!Anodized collar')
        if collar:
            # Split collars, two clevis pins, wire loops and enamel accents.
            t=long*.52
            for sign in (-1,1):
                arc=span(.074+pi*(sign<0),pi-.074+pi*(sign<0),13)
                dirs=[X*cos(q)+Y*sin(q) for q in arc]
                casing.rows([[d*radius*r+Z*(t+z*r) for d in dirs] for radius,z in
                             ((1.01,-1.7),(1.104,-1.7),(1.15,-1.62),(1.15,1.62),(1.104,1.7),(1.01,1.7))],
                            AMBER,False)
                for z in (-1.054,1.054):
                    h=Z*(t+z*r)+X*(sign*1.154*r)
                    casing.box(h,(r*.69,r*.68,r*.55),AMBER,edge=.005)
                    casing.rod(h-Y*r*.52,h+Y*r*.49,r*.134,'Steel',10)
                    casing.rod(h+Y*r*.43,h+Y*r*.57,r*.2,'Zinc',9)
                    if sign<0:continue
                    p=h+Y*r*.59+Z*r*.28
                    casing.hose([p+(X*cos(q)+Z*sin(q))*.31*r for q in circle(13)],
                                .041*r,'Chrome',6,0,True)
            h=X*r*1.51+Z*(t-r)
            casing.hose([h+Y*.53*r,h+X*r*.55+Y*r*.41,h+X*r*.59+Z*r*2.35,
                         h+Y*.53*r+Z*r*2.08],.04*r,'Braid',6)
            casing.box(h+X*r*.51+Z*r,(r*.49,r*.142,1.99*r),'Red',edge=.002)
        self.tube(casing,name+' • cylinder',a,node,foot)
        self.tube(rod,name+' • rod',b,parent,head)

def skin(x,y,z=0):return V((x,y,surface(x,y,False)+z))
def deck(x,y,z=0):return V((x,y,keel(x,y)+z))

def panel(g,fn,xx,tt,nose=False):
    """Two laid-up faces, a filled edge and the external elastomer strip."""
    outer=-.0024 if nose else -.0029
    for d,material in ((outer,'Porcelain' if nose else 'Pearl'),(.019,LINER)):
        g.rows([[fn(x,v,d) for v in tt] for x in xx],material,False,True,rev=d>0)
    for i,x in enumerate((xx[0],xx[-1])):
        g.rows([[fn(x,t,d) for d in (outer,.019)] for t in tt],'Seal',False,True,rev=i==0)
        g.hose([fn(x,t,outer-.001) for t in tt],.0032,'Joint',7,0)
    for i,t in enumerate((tt[0],tt[-1])):
        g.rows([[fn(x,t,d) for d in (outer,.019)] for x in xx],'Seal',False,True,rev=i==1)
        g.hose([fn(x,t,outer-.001) for x in xx],.0032,'Joint',7,0)

def sheet(g,x1,x2,y1,y2):
    xs=span(x1,x2,max(5,round((x2-x1)/.068)))
    yy=span(y1,y2,max(5,round((y2-y1)/.022)))
    def tapered(x,y,h):
        return deck(x,y,h-.012*trans(3.724,3.8,y) if h>0 and x>35 else h)
    panel(g,tapered,xs,yy)

def closeouts(g,x0,x1,y):
    # Recessed oval latch plates with opposing countersunk screws.
    for x in span(x0,x1,max(1,round((x1-x0)/.91))):
        q=deck(x,y,-.0045)
        g.rod(q+Z*.002,q-Z*.003,.036,'Joint',28)
        g.rod(q-Z*.002,q-Z*.004,.031,'Pearl',24)
        g.box(q-Z*.005,(.037,.008,.003),'Titanium')
        for d in (-1,1):
            t=deck(x,y+.051*d,-.004)
            g.rod(t+Z*.002,t-Z*.002,.007,'Steel',10)

def ferrules(g,line,j=0):
    for k in (3,10,19,30,39):
        if k+1>=len(line):break
        q=line[k]
        direction=(line[k+1]-q).normalized()
        up.ferrule(g,q,direction,.012,('!Green circuit','!Anodized collar',AMBER)[j%3])

def badge(g,tags,r,p,u,v,w,i):
    # Reuse the aircraft's illustrated ATA 32 tags at sleeves and ribs.
    # A thin bevel and two round rivets hold each plate off the casting.
    n=u.cross(v).normalized()
    g.rows([[p+u*(w*.5+a)*x+v*(w*.25+b)*y+n*z
             for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
            for a,b,z in ((.017,.006,-.007),(.017,.006,.003),(.015,.004,.005))],
           'Steel',True,False,True)
    up.label(tags,p+n*.0055,u,v,w,i,r.s)
    for d in (-1,1):
        q=p+u*d*(w*.5+.009)+n*.005
        g.rod(q,q+n*.0023,.0036,'Titanium',10)

def decal(g,r,node,p,u,v,w,i):
    tags=Parts()
    badge(g,tags,r,p,u,v,w,i)
    r.mesh(tags,'Door • clearance marking',node,'link')

def joint(g,p,width,r):
    # A spherical eye lets a longitudinal ram yaw as the carrier rotates.
    # The trunnion runs across the clevis, transverse to the stowed ram.
    pin(g,p,Y,width,.73*r)
    g.rows([[p+Y*(1.22*r*sin(a))+(Z*cos(t)+X*sin(t))*(1.22*r*cos(a)) for t in circle(18)]
            for a in span(-.86,.86,10)],'Titanium',True,True)
    for d in (-1,1):
        q=p+Y*d*.91*r
        g.rod(q,q+Y*d*.14*r,.89*r,'Zinc',20,edge=.002)

def shoe(g,p,foot,r=.029):
    joint(g,p,2.1*r,r)
    for sign in (-1,1):
        a=p+Y*(sign*r*1.52)
        b=foot+Y*(sign*r*1.76)
        link(g,a,b,.011,r*.82,Y)
        g.box(b,(.082,.041,.021),PRIMER,edge=.005)
        for e in (-1,1):g.bolt(b+X*(.026*e)+Z*.008,Z,.0057,'Zinc')

def nose(r):
    # The short aft leaves, lamps, steering and brackets belong to the loaded
    # installation. Keep the MK surfaces and labels in their deployed pose.
    # The forward pair ends ahead of the low diagonal arms of the dragstay.
    axis=(X-Z*.202).normalized()
    # Two fixed-axis rotations let the link clear the rubber return
    # before the wider half of the door comes out. The net swing is 62°.
    root=V((2,.691,3.412))
    elbow=V((2,.231,3.611))
    carrier=r.empty('Forward • inclined hinge',root)
    node=r.empty('Forward • door knuckles',elbow,carrier)
    for part,angle in ((carrier,120),(node,-58)):
        part.rotation_mode='AXIS_ANGLE'
        part.rotation_axis_angle=(0,*axis)
        r.drive(part,'rotation_axis_angle',0,NOSE,f'{r.s*radians(angle):.10f}*{ramp(0,1)}')
    g=Parts()
    def f(x,t,h=0):return skin(x,.004+t*(nose_width(x)-.012),h)
    xx=sorted(set([1.983,3.89,*span(1.425,4.012,75)]))
    panel(g,f,xx,span(0,1,25),True)
    for t in (.067,.933):
        g.hose([f(x,t,.028) for x in xx[2:-2]],.0125,ENAMEL,9,0)
        for x in span(1.489,3.968,24):
            q=f(x,t,-.003)
            g.rod(q+Z*.002,q-Z*.002,.005,'Titanium',10)
    for x in (1.533,1.815,2.067,2.391,2.768,3.134,3.442,3.705,3.912):
        section=[(-.034,.018),(-.032,.023),(-.018,.027),(-.015,.043),(.015,.043),(.018,.027),(.032,.023),(.034,.018)]
        g.rows([[f(x+i,t,z) for i,z in section] for t in span(.07,.93,21)],ENAMEL,False,False)
        for t in (.095,.33,.655,.906):g.bolt(f(x,t,.044),Z,.0057,'Zinc')
    q=skin(2.586,.479,.022)
    u=(skin(2.663,.479)-skin(2.509,.479)).normalized()
    v=(skin(2.586,.529)-skin(2.586,.429)).normalized()
    v=u.cross(v).cross(u).normalized()
    decal(g,r,node,q,u,v,.129,6)
    r.mesh(g,'Forward • contoured laminate and ribs',node,'nose')
    fixed=Parts()
    hr=Parts()
    wall=sorted(set([1.983,3.89,4.14,*span(1.417,5.873,111)]))
    edge=[skin(x,nose_width(x)) for x in wall]
    fixed.rows([[v,v+Z*.078,skin(x,well_width(x),.216 if x>=5.4 else .099)]
                for v,x in zip(edge,wall)],PRIMER,False,True)
    fixed.hose([v+Z*.013+Y*.006 for v in edge],.009,'Seal',8,0)
    fixed.hose([v+Z*.081 for v in edge],.008,ENAMEL,9,0)
    for v in edge[2:-1:3]:fixed.bolt(v+Z*.051,-Y,.007,'Zinc')
    for x,dx in ((1.417,-.018),(5.873,.081)):
        fixed.rows([[skin(x,y),skin(x+dx,y,.24)] for y in span(0,nose_width(x),30)],PRIMER,False)
    # Recover the 69.2° pivot from the existing MK free edge, tucked
    # either side of the deployed leg. These two doors remain down.
    c=cos(radians(69.2))
    t=sin(radians(69.2))
    for x in (4.34,4.943,5.66):
        z=surface(x,0,False)
        h=surface(x,.72,False)-.705-z
        q=V((x,.255-.5*t*h/(1-c),z+.5*h+.255*t/(1-c)))
        b=skin(x,.769,.109)
        for sign in (-1,1):
            a=q+X*.043*sign
            link(fixed,a,b+X*.051*sign,.011,.021,X)
            fixed.bolt(b+X*.051*sign,-Y,.008)
        pin(fixed,q,X,.067,.022)
        link(fixed,q,skin(x,.655,-.034),.022,.02,X)
        fixed.box(b,(.154,.07,.07),PRIMER,edge=.007)
    arms=Parts()
    for x in (2.253,3.509):
        a=root+axis*((x-2)/axis.x)
        b=elbow+axis*((x-2)/axis.x)
        # Both bearings lie on the two straight, inclined hinge axes.
        # The fork rotates between the two outer lugs on each bearing.
        for q in (a,b):
            pin(arms,q,axis,.084,.033)
            for e in (-1,1):
                arms.rod(q+axis*.011*e,q+axis*.045*e,.043,'Titanium',22,edge=.004)
                arms.rod(q+axis*.044*e,q+axis*.049*e,.04,'Zinc',20)
        for e in (-1,1):
            t=a+axis*.031*e
            v=b+axis*.031*e
            link(arms,t,v,.014,.036,axis)
            arms.bolt(t.lerp(v,.586)+axis*.016*e,axis*e,.0085,'Steel')
            p=a+axis*.067*e
            h=V((x+.087*e,.784,a.z+.067))
            link(fixed,p,h,.016,.034,axis)
            fixed.box(h,(.103,.051,.121),PRIMER,edge=.008)
            fixed.bolt(h-Y*.029,-Y,.009)
            p=b+axis*.066*e
            for y in (.111,.607):
                h=skin(x+.105*e,y,.043)
                link(hr,p,h,.013,.024,axis,ENAMEL)
                hr.box(h,(.062,.081,.037),PRIMER,edge=.008)
                for d in (-1,1):hr.bolt(h+X*.02*d+Z*.019,Z,.0063,'Zinc')
        for s in (.224,.776):
            q=a.lerp(b,s)
            arms.rod(q-axis*.028,q+axis*.028,.026,'Casting',16)
    r.mesh(arms,'Forward • paired swing arms',carrier,'link')
    a=skin(2.468,.178,.425)
    b=skin(3.197,.248,.119)
    joint(fixed,a,.066,.032)
    for e in (-1,1):
        c=a+Y*.047*e
        v=V((2.59+.118*e,.773,3.988))
        link(fixed,c,v,.017,.031,Y)
        pin(fixed,v,X,.05,.024)
        fixed.box(v+Y*.026,(.124,.043,.118),RIB,edge=.005)
    shoe(hr,b,skin(b.x,b.y,.026),.025)
    r.jack('Forward jack',a,b,node,.033,True)
    for i in range(2):
        v=V((2.736+.056*i,.79,4.033))
        line=[v,v-Y*.23,v-Y*.53-Z*.029,a-Y*.036+X*.061*(1-2*i)+Z*.096,a+X*.032*(1-2*i)]
        fixed.hose(line,.009,'Hose' if not i else 'Steel',9)
        up.ferrule(fixed,line[1],Y,.011,'!Green circuit')
    tags=Parts()
    badge(fixed,tags,r,V((2.942,.803,3.737)),X,Z,.187,2)
    for j in range(2):
        p=V((2.921,.783,3.974+j*.042))
        fixed.hose([p-X*.106,p,p+X*.607,p+X*.691-Z*.081,p+X*.791-Z*.081],
                   .010,'Steel' if not j else 'Braid',8)
        up.ferrule(fixed,p+X*.239,X,.012,'!Green circuit')
        up.ferrule(fixed,p+X*.394,X,.012,'!Anodized collar')
    for x in (2.882,3.207,3.48):
        fixed.box((x,.779,3.995),(.021,.055,.092),PRIMER,edge=.005)
        fixed.bolt((x,.751,3.992),-Y,.007,'Zinc')
    r.mesh(tags,'Sills • actuator plate',role='sill')
    r.mesh(hr,'Forward • jack and carrier shoes',node,'link')
    r.mesh(fixed,'Sills • aft hinges and ram supports',role='sill')

def wing(r):
    # A full offset axis lets the short, inboard rail rise into its recess.
    p=V((0,2.221,1.812))
    node=r.hinge('Main • offset hinge',p,f'{-radians(79):.9f}*u')
    g=Parts()
    sheet(g,30.917,34.853,1.742,2.935)
    sheet(g,30.917,34.374,2.941,3.91)
    for y in (1.779,3.85):
        last=34.78 if y<2 else 34.337
        for x in span(31.009,last,34):
            q=deck(x,y,-.0035)
            g.rod(q+Z*.003,q-Z*.003,.0068,'Titanium',10)
    closeouts(g,31.046,34.658,1.87)
    for j,y in enumerate((1.798,1.999,2.347,2.623,2.881,3.206,3.446,3.654,3.826)):
        xx=span(31.03,34.747 if y<2.9 else 34.307,61)
        pattern=((-1,.02),(-.76,.033),(-.43,.052),(.43,.052),(.76,.033),(1,.02))
        g.rows([[deck(x,y+.038*t,h) for t,h in pattern] for x in xx],RIB if j%3 else PRIMER,False,False)
        for x in xx[2:-2:6]:g.bolt(deck(x,y,.052),Z,.0068)
    for x in (31.263,31.756,32.35,32.778,33.25,33.872,34.256):
        body_travel.rib(g,x,1.807,2.325,.061)
        body_travel.rib(g,x,2.577,3.636,.094)
    u=(deck(33.747,2.759)-deck(33.601,2.759)).normalized()
    v=(deck(33.674,2.803)-deck(33.674,2.713)).normalized()
    decal(g,r,node,deck(33.674,2.759,.021),u,u.cross(v).cross(u).normalized(),.159,6)
    r.mesh(g,'Main • flush skin and longitudinal flutes',node,'wing')
    # Short rounded auxiliary tongue at the upper chine, on the same axis.
    g=Parts()
    sheet(g,32.454,34.197,3.919,4.023)
    for x in (32.503,32.914,33.336,33.755,34.143):
        q=deck(x,3.841,.032)
        v=deck(x,3.982,.036)
        pin(g,q,X,.043,.017)
        link(g,q,v,.017,.021,X)
        g.bolt(v,Z,.008,'Zinc')
    r.mesh(g,'Auxiliary • rolled chine and straps',node,'wing')
    g=Parts()
    fixed=Parts()
    # Pocket extension in the space liberated by the cooler, meeting the
    # master's original chamfered well, retained pipe combs and hook lock.
    for y in (1.715,3.917):
        xx=span(30.91,34.86 if y<2 else 34.38,70)
        end=2.492 if y<2 else 3.718
        for a,b in zip(xx[:-1],xx[1:]):
            if y>3 and 32.446<(a+b)/2<34.205:continue
            fixed.rows([[deck(x,y),deck(x,y,.069)] for x in (a,b)],PRIMER,False)
        if y<2:
            fixed.rows([[(x,y,keel(x,y)+.059),(x,y,2.428),(x,end,2.428)] for x in xx],LINER,False,False)
            for x in span(xx[0]+.058,xx[-1]-.061,11):
                fixed.box((x,2.104,2.415),(.036,.774,.025),RIB,edge=.003)
                for j in range(5):fixed.bolt((x,1.776+.158*j,2.401),-Z,.007,'Zinc')
            for j in range(3):
                line=[V((x,1.78+j*.086,2.364)) for x in xx[1:-1]]
                fixed.hose(line,.013,'Steel' if j!=2 else '!Bound loom',10,0)
                ferrules(fixed,line,j)
                for v in line[4::9]:fixed.rod(v,v+Z*.057,.014,PRIMER,10)
        else:
            def tip(x):return 4.032 if 32.446<=x<=34.205 else 3.917
            xx=sorted(xx+[32.4459,32.446,34.205,34.2051])
            fixed.rows([[deck(x,tip(x),.004),deck(x,tip(x),.058),deck(x,end,.092)]
                        for x in xx],LINER,False,False)
        if y<2:
            fixed.hose([deck(x,y+.006,.012) for x in xx],.007,COMPOUND,8,0)
            fixed.rows([[deck(x,y,.014),deck(x,y+.014,.014)] for x in xx],COMPOUND,False)
    for x,t,d in ((30.91,3.917,-.021),(34.86,2.94,.021)):
        fixed.rows([[deck(x,y,.001),deck(x,y,.068),deck(x+d,y,.088)] for y in span(1.712,t,52)],PRIMER,False)
        fixed.rows([[deck(x,y,.066),(x,y,2.428)] for y in span(1.694,2.488,22)],LINER,False)
    for x,x1,end in ((30.91,31.019,3.719),(34.86,34.703,2.94)):
        fixed.rows([[deck(x,y,.067),deck(x1,y,.083)] for y in span(2.49,end,27)],LINER,False,False)
        fixed.rows([[deck(x,2.492,.067),(x,2.492,2.428)],
                    [deck(x1,2.492,.079),(x1,2.492,2.428)]],PRIMER,False,False)
    # Returned edge of the inset at the forward body wheel.
    fixed.rows([[deck(x,2.94),deck(x,2.94,.07)] for x in span(34.38,34.86,14)],PRIMER,False)
    fixed.rows([[deck(34.38,y),deck(34.38,y,.069)] for y in span(2.94,3.917,22)],PRIMER,False)
    tags=Parts()
    badge(fixed,tags,r,V((33.507,2.496,2.021)),-X,Z,.194,4)
    badge(fixed,tags,r,V((31.947,2.496,1.914)),-X,Z,.151,2)
    r.mesh(tags,'Pocket • inspection plates',role='sill')
    # Mounts on the external heel of the pocket; a trussed centre rib
    # transmits the door load into the three inboard hinge shoes.
    for x in (31.428,32.778,34.098):
        h=p+X*x
        pin(g,h,X,.093,.027)
        for e in (-1,1):
            a=h+X*.067*e
            t=V((x+.139*e,2.335,2.389))
            link(fixed,a,t,.015,.04,X,PRIMER)
            fixed.rod(a-X*.013,a+X*.013,.043,'Steel',16,edge=.003)
            fixed.box(t,(.136,.139,.043),PRIMER,edge=.008)
            for sign in (-1,1):fixed.bolt(t+X*.039*sign-Z*.022,-Z,.01,'Zinc')
            link(g,h+X*.029*e,deck(x+.088*e,2.39,.067),.018,.036,X,ENAMEL)
    # Clear the central pivot with a diagonal jack heel.
    a=V((31.639,2.797,2.226))
    b=deck(32.778,3.127,.163)
    shoe(g,b,deck(b.x,b.y,.046),.039)
    joint(fixed,a,.092,.044)
    for e in (-1,1):
        h=V((a.x+.144*e,2.531,2.204))
        link(fixed,a+Y*.067*e,h,.022,.038,Y)
        fixed.box(h,(.167,.052,.135),PRIMER,edge=.013)
        for d in (-1,1):fixed.bolt(h+X*d*.054+Y*.026,Y,.009)
        fixed.hose([h,a+X*.156*e+Z*.022,a+X*.067*e],.012,'Hose')
        link(g,b+Y*.063*e,deck(32.778+.503*e,3.571,.056),.018,.029,Y)
    r.jack('Main jack',a,b,node,.045,True)
    r.mesh(g,'Main • drag links and forged knuckles',node,'link')
    r.mesh(fixed,'Pocket • header, manifolds and fixed forks',role='sill')

def body(r):
    # The perimeter disengages before the carriers clear the loaded tyre
    # shoulders. The closing stroke uses the exact reverse of this path.
    inner=r.hinge('Inner • cranked carriage',V((0,.93,1.73)),
                  f'{-radians(94):.9f}*{ramp(.237,.943)}',
                  f'-.746*{ramp(.07,.345)}+1.052*{ramp(.426,.895)}',
                  f'-.273*{ramp(0,.1)}+.704*{ramp(.662,.913)}')
    outer=r.hinge('Outer • cranked carriage',V((0,3.9,2.0)),
                  f'{radians(99):.9f}*{ramp(.31,.987)}',
                  f'1.387*{ramp(.06,.375)}-.816*{ramp(.445,1)}',
                  f'-.279*{ramp(0,.085)}+.203*{ramp(.44,.813)}')
    base=deck(38.544,3.228,.071)
    hinge=(deck(40.611,3.228,.071)-base).normalized()
    centre=r.empty('Centre • hinged return',base,outer)
    centre.rotation_mode='AXIS_ANGLE'
    centre.rotation_axis_angle=(0,*hinge)
    r.drive(centre,'rotation_axis_angle',0,BODY,f'{-.072*r.s}*sin(pi*{ramp(.36,.95)})')
    start,stop=35.683,40.827
    fore,aft=36.103,38.412
    out=Parts()
    inside=Parts()
    short=Parts()
    # Longitudinal slot around the real low drag stay and two diagonal
    # braces. Its centre tongue lives on a separate row of hinge barrels.
    sheet(inside,start+.112,stop-.12,.941,2.083)
    sheet(inside,start+.112,fore,2.09,2.243)
    sheet(inside,aft,stop-.12,2.09,2.243)
    sheet(out,start,stop,3.235,3.897)
    sheet(out,start,fore,2.257,3.228)
    sheet(short,aft,stop,2.257,3.226)
    # Taper the free edges around the diagonal stays and the slider.
    for g,left in ((inside,True),(out,False)):
        def reveal(x,t,z):
            if left:
                a=2.09
                b=2.233-.079*trans(36.117,36.252,x)*trans(36.636,36.411,x)
            else:
                a=3.12-.114*trans(36.301,36.593,x)+.17*trans(36.596,36.75,x)*trans(37.079,36.946,x)
                a-=.19*trans(37.89,38.212,x)
                b=3.228
            return deck(x,a+t*(b-a),z)
        xx=span(fore+.008,aft-.008,70)
        panel(g,reveal,xx,span(0,1,7))
        g.hose([reveal(x,.969 if left else .031,.019) for x in xx],.011,'Seal',8,0)
        for x in xx[2:-1:4]:
            p=reveal(x,.43,-.003)
            g.rod(p+.002*Z,p-.002*Z,.0068,'Titanium',10)
    for g,y in ((inside,.988),(out,3.856)):
        for x in span(35.83,40.661,36):
            q=deck(x,y,-.0031)
            g.rod(q+Z*.003,q-Z*.003,.007,'Titanium',10)
    closeouts(inside,35.889,40.611,1.247)
    closeouts(out,35.889,40.611,3.502)
    for g,ya,yb,xa,xb in ((inside,1.137,2.017,start+.105,stop-.119),(out,3.375,3.664,start,stop),
                           (short,2.333,3.151,aft,stop)):
        for y in (ya,yb):
            xx=span(xa+.093,xb-.093,73)
            g.hose([deck(x,y,.032) for x in xx],.015,PRIMER,9,0)
            for x in xx[2:-1:6]:
                q=deck(x,y,.044)
                g.box(q,(.037,.046,.017),ENAMEL,edge=.003)
                g.bolt(q+Z*.01,Z,.006,'Zinc')
    for x in span(start+.141,stop-.144,14):
        body_travel.rib(inside,x,1.122,2.169 if x>aft else 1.907 if x<37.308 else 2.018,.064)
        body_travel.rib(out,x,3.369 if x<37.308 else 3.278,3.652,.085)
        if x>aft+.03:body_travel.rib(short,x,2.331,3.169,.065)
    # A row of stamped hinge straps ties the centre leaf back to the
    # deep, curved outer shell. The hinge axis is clear of the inner seal.
    tongue=Parts()
    straps=Parts()
    for x in (38.544,38.996,39.816,40.611):
        q=base+hinge*((x-base.x)/hinge.x)
        pin(tongue,q,hinge,.067,.024)
        for e in (-1,1):
            t=q+hinge*.043*e
            link(straps,t,deck(x+.098*e,3.403,.034),.013,.022,hinge)
            straps.rod(t-hinge*.011,t+hinge*.011,.034,'Titanium',16)
        link(tongue,q,deck(x,3.052,.036),.034,.022,hinge)
        tongue.bolt(deck(x,3.064,.061),Z,.008)
    a=deck(39.76,3.325,.165)
    b=deck(39.132,2.936,.154)
    shoe(straps,a,deck(a.x,a.y,.033),.021)
    shoe(tongue,b,deck(b.x,b.y,.031),.021)
    r.mesh(straps,'Outer • centre link jaws',outer,'link')
    r.mesh(tongue,'Centre • hinge barrels',centre,'link')
    r.jack('Centre link',a,b,centre,.024,True,outer)
    u=(deck(39.847,1.853)-deck(39.651,1.853)).normalized()
    v=(deck(39.749,1.891)-deck(39.749,1.815)).normalized()
    decal(inside,r,inner,deck(39.749,1.853,.022),u,u.cross(v).cross(u).normalized(),.152,6)
    r.mesh(inside,'Inner • flanged diaphragms',inner,'inner')
    r.mesh(out,'Outer • arched door and leg throat',outer,'outer')
    r.mesh(short,'Centre • drag-stay return',centre,'centre')
    fixed=Parts()
    xx=span(35.67,40.84,93)
    for y,v in ((.93,1.006),(3.917,3.781)):
        fixed.rows([[deck(x,y,.003),deck(x,y,.061),deck(x,v,.156)] for x in xx],LINER,False,False)
        fixed.hose([deck(x,y,.014) for x in xx],.009,'Seal',8,0)
    for x,dx,lo,hi in ((35.67,.074,2.25,3.911),(40.84,-.071,2.25,3.911),(35.784,-.014,.93,2.25),(40.72,.014,.93,2.25)):
        yy=span(lo,hi,42)
        fixed.rows([[deck(x,y,.003),deck(x,y,.063),deck(x+dx,y,.19)] for y in yy],PRIMER,False,False)
        fixed.hose([deck(x+(0 if lo>2 else (-.003 if x<37 else .003)),y,.015) for y in yy],.005,'Seal',8,0)
    # The existing forward shelf ends by the pintle. Return its open edge
    # down to the sill so the viewer sees the formed metal, not a tunnel.
    yy=span(1.954,3.327,30)
    fixed.rows([[deck(35.745,y,.127),V((35.745,y,2.247))] for y in yy],PRIMER,False)
    for y in yy[1:-1:5]:
        p=deck(35.757,y,.159)
        t=V((p.x,y,2.237))
        fixed.rod(p,t,.014,RIB,9)
        fixed.bolt(p+X*.013,X,.008)
    fixed.rows([[(37.3,y,2.248),(37.3,y,2.312)] for y in yy],PRIMER,False,False)
    for y in yy[2:-1:4]:
        fixed.bolt((37.301,y,2.279),X,.009,'Zinc')
    tags=Parts()
    badge(fixed,tags,r,V((40.743,2.225,2.517)),-Y,Z,.18,4)
    badge(fixed,tags,r,V((40.743,3.343,2.626)),-Y,Z,.189,3)
    badge(fixed,tags,r,V((37.303,3.303,2.683)),Y,Z,.158,0)
    r.mesh(tags,'Sills • component placards',role='sill')
    for outer_flag,node,which in ((False,inner,'Inner'),(True,outer,'Outer')):
        g=Parts()
        for i,(x,dx) in enumerate(((35.935,1.179),(37.509,1.19),(40.608,-1.214))):
            # Paired longitudinally staggered carriers. The long overlap
            # allows the door to clear both sidewalls before it turns down.
            if outer_flag:
                a=deck(x+dx,3.403,.158)
                b=deck(x,3.508,.166)
            else:
                a=deck(x+dx,1.711,.169)
                b=deck(x,1.638,.165)
            joint(fixed,a,.061,.027)
            shoe(g,b,deck(x,b.y,.031),.025)
            for e in (-1,1):
                c=a+Y*.044*e
                v=deck(a.x+.114*e,3.75 if outer_flag else a.y-.026,.187 if outer_flag else .401)
                link(fixed,c,v,.013,.028,Y)
                fixed.box(v,(.104,.065,.132),PRIMER,edge=.009)
                fixed.bolt(v-Z*.064,-Z,.009,'Zinc')
                if not outer_flag:
                    # Diagonal supports end on reinforced pads just below
                    # the inboard service manifold and its comb of tubes.
                    pad=V((v.x+.059*e,1.035,min(2.19 if i==0 else 2.323,v.z+.08)))
                    link(fixed,v,pad,.016,.026,X,PRIMER)
                    fixed.box(pad,(.146,.062,.105),RIB,edge=.009)
                    for d in (-1,1):fixed.bolt(pad+X*d*.051+Y*.032,Y,.009,'Zinc')
            r.jack(which+' stay '+str(i+1),a,b,node,.031,collar=i==1)
        # Main ram, with a deeper lug and two diagonal feet on the rear web.
        if outer_flag:
            a=V((39.023,2.228,2.258))
            b=deck(40.541,2.946,.175)
        else:
            a=V((39.259,1.96,2.327))
            b=deck(40.557,1.968,.213)
        joint(fixed,a,.103,.051)
        for e in (-1,1):
            v=V((a.x+e*.157,2.23 if outer_flag else 1.97,a.z+.201))
            roof=min(surface(38,v.y,False)-.137,3.675)
            p=V((39.49 if outer_flag else 38.875,v.y,roof-.045))
            link(fixed,v,p,.023,.042,Y,PRIMER)
            fixed.box(p,(.152,.091,.058),ENAMEL,edge=.01)
            fixed.box(v,(.164,.07,.131),PRIMER,edge=.012)
            link(fixed,a+e*.081*Y,v,.018,.041,Y)
            for k in (-1,1):
                fixed.bolt(v+X*.053*k+Y*.037*(-1 if outer_flag else 1),Y*(-1 if outer_flag else 1),.01,'Zinc')
            fixed.hose([v+Z*.038,v+Z*.104+X*.082*e,a+Z*.095+X*.067*e,a+X*.06*e],.011,'Hose')
        if outer_flag:
            saddle=Parts()
            shoe(saddle,b,deck(b.x,b.y,.026),.033)
            r.mesh(saddle,'Centre • main jack shoe',centre,'link')
        else:
            shoe(g,b,deck(b.x,b.y,.026),.033)
        r.jack(which+' jack',a,b,centre if outer_flag else node,.046,True)
        r.mesh(g,which+' • forged carrier feet',node,'link')
    r.mesh(fixed,'Sills • jack frames and returned liner',role='sill')

def build(scene,root,source,drive):
    """Build only in root. Return replacement or omission by parked name."""
    paint()
    replacements=cuts(root,source)
    for s in (-1,1):
        nose(Bay(root,drive,s,NOSE))
        wing(Bay(root,drive,s,WING))
        body(Bay(root,drive,s,BODY))
    return replacements
