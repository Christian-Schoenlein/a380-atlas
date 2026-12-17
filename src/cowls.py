"""Paired Trent 970 fan and exhaust doors for the linked motion file.
Open envelopes taken from Airbus AC A380 2-12, Figs. 010, 011, 012.
All linkages, backing panels and intermediate paths are illustrative.
"""
import bpy,bmesh,re
import numpy as np
from math import sin,cos,pi,radians,atan,acos,hypot
from mathutils import Vector as V,Matrix
from studio import Batch,collection,P,mat,area
import machinery as m

X,Y,Z=m.X,m.Y,m.Z
END=pi/2-atan(.385)
RAMP=.30
RAIL=1.316
GAP=.0022
def boundary(r):return atan(RAMP)+acos((RAIL+GAP)/(r*hypot(1.,RAMP)))
BTM=-pi/2
top=(0,0,-.038)
identity=Matrix.Identity(4)
MATCH=re.compile(r'^E([1-4])  (02 |03 |04 |05 |18 |Inboard vortex chine)')
def replace(name):
    return bool(MATCH.match(name))
def control(i,aft):
    return f'E{i} '+('aft cowls' if aft else 'fan doors')
def install(prop):
    for i in range(1,5):
        prop(control(i,False),0,1,'Raise both fan cowls to 50 degrees. Set 0.80 for the 40 degree position.')
        kind='reverser' if i in (2,3) else 'fan exhaust'
        prop(control(i,True),0,1,'Open the two '+kind+' cowls to 45 degrees. Set 0.778 for 35 degrees.')

def aircraft_envelope(i,aft):
    inner=i in (2,3)
    if aft:
        h=(1.808,2.146) if inner else (2.788,3.126)
        return [(35,5.80,h[0]),(45,6.32,h[1])]
    return [(40,6.95,2. if inner else 3.),(50,7.30,2.4 if inner else 3.4)]

def divide(data,planes,desc):
    """Cut the authored skin, hardware, duct and decal surfaces in engine coordinates."""
    if not planes:return data
    bm=bmesh.new()
    bm.from_mesh(data)
    for plane in planes:
        if not bm.faces:break
        center,normal=plane[:2]
        if len(plane)>2:
            # Bevel the rail at the crown while preserving the lower half.
            bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                plane_co=center,plane_no=normal,dist=2.e-6)
            def upper(f):
                v=f.calc_center_median()
                return v.z>-.038 and normal.dot(v-center)<-2.e-6
            discard=[f for f in bm.faces if upper(f)]
            if discard:bmesh.ops.delete(bm,geom=discard,context='FACES')
            continue
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
            plane_co=center,plane_no=normal,clear_inner=True,dist=2.e-6)
    if not bm.faces:bm.free();return None
    bmesh.ops.dissolve_degenerate(bm,dist=9.e-7,edges=bm.edges[:])
    loose=[v for v in bm.verts if not v.link_faces]
    if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
    if not bm.faces:bm.free();return None
    me=bpy.data.meshes.new(desc+' • '+data.name)
    for ma in data.materials:me.materials.append(ma)
    bm.normal_update();bm.to_mesh(me);bm.free();me.update()
    return me

def clipping(label):
    # The upper fixed segment stays with the pylon. Split the two doors
    # at six o'clock, then at their independent fore/aft joint.
    if label=='In':return [('Lip',0,[])]
    out=[]
    if label in ('03','04','05'):
        out.append(('Fixed',0,[((3.809 if label=='03' else 1.6301,0,0),-X)]))
    for aft in (False,True):
        if not aft and label in ('03','18'):continue
        region='Aft' if aft else 'Fan'
        cuts=[((3.811 if aft else 3.809,0,0),X if aft else -X)]
        if not aft:cuts.append(((1.632,0,0),X))
        if aft:
            bridge=cuts+[(top,Z)]
            for side in (-1,1):
                bridge.append(((0,side*(RAIL-GAP),-.038),(0,-side,-RAMP)))
            out.append((region,0,bridge))
        else:
            out.append((region,0,cuts+[((0,GAP,-.038),(0,1,.385)),((0,-GAP,-.038),(0,-1,.385))]))
        for side in (-1,1):
            bevel=(V((0,side*(RAIL+GAP),-.038)),V((0,side,RAMP)),True) if aft else ((0,side*GAP,-.038),(0,side,-.385))
            out.append((region,side,cuts+[((0,side*.0006,-.038),(0,side,0)),bevel]))
    return out

def fit(pivot,axle,door,i,side,aft,drive):
    # The rotation about the longitudinal hinge is combined with a short
    # translational component. Fit it to both published width & height pairs.
    coords=np.empty(len(door.data.vertices)*3,np.float32)
    door.data.vertices.foreach_get('co',coords)
    coords=coords.reshape(-1,3)
    base=np.array(axle.matrix_world)
    h=np.array((0,side*(.29 if aft else .34),1.655 if aft else 1.795))
    poses=aircraft_envelope(i,aft)
    prop=control(i,aft)
    corrections=[]
    for deg,width,floor in poses:
        angle=side*radians(deg)
        R=np.array(Matrix.Rotation(angle,3,'X'))
        pts=(coords-h)@R.T+h
        dy=width/2-(side*pts[:,1]).max()
        dz=(floor-((pts@base[2,:3]).min()+base[2,3]))/base[2,2]
        corrections.append((0,dy*side,dz))
    a=poses[0][0]/poses[1][0]
    drive(pivot,'rotation_euler',0,prop,f'u*{side*radians(poses[1][0]):.12f}')
    pivot.location=h
    pivot['Nominal pivot']=h.tolist()
    pivot['Cowl control']=prop
    pivot['Initial angle']=poses[0][0]
    pivot['Maximum angle']=poses[1][0]
    pivot['Width and height 1']=list(poses[0][1:])
    pivot['Width and height 2']=list(poses[1][1:])
    # Two-rate slider travel avoids extrapolating beyond either open pose.
    for j in (1,2):
        slope=corrections[0][j]/a
        extra=(corrections[1][j]-corrections[0][j])/(1.-a)-slope
        easing=f'+{side*.022}*min(1,u*21)*max(0,1-u*2.3)' if aft and j==1 else ''
        drive(pivot,'location',j,prop,f'{h[j]}+u*{slope:.9f}+max(0,u-{a:.9f})*{extra:.9f}'+easing)
    return V(h)

def surface(x,a,side,d=0.):
    return V((x,side*cos(a)*(m._cowl(x)-d),sin(a)*(m._cowl(x)-d)-.038))
def inside(x):
    return m.interpolate([(3.81,1.55),(4.60,1.542),(5.20,1.537),(5.82,1.545),(6.,1.551),(6.17,1.56)])(x)
def fittings(g,aft,side,primer,weave):
    # Forward doors are thin sandwich panels around the fan accessories.
    # Aft doors carry the much deeper bypass acoustic liners and cascades.
    lo,hi=(3.8188,6.165) if aft else (1.634,3.806)
    section=m.span(lo,hi,40)
    arc=m.span(BTM,END,92)
    def p(x,a,d=0.):
        # Both skins terminate on the same shallow scarf joint.
        end=boundary(m._cowl(x)-d)-.008 if aft else END-.002
        if a>END-.55:a=a+(end-END)*min(1.,(a-END+.55)/.55)
        return surface(x,a,side,d)
    def thickness(x):return m._cowl(x)-inside(x) if aft else .0082
    def inner(x,a,extra=0.):return p(x,a,thickness(x)+extra)
    def up(a):return V((0,side*cos(a),sin(a)))
    def wrap(a,b,n,offset=0):
        return [inner(x,a,offset) for x in m.span(lo+b,hi-b,n)]
    def dot(at,d,r,mm):
        g.cylinder(at,at+d*.0028,r,mm,8)
    if not aft:
        g.grid([[inner(x,a) for a in arc] for x in section],weave,s=True,rev=side>0)
        # Flush beaded channels on the backing sheet, doubler straps & screws.
        for j,x in enumerate((1.674,1.805,2.18,2.635,3.08,3.49,3.77)):
            w=.024 if j in (0,6) else .015
            g.grid([[inner(x+t,a,r) for a in arc] for t,r in ((-w,0),(-w+.004,.004),(w-.004,.004),(w,0))],
                   P.al if j in (0,6) else primer,rev=side>0)
            for a in m.span(BTM+.028,END-.028,26):
                dot(inner(x,a,.0039),-up(a),.0042,P.nickel)
        for j,a in enumerate((BTM+.039,BTM+.182,-.726,-.157,.55,1.008,END-.103,END-.032)):
            g.grid([[inner(x,a+t,d) for t,d in ((-.008,0),(-.005,.0032),(.005,.0032),(.008,0))] for x in section],
                   P.trim if j in (0,7) else primer,rev=side>0)
        for x,a in [(1.985,-.32),(2.425,-.87),(2.875,.27),(3.262,-.675),(3.62,-.09)]:
            # Oval local patches with countersunk round covers.
            q=inner(x,a,.001);n=up(a)
            g.cylinder(q,q-n*.003,.077,primer,32)
            g.ring(q-n*.003,n,.060,.002,P.al,28,5)
            for c,s in [(cos(t),sin(t)) for t in m.circle(6)]:
                dot(inner(x+.069*c,a+.036*s,.003),-n,.004,P.nickel)
    # Section returns showing wall thickness at both ends and on the two
    # longitudinal splits. The lower rail carries panel locks and tangs.
    for j,x in enumerate((lo,hi)):
        g.grid([[p(x,a,d) for a in arc] for d in (.001,thickness(x))],P.al if aft else P.trim,rev=bool(j)^(side<0))
        if aft:
            w=thickness(x)
            g.tube([p(x,a,.009) for a in arc],.0058,P.gasket,8)
            if w>.076:
                for k,a in enumerate(m.span(BTM+.068,END-.07,38)):
                    q=p(x,a,w*.5)
                    n=X if j else -X
                    g.cylinder(q,q+n*.003,.038,P.trim,16)
                    g.cylinder(q+n*.002,q+n*.004,.032,P.dark,16)
                    for d in (.018,w-.022):
                        dot(p(x,a,d),n,.007,P.nickel)
                for a in m.span(BTM+.025,END-.025,19):
                    g.cylinder(p(x,a,.014),p(x,a,w-.018),.0058,P.nickel,9)
    for j,a in enumerate((BTM,END)):
        g.grid([[p(x,a,.001),inner(x,a)] for x in section],P.trim if j else P.al,rev=bool(j)^(side<0))
        g.tube(wrap(a+(.009 if not j else -.009),.004,40,.0024),.0045,P.gasket,8)
        if aft:
            g.tube([p(x,a,.021) for x in section],.008,P.trim,9)
            if not j:
                for x in m.span(lo+.04,hi-.11,23):
                    q=.5*thickness(x)
                    g.cylinder(p(x,a,q),p(x,a,q)-Y*side*.004,min(q*.44,.027),P.gasket,14)
                    for d in (.019,thickness(x)-.019):
                        dot(p(x,a,d),-Y*side,.006,P.nickel)
    positions=(3.94,4.35,5.14,5.67,6.) if aft else (1.72,2.10,2.56,3.08,3.62)
    for x in positions:
        a=BTM+.03
        pt=inner(x,a,.0018)
        d=.014 if aft else .005
        g.box(pt,(.084,.09,d),P.al,.0016)
        g.box(pt+Z*d*.5,(.063,.041,.004),P.gasket,.0015)
        g.box(pt+Z*(d*.5+.0024),(.05,.022,.003),P.red,.0014)
    for x in ((4.057,4.897,5.59) if aft else (1.88,2.69,3.58)):
        a=END-.022
        c=inner(x,a,.003)
        g.cylinder(c-X*.071,c+X*.071,.011,P.trim,12)
        for t in (-.05,0,.05):
            g.cylinder(c+X*(t-.019),c+X*(t+.019),.0156,primer,14)
    return g

def build(source,parent,drive):
    parts={}
    store={}
    primer=mat('Nacelles • Chromated frames','98976e',.38,.49,noise=(164,.04,.00007))
    weave=mat('Nacelles • Fan door liner','798388',.36,.63,noise=(290,.12,.00011))
    def empty(name,group,par=None,pos=(0,0,0)):
        ob=bpy.data.objects.new(name,None)
        group.objects.link(ob)
        ob.empty_display_size=.019
        ob.parent=par
        ob.location=pos
        return ob
    def add(data,name,par,group,xyz=(0,0,0)):
        o=bpy.data.objects.new(name,data)
        group.objects.link(o)
        o.parent=par
        o.location=xyz
        return o

    def links(group,axle,pivot,h,i,side,aft,label):
        prop=control(i,aft)
        for j,x in enumerate((4.057,4.897,5.59) if aft else (1.88,2.69,3.58)):
            def attach(title,u,v,kind):
                n=label+' / '+title
                a=empty(n+' • Base',group,axle,u)
                b=empty(n+' • Tang',group,pivot,v-h)
                if kind not in store:
                    g=Batch()
                    if kind=='Joints':
                        g.box((0,.50,0),(.083,1.,.026),P.trim,.0068)
                        g.box((0,.48,0),(.065,.76,.032),P.al,.005)
                        for y in (.057,.93):
                            g.cylinder((-.054,y,0),(.054,y,0),.021,primer,14)
                            g.cylinder((-.056,y,0),(.056,y,0),.012,P.nickel,10)
                    else:
                        for r,y0,y1,ma in [(.014,0,.61,P.nickel),(.0102,.59,1,P.al),(.016,.09,.16,P.red),(.017,.554,.611,P.trim),(.015,.245,.47,P.yellow)]:
                            g.cylinder((0,y0,0),(0,y1,0),r,ma,14)
                        for y0 in (.255,.286,.317):
                            g.cylinder((0,y0,0),(0,y0+.013,0),.0157,P.ink,12)
                        for y in (.012,.991):
                            g.cylinder((-.026,y,0),(.026,y,0),.018,P.al,14)
                            g.cylinder((-.028,y,0),(.028,y,0),.011,P.trim,10)
                    obj=g.finish(n,group)
                    store[kind]=obj.data
                    obj.parent=a
                else:obj=add(store[kind],n,a,group)
                con=obj.constraints.new('STRETCH_TO')
                con.target=b;con.rest_length=1.;con.keep_axis='PLANE_X';con.volume='NO_VOLUME'
                obj['Cowl attachment']=prop
                if kind!='Joints':
                    for coord in ('hide_render','hide_viewport'):
                        drive(obj,coord,None,prop,'u<.12')
            rad=inside(x) if aft else m._cowl(x)-.0082
            q=surface(x,(boundary(rad-.003)-.047 if aft else END-.024),side,m._cowl(x)-rad+.003)
            attach('Swing link '+str(j+1),surface(x,(boundary(m._cowl(x)-.063) if aft else END)+.044,side,.063),q,'Joints')
            if j==1:continue
            if aft:
                attach('Hold-open stay '+str(1+j//2),surface(x,boundary(m._cowl(x)-.149)+.077,side,.149),
                       surface(x,.154,side,m._cowl(x)-rad),'Stays')
            else:
                attach('Hold-open stay '+str(1+j//2),surface(x,.444,side,m._cowl(x)-1.543),
                       surface(x,-.488,side,.014),'Stays')

    for i in range(1,5):
        prefix='E'+str(i)+'  '
        objs={n[len(prefix):len(prefix)+2]:o for n,o in source.items() if n.startswith(prefix) and replace(n)}
        assert len(objs)==(6 if i in (2,3) else 5),list(objs)
        group=collection(prefix+'Nacelle access',parent)
        axle=empty(prefix+'Cowl datum',group)
        axle.matrix_world=objs['02'].matrix_world.copy()
        movers={}
        for aft in (False,True):
            for side in (-1,1):
                name=prefix+('Reverser' if i in (2,3) else 'Fan exhaust') if aft else prefix+'Fan cowl'
                name+=' • '+('LH' if side<0 else 'RH')
                mov=collection(name,group)
                pivot=empty(name+' • Hinge',mov,axle)
                movers[aft,side]=(mov,pivot,name)
        def record(key,data,desc,ob):
            o=add(data,desc+' / '+ob.name,target,folder)
            o['Source object']=ob.name
            o['Cowl segment']=desc
            if key is not None:
                aft,side=key
                o['Cowl control']=control(i,aft)
                o['Cowl side']=side
            return o
        patches={}
        for label,ob in sorted(objs.items()):
            error=max(abs(f) for row in (ob.matrix_world-axle.matrix_world) for f in row)
            assert error<1.e-5,(ob.name,error)
            for region,side,cuts in clipping(label):
                aft=region=='Aft'
                if label=='In':side=1 if i<=2 else -1
                desc=region+' '+{-1:'LH',1:'RH',0:'bridge'}[side]
                slot=(ob.data,desc)
                if slot not in parts:parts[slot]=divide(ob.data,cuts,desc)
                data=parts[slot]
                if not data:continue
                if not side:
                    target=axle;folder=group
                    record(None,data,desc,ob)
                    continue
                folder,target,name=movers[aft,side]
                obj=record((aft,side),data,desc,ob)
                if label=='02':patches[aft,side]=obj
        for (aft,side),(group_,pivot,name) in movers.items():
            skin=patches[aft,side]
            h=fit(pivot,axle,skin,i,side,aft,drive)
            # Pivots remain in unmoved engine coordinates. The cut skin,
            # chevrons, labels, hardware and duct wall all use one datum.
            for o in group_.objects:
                if o.parent==pivot:o.location=-h
            key=('Details',aft,side)
            if key not in store:
                obj=fittings(Batch(),aft,side,primer,weave).finish(name+' / Inner frame',group_)
                store[key]=obj.data;obj.parent=pivot;obj.location=-h
            else:obj=add(store[key],name+' / Inner frame',pivot,group_,-h)
            obj['Cowl control']=control(i,aft)
            obj['Cowl side']=side
            links(group_,axle,pivot,h,i,side,aft,name)
        for side in (-1,1):
            # Soft local work lamps come on as the covers are raised.
            for aft in (False,True):
                x=4.92 if aft else 2.8
                n=prefix+('Aft' if aft else 'Fan')+' work light '+('L' if side<0 else 'R')
                lamp=area(n,(x,side*3.48,-1.62),(x,.97*side,-.16),1.87,0,group,(1.,.947,.891),.784)
                lamp.parent=axle
                drive(lamp.data,'energy',None,control(i,aft),'u*'+str(88 if aft else 63))
    print('Access panels',len(parts),'distinct segments,',len(store),'shared hinge and lining meshes',flush=True)

