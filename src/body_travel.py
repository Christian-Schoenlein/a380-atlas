"""Body landing gear for the native Atlas motion study, metres, X aft.

The AC 2-7-0 leaves, aft fold (2-9-0), pintle frame and drag stay are
illustrated at the stations of the two existing Atlas models. Hidden
pivot and linkage dimensions and timing are artistic fits to that loft.
Nothing in the source aircraft is modified. Only conventional, sampled
object transforms drive the motion, including the individual oleo parts.
"""
from math import sin, cos, pi, tau, radians, atan2, sqrt
from types import SimpleNamespace
import bpy
import machinery as m
from machinery import V, Matrix, X, Y, Z, Parts, span, link, pin
from section import trans
from belly import keel
from retracted import BODY, finish, ferrule, label

T=Matrix.Translation
R=Matrix.Rotation
DOWN=V((36.854,2.632,.390))
UP=V(BODY[5:8])
DROP=radians(8)
TRIM=-BODY[8]
# The beam's transverse rocker is 164 mm above its middle axle.
ROCKER=Z*.164
P0=DOWN+R(-DROP,3,Y)@ROCKER
P1=UP+R(-TRIM,3,Y)@ROCKER
# The slightly swept hinge carries the truck inboard as it travels aft.
F=V((P1.x-P0.x,P1.y-P0.y,0)).normalized()
U=Z.cross(F)
OFFSET=.86
L0=3.36-P0.z
Q=P0-F*OFFSET+Z*L0
L1=sqrt((P1-Q).length_squared-OFFSET**2)
TURN=atan2((P1-Q).z,(P1-Q).dot(F))+atan2(L1,OFFSET)
HEAD=P0+Z*(L0-.995)
FRAMES=tuple(range(1,242))

def replace(name:str)->bool:
    return name.startswith('BU–')

def around(p,axis,a):
    return T(p)@R(a,4,axis)@T(-p)

def pose(f):
    t=trans(41,201,f)
    # First clear the forward intercept of the canoe with the leading
    # pair low, then recover the bogie trim as the oleo shortens.
    pitch=DROP+(TRIM-DROP)*t+.13*sin(pi*t)
    b=around(Q,U,-TURN*t)
    ram=b@T(Z*((L0-L1)*trans(.13,.96,t)))
    p=ram@P0
    beam=T(p)@R(-pitch,4,Y)@T(-ROCKER)
    return SimpleNamespace(f=f,t=t,b=b,ram=ram,beam=beam,
                           door=trans(1,41,f)-trans(201,241,f))

def mirror(v,s):
    return V((v.x,s*v.y,v.z))

def frame(a,b,normal):
    x=(b-a).normalized()
    z=x.cross(normal).normalized()
    y=z.cross(x)
    mat=Matrix((x,y,z)).transposed().to_4x4()
    mat.translation=a
    return mat

def joint(a,b,l,r,elbow):
    d=b-a
    u=d.normalized()
    v=(elbow-u*elbow.dot(u)).normalized()
    z=(l*l-r*r+d.length_squared)/2/d.length
    assert abs(z)<l,(tuple(a),tuple(b),d.length,l,r)
    return a+u*z+v*sqrt(l*l-z*z)

class Assembly:
    def __init__(self,parent,s,poses):
        self.s=s
        self.side='R' if s>0 else 'L'
        self.id='TB–'+self.side+' • '
        self.root=m.collection(self.id+'Body landing gear',parent)
        self.poses=poses
        self.flip=Matrix.Diagonal((1.,float(s),1.,1.))
        self.section('A  Pocket and mountings')

    def section(self,n):
        self.c=m.collection(self.id+n,self.root)

    def mesh(self,g,n,parent=None):
        obj=finish(g,self.id+n,self.c,self.s)
        if parent:obj.parent=parent
        return obj

    def motion(self,n,at,g=None):
        """One transform per subassembly. Keep quaternion signs continuous."""
        obj=(self.mesh(g,n) if g else m.instance(None,self.id+n,self.c))
        if g is None:obj.empty_display_size=.055
        obj.rotation_mode='QUATERNION'
        prev=None
        for p in self.poses:
            mat=self.flip@at(p)@self.flip
            q=mat.to_quaternion()
            if prev is not None and q.dot(prev)<0:q.negate()
            obj.location=mat.translation
            obj.rotation_quaternion=q
            obj.keyframe_insert('location',frame=p.f)
            obj.keyframe_insert('rotation_quaternion',frame=p.f)
            prev=q
        for fc in obj.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
        return obj

    def line(self,n,a,b,g,normal=Y,reverse=False):
        def at(p):
            x,y=a(p),b(p)
            if reverse:x,y=y,x
            return frame(x,y,normal)
        return self.motion(n,at,g)

    def stay(self,n,a,b,r=.05,normal=Y,spring=False):
        length=(b(self.poses[0])-a(self.poses[0])).length
        g=Parts()
        link(g,m.O,X*length,r*.54,r,Y)
        for t in (0,length):
            pin(g,X*t,Y,r*.82,r*1.23)
            g.rod(X*t-Y*r*.76,X*t+Y*r*.76,r*1.33,'Steel',24,edge=.005)
        for s in (-1,1):
            for t in (.139,.867):g.bolt(X*(length*t)+Y*r*.51*s,Y*s,r*.192,'Zinc')
            if spring:
                u=Y*r*1.46*s
                p=u+X*(length*.16);v=u+X*(length*.82)
                g.rod(p,v,.011,'Titanium',12)
                for q in (p,v):
                    g.rod(q,q-u*.82,.019,'Steel',10)
                    g.bolt(q,Y*s,.014,'Zinc')
                g.hose([p+(v-p)*t+(Y*cos(17*tau*t)+Z*sin(17*tau*t))*.035
                        for t in span(0,1,155)],.0065,'Titanium',7,0)
        return self.line(n,a,b,g,normal)

    def jack(self,n,a,b,r=.046,normal=Y):
        """Interleaved cylinders with a separate hard chrome slider."""
        spans=[(b(p)-a(p)).length for p in self.poses]
        small,big=min(spans),max(spans)
        count=max(2,int(big/(small*.80))+1)
        for k in range(count):
            g=Parts()
            length=small*(.86 if k!=count-1 else .9)
            radius=r*(1-.45*k/(count-1))
            end=k==count-1
            g.rod(m.O,X*length,radius,'Chrome' if k else 'Casting',24,edge=.003)
            if k==0 or end:
                pin(g,m.O,Y,r*1.07,r*1.12)
                g.rod(X*r*.7,X*r*1.22,radius*1.13,'Steel',20,edge=.003)
            if not end:
                q=X*(length-r*.2)
                g.rod(q-X*r*.54,q,radius*1.16,'Titanium',20,edge=.003)
                g.rod(q,q+X*r*.1,radius*.98,'Seal',20)
            if not k:
                for t in (.22,.73):
                    p=X*(length*t)+Z*r*.97
                    ferrule(g,p,Z,r*.28,'!Anodized collar')
                g.hose([X*(length*t)+Z*r*v for t,v in ((.22,1.3),(.28,1.62),(.66,1.62),(.73,1.3))],r*.165,'Steel',8)
                for t in (.23,.70):
                    g.rod(X*(length*t),X*(length*t+.012),r*1.055,'!Yellow circuit',18)
            def point(p):
                x,y=a(p),b(p)
                return x+(y-x).normalized()*((y-x).length-length)*k/(count-1)
            suffix=' • '+str(k+1)
            self.line(n+suffix,a if not k or end else point,b,g,normal,end)

def truck(rig,source):
    rig.section('B  Bogie and wheel sets')
    root=rig.motion('Six-wheel beam',lambda p:p.beam)
    key='BU–'+rig.side+' • '
    xf=T(mirror(UP,rig.s))@R(-TRIM,4,Y)
    for n,o in source.items():
        if not n.startswith(key):continue
        part=n[len(key):]
        if part.startswith('Pocket'):
            data=o.data
            if 'Liners' in n:
                # The static pocket meets the closed back skin. Return the
                # lower edge above the carrier journals on a private copy.
                data=o.data.copy()
                data.name=rig.id+'Rebated pocket'
                for v in data.vertices:
                    if v.co.z>2.91:continue
                    h=v.co.z-keel(v.co.x,v.co.y)
                    v.co.z+=.202*trans(.74,.04,h)
                data.update()
            q=m.instance(data,rig.id+part,rig.root)
            q.matrix_world=o.matrix_world
            continue
        if not part.startswith(('0','Axle beam')):continue
        q=m.instance(o.data,rig.id+part,rig.c)
        q.parent=root
        q.matrix_basis=xf.inverted()@o.matrix_world
        if 'Tyre station' in o:
            q['Gear tyre']='B'
            q['Tyre station']=o['Tyre station']
            q['Unloaded diameter']=1.4
    g=Parts()
    # Rear steering knuckle, lock rams and return pipes on the unbraked axle.
    pin(g,X*1.70+Z*.114,Z,.196,.112)
    for i in (-1,1):
        a=X*.547+Z*.163+Y*i*.18
        b=X*1.56+Z*.215+Y*i*.247
        pin(g,b,Y,.064,.062)
        m.actuator(g,a,b,.059)
        link(g,b,X*1.704+Z*.083+Y*i*.21,.025,.052,Y)
        g.hose([b+Z*.05,b-X*.142+Z*.119,a+Z*.12,a-X*.114+Z*.013],.013,'!Flex sleeve')
        for q in (b,a):ferrule(g,q+Z*.062,Z,.012,'!Green circuit')
        # Progressive loops follow the two pairs of carbon brake stacks.
        for j in range(2):
            v=Y*i*(.208+.039*j)
            for x in (-1.7,0):
                path=[v+Z*.211,v+Z*(.244+.049*j)+X*(x*.4-.024),
                      v*1.11+X*(x-.054)+Z*(.245+.045*j),v*1.26+X*(x-.218)+Z*.196,
                      v*1.60+X*(x-.171)+Z*.092]
                g.hose(path,.012,'Braid' if j else 'Hose',9)
                ferrule(g,path[-1],path[-1]-path[-2],.013,'!Anodized collar')
    rig.mesh(g,'Steering yoke, locks and axle loops',root)

def strut(rig):
    rig.section('C  Pintle, ram and uplock')
    g=Parts()
    pivot=Q-U*.205
    pin(g,pivot,U,.356,.108)
    for i in (-1,1):
        a=pivot+U*(.286*i)
        g.rod(a-U*.064,a+U*.064,.14,'Steel',32,edge=.009)
        g.rod(a-U*.042,a+U*.042,.149,'Casting',32,edge=.006)
        g.box(a+Z*.313,(.194,.127,.391),'!Grey primer',edge=.021)
        g.box(a+Z*.48,(.268,.213,.049),'Casting',edge=.009)
        for k in (-1,1):
            link(g,a+X*.078*k+Z*.073,a+X*.113*k+Z*.427,.026,.045,U)
            for h in (.18,.39):g.bolt(a+X*.08*k+Z*h+U*.065*i,U*i,.015,'Zinc')
    rig.mesh(g,'Split pintle bearings and web doublers')
    g=Parts()
    tags=Parts()
    for i in (-1,1):
        a=pivot+U*(.19*i)
        b=HEAD+U*(.138*i)
        link(g,a,b,.059,.093,U)
        for k in (-1,1):
            link(g,a+U*k*.046,b+U*k*.046,.012,.104,U,'!Grey primer')
        g.rod(a-U*.058,a+U*.058,.143,'Casting',32,edge=.008)
        for t in (.15,.45,.82):
            q=a+(b-a)*t
            g.bolt(q+U*.056*i,U*i,.014,'Zinc')
        link(g,a+Z*.02,b-Z*.287,.039,.053,U)
        # Serrated bulkhead fittings and two clamped brake pipes follow
        # the upper forging, with the original well register on a pad.
        d=(b-a).normalized()
        v=U.cross(d).normalized()
        n=d.cross(v)*i
        p=a+(b-a)*.647+n*.061
        rot=Matrix((d*i,v,n)).transposed()
        g.box(p,(.214,.111,.019),'Steel',rot,.004)
        label(tags,p+n*.0105,d*i,v,.167,4+i,rig.s)
        for k in (-1,1):
            for m1 in (-1,1):
                g.bolt(p+n*.01+d*.096*k+v*.039*m1,n,.006,'Zinc')
            x=a+(b-a)*.21+n*.067+v*.075*k
            y=a+(b-a)*.80+n*.067+v*.075*k
            g.rod(x,y,.009,'Steel',10)
            for u in (x,y,x+(y-x)*.475):
                ferrule(g,u,d,.010,'!Green circuit' if k>0 else '!Yellow circuit')
                g.rod(u+d*.038,u+d*.038-n*.04,.009,'Titanium',8)
            g.hose([x,x-d*.07,a+(b-a)*.1+n*.04,a+(b-a)*.058],.009,'Hose',7)
            g.hose([y,y+d*.076,b+n*.041-v*.048,b-Z*.141],.009,'Braid',7)
    pin(g,HEAD,U,.237,.126)
    def ring(a,b,r,k,end=None):
        g.rod(HEAD-Z*a,HEAD-Z*b,r,k,42,end,.007)
    ring(-.094,.793,.172,'Casting',.184)
    for a,h,w,k in [(-.02,.054,.188,'Steel'),(.166,.05,.197,'Casting'),
                    (.302,.037,.199,'Steel'),(.618,.068,.207,'Casting'),
                    (.681,.034,.21,'Zinc'),(.713,.078,.199,'Titanium'),(.786,.013,.162,'Seal')]:
        ring(a,a+h,w,k)
    for j in m.circle(18):
        v=F*cos(j)+U*sin(j)
        g.bolt(HEAD+v*.193-Z*.678,-Z,.009,'Steel')
        if cos(j)>.25:g.rod(HEAD+v*.174-Z*.197,HEAD+v*.185-Z*.62,.014,'Casting',12)
    # Loom combs, delivery/return tubes and colour-coded unions.
    for i in (-1,1):
        for j,k in enumerate(('!Green circuit','!Anodized collar','!Bound loom','!Yellow circuit')):
            v=U*i*.214+F*((j-1.5)*.032)
            a=HEAD+v-Z*.624
            b=HEAD+v-Z*.107
            g.rod(a,b,.011,'Steel',10)
            for q in (a,b,(a+b)*.5):ferrule(g,q,Z,.011,k)
            g.hose([b,b+Z*.125,pivot+v+F*.234-Z*.143,pivot+U*i*.239+F*.026],.010,'Braid')
        for t in (.13,.36,.606):
            a=HEAD+U*(i*.199)-Z*t
            g.rod(a-F*.079,a+F*.079,.021,'Casting',12)
            g.bolt(a+U*i*.026,U*i,.009)
    barrel=rig.motion('Folding pintle frame and outer cylinder',lambda p:p.b,g)
    rig.mesh(tags,'Pintle inspection plates',barrel)
    g=Parts()
    g.rod(P0,P0+Z*.245,.164,'Casting',38,.147,.008)
    g.rod(P0+Z*.21,P0+Z*1.124,.141,'Chrome',44,edge=.005)
    for t,r in ((.043,.184),(.201,.165),(.257,.149)):
        g.rod(P0+Z*t,P0+Z*(t+.021),r,'Titanium',42,edge=.004)
    pin(g,P0,Y,.213,.121)
    for i in (-1,1):
        a=P0+U*(.184*i)
        g.box(a+Z*.146,(.147,.052,.061),'Casting',edge=.008)
        for j in range(3):
            b=a+F*((j-1)*.044)
            ferrule(g,b+Z*.184,Z,.012,'!Green circuit')
            g.hose([b+Z*.177,b+Z*.244,b+Z*.292+U*.03*i,b+Z*.293+U*.04*i-F*.06,b+Z*.222-F*.071],.011,'Hose')
    for i in (-1,1):
        p=P0+Z*.260-F*.100
        g.rod(p+U*i*.145,p+U*i*.272,.041,'Casting',18,edge=.005)
        g.bolt(p+U*i*.283,U*i,.015,'Zinc')
    rig.motion('Lower forging, chrome and service loops',lambda p:p.ram,g)
    g=Parts()
    pin(g,HEAD-Z*.545-F*.115,U,.272,.043)
    rig.mesh(g,'Slave link journal',barrel)
    # The crossing links rotate on real knee and end centres. The links keep
    # their length as the polished piston retracts into the outer cylinder.
    for i,name in ((1,'Torque'),(-1,'Slave')):
        if i>0:
            low,high=P0+Z*.184+F*.079,HEAD-Z*.566+F*.096
            l,r=.523,.558
        else:
            low,high=P0+Z*.260-F*.100,HEAD-Z*.545-F*.115
            l,r=.647,.381
        a=lambda p:p.ram@low
        b=lambda p:p.b@high
        knee=lambda p:joint(a(p),b(p),l,r,p.b.to_3x3()@F*i)
        for j in (-1,1):
            def side(fn):
                return lambda p:fn(p)+U*j*(.107 if i>0 else .253)
            rig.stay(name+' link '+str(j),side(a),side(knee),.046,U)
            rig.stay(name+' fork '+str(j),side(knee),side(b),.048,U)
    # Two-part drag stay. The extended joint is almost straight. The links
    # fold into the clear aisle between the two wheel banks.
    a=lambda p:p.b@(HEAD+F*.151-Z*.200)
    c=lambda p:V((38.92,2.486,3.655))
    length=(a(rig.poses[0])-c(None)).length+.020
    knee=lambda p:joint(a(p),c(p),length*.702,length*.298,-Z)
    g=Parts()
    q=c(None)
    pin(g,q,Y,.332,.085)
    g.box(q+Z*.155,(.402,.659,.131),'!Grey primer',edge=.012)
    for i in (-1,1):
        s=Y*i*.265
        g.box(q+s+Z*.064,(.241,.09,.232),'Casting',edge=.019)
        for e in (-1,1):g.bolt(q+s+X*.091*e+Y*i*.047,Y*i,.016,'Zinc')
    rig.mesh(g,'Drag stay upper yoke')
    for i in (-1,1):
        shift=Y*i*.305
        a1=lambda p:a(p)+shift
        k1=lambda p:knee(p)+shift
        c1=lambda p:c(p)+shift
        rig.stay('Lower dragstay '+str(i),a1,k1,.061)
        rig.stay('Upper dragstay '+str(i),k1,c1,.064,spring=True)
    g=Parts()
    pin(g,a(rig.poses[0]),Y,.339,.062)
    rig.mesh(g,'Dragstay crosshead',barrel)
    rig.jack('Retraction jack',lambda p:V((38.02,2.525,3.743)),
             lambda p:p.b@(HEAD-F*.167-Z*.354),.067)
    g=Parts()
    pin(g,V((38.02,2.525,3.743)),Y,.146,.069)
    for i in (-1,1):
        g.box((38.02,2.525+i*.101,3.786),(.173,.072,.191),'Casting',edge=.019)
    rig.mesh(g,'Retraction jack clevises')
    rig.jack('Bogie pitch cylinder',lambda p:p.b@(HEAD+F*.146-Z*.473),
             lambda p:p.beam@V((1.14,.0,.216)),.057)
    # Fairing wraps the deployed sleeve. A scarfed centre shutter replaces
    # this panel in the stowed silhouette.
    g=Parts()
    for ya,yb,xa,xb in ((2.282,2.992,36.182,36.617),(2.282,2.992,37.041,37.241),
                        (2.282,2.417,36.617,37.041),(2.847,2.992,36.617,37.041)):
        panel(g,xa,xb,ya,yb)
    for i in (-1,1):
        for x in (36.22,37.198):
            q=surf(x,2.632+i*.309,.017)
            pin(g,q,X,.044,.023)
    for i in (-1,1):
        q=V((36.81,2.632+i*.258,1.81))
        g.box(q,(.588,.043,.071),'!Grey primer',edge=.011)
        for k in (-1,1):g.bolt(q+X*k*.224+Y*i*.024,Y*i,.012)
    centre=V((36.81,2.632,1.81))
    def saddle(p):
        return p.b@around(centre,Y,TURN*.945*trans(.15,.915,p.t))
    rig.motion('Leg saddle and return plates',saddle,g)
    g=Parts()
    g.rod(P0+Z*1.193,P0+Z*1.253,.231,'Seal',48,edge=.011)
    g.rod(P0+Z*1.183,P0+Z*1.219,.247,'Casting',48,edge=.005)
    pin(g,centre,Y,.277,.033)
    for i in (-1,1):
        link(g,centre+Y*i*.258,HEAD+U*i*.167-Z*.343,.021,.034,U)
    rig.mesh(g,'Saddle collar and swivel',barrel)

def surf(x,y,h=0):
    return V((x,y,keel(x,y)+h))

def leaf_pose(p,outer):
    # Break the perimeter seal first. The offset hinge carriers swing
    # laterally so the trailing pair can hang nose-low during extraction.
    d=p.door
    clear=trans(.05,.46,d)
    roll=trans(.35,1,d)
    sweep=trans(.51,1,d)
    z=-.137*trans(0,.15,d)
    if outer:
        h=V((0,3.88,2.185))
        shift=Y*(1.331*clear-.865*sweep)+Z*(z-.057*sweep)
        a=radians(99)*(.086*clear+.914*roll)
    else:
        h=V((0,.965,1.81))
        shift=Y*(-.751*clear+.689*sweep)+Z*(z-.121*trans(0,.15,d))
        a=-radians(94)*(.092*clear+.908*roll)
    return T(shift)@around(h,X,a)

def panel(g,xa,xb,ya,yb):
    xx=span(xa,xb,max(4,round((xb-xa)/.093)))
    yy=span(ya,yb,max(5,round((yb-ya)/.033)))
    for h,k in ((-.006,'Pearl'),(.016,'!Sealed sandwich')):
        g.rows([[surf(x,y,h) for y in yy] for x in xx],k,False,True,rev=h>0)
    for i,x in enumerate((xa,xb)):
        g.rows([[surf(x,y,h) for h in (-.006,.016)] for y in yy],'Seal',False,True,rev=not i)
        g.hose([surf(x,y,-.005) for y in yy],.003,'Joint',7,0)
    for i,y in enumerate((ya,yb)):
        g.rows([[surf(x,y,h) for h in (-.006,.016)] for x in xx],'Seal',False,True,rev=i==1)
        g.hose([surf(x,y,-.005) for x in xx],.003,'Joint',7,0)
        if y>3.78:continue
        v=y+(.047 if not i else -.047)
        for x in span(xa+.07,xb-.07,max(2,round((xb-xa)/.119))):
            g.rod(surf(x,v,-.003),surf(x,v,-.01),.006,'Titanium',10)

def rib(g,x,a,b,h):
    # Formed top flange, perforated web and drawn rims.
    n=round((b-a)/.23)
    for j in range(n):
        y=a+(b-a)*(j+.5)/n
        def row(inner):
            for t in m.circle(16):
                c=cos(t);s=sin(t)
                k=.69 if inner else 1/max(abs(c),abs(s))
                yield surf(x,y+(b-a)*.5/n*k*c,.022+h*.5*(1+k*s))
        g.rows([row(False),row(True)],'!Grey primer',True,False)
        g.hose(list(row(True)),.0043,'Casting',6,0,True)
    yy=span(a,b,24)
    for t in (.021,.022+h):
        g.rows([[surf(x+dx,y,t+dz) for dx,dz in ((-.022,-.005),(.022,-.005),(.022,.005),(-.022,.005))]
                for y in yy],'!Chromate' if t<.03 else 'Casting',True,False,True,True)
    for y in yy[2:-1:4]:
        g.bolt(surf(x,y,.026+h),Z,.0068,'Zinc')

def doors(rig):
    rig.section('D  Sill, doors and linkage')
    xa,xb,split=35.685,40.825,2.25
    cut0,cut1,split2=36.052,37.394,3.037
    for outer,key in ((False,'Inner'),(True,'Outer')):
        g=Parts()
        if outer:
            panel(g,xa,xb,split2,3.897)
            for x1,x2 in ((xa,cut0-.008),(cut1+.007,xb)):
                panel(g,x1,x2,split+.005,split2-.004)
        else:
            panel(g,xa,xb,.944,split-.005)
        for x in span(xa+.09,xb-.09,17):
            a,b=(split2+.048 if cut0-.025<x<cut1+.024 else split+.074,3.67) if outer else (1.004,split-.061)
            rib(g,x,a,b,.065 if outer else .059)
        for y in ((3.125,3.618) if outer else (1.031,2.184)):
            g.hose([surf(x,y,.028) for x in span(xa+.075,xb-.075,64)],.013,'!Grey primer',9,0)
        y=3.512 if outer else 1.108
        for x in span(xa+.17,xb-.17,5):
            q=surf(x,y,-.009)
            g.rod(q+Z*.005,q-Z*.003,.032,'Joint',24)
            g.rod(q-Z*.002,q-Z*.005,.026,'Porcelain',24)
            g.box(q-Z*.006,(.032,.006,.003),'Titanium')
            for d in (-1,1):g.rod(q+Y*.072*d,q+Y*.072*d-Z*.005,.007,'Steel',10)
        def rotate(p):return leaf_pose(p,outer)
        obj=rig.motion(key+' main door',rotate,g)
        obj['Gear leaf']='B'
    g=Parts()
    splitx=36.763
    # The free edge returns on itself clear of the longitudinal beam. The
    # two pieces straighten only once the main panel is clear of the leg.
    pivot=surf(cut0+.013,2.64,-.016)
    elbow=surf(splitx,2.64,-.046)
    def shutter(p):
        return leaf_pose(p,True)@around(pivot,Y,radians(92)*(1-trans(52,106,p.f)))
    def flap(p):
        return shutter(p)@around(elbow,Y,radians(122)*(1-trans(41,81,p.f)))
    for a,b,ax,key,fn in ((cut0+.012,splitx-.009,pivot,'Centre shutter',shutter),
                          (splitx+.009,cut1-.009,elbow,'Shutter return',flap)):
        g=Parts()
        panel(g,a,b,split+.005,split2-.01)
        for x in (a+.105,b-.106):rib(g,x,split+.058,split2-.063,.047)
        # Express both leaves in their hinge frames. Interpolating a
        # rotation 36 m from the origin makes the two short leaves jump
        # across one another between samples, even at small angular steps.
        g.v=[tuple(V(co)-ax) for co in g.v]
        ob=rig.motion(key,lambda p:fn(p)@T(ax),g)
        ob['Gear leaf']='B'
        g=Parts()
        for k in (-1,1):
            q=ax+Y*k*.28
            pin(g,q,Y,.049,.016)
            t=surf(a+.102,q.y,.019)
            link(g,q,t,.013,.017)
            g.bolt(t,Z,.007,'Zinc')
        g.v=[tuple(V(co)-ax) for co in g.v]
        rig.mesh(g,key+' • hinge straps',ob)

def carriers(rig):
    # Forward and rear scissors stow longitudinally in shallow sill pockets.
    # Their differential reach pulls each door away from the unloaded tyres
    # before it rotates to the angular stops shown in AC 2-7-0.
    fixed=Parts()
    for outer,key in ((False,'I'),(True,'O')):
        for k,x in enumerate((35.982,37.608,39.441,40.551),1):
            ident=key+str(k)
            v=1 if k<3 else -1
            relief=.036 if outer and k==3 else 0
            q=surf(x,3.595,.094-relief) if outer else surf(x,1.359,.112)
            a=surf(x,3.544 if outer else 1.352,.083-relief)
            span0=.782 if outer else .566
            root=lambda p:q
            tip=lambda p:leaf_pose(p,outer)@a
            mid=lambda p:joint(root(p),tip(p),span0,span0,X*v)
            rig.stay('Carrier shoulder '+ident,root,mid,.031,Z)
            rig.stay('Carrier fold '+ident,mid,tip,.028,Z)
            anchor=surf(x,3.685 if outer else 1.357,.193)
            pin(fixed,q,X,.058,.031)
            link(fixed,q,anchor,.033,.039,X)
            fixed.box(anchor,(.169,.065,.132),'!Grey primer',edge=.009)
            for i in (-1,1):
                fixed.bolt(anchor+X*i*.061-Z*.064,-Z,.01,'Zinc')
            if k in (1,3):
                j=surf(x+.82,3.628 if outer else 1.347,.105)
                pin(fixed,j,X,.046,.039)
                link(fixed,j,j+Z*.09+Y*(.069 if outer else -.079),.033,.04,X)
                rig.jack('Actuator '+ident,lambda p:j,tip,.032,Z)
    rig.mesh(fixed,'Sill castings and carrier journals')
    g=Parts()
    # Panel breaks follow the existing aperture. A continuous dark return
    # sits behind the running gap even at the sharply upswept rear corner.
    for y,dy in ((.939,1),(3.902,-1)):
        xx=span(35.677,40.833,81)
        g.rows([[surf(x,y+a*dy,h) for a,h in ((-.008,.021),(.013,.029),
                (.013,.045),(-.008,.034))] for x in xx],'Seal',True,True,True,dy<0)
    for x,dx in ((35.679,1),(40.831,-1)):
        yy=span(.938,3.902,86)
        g.rows([[surf(x+a*dx,y,h) for a,h in ((-.008,.021),(.013,.029),
                (.013,.045),(-.008,.034))] for y in yy],'Seal',True,True,True,dx>0)
    rig.mesh(g,'Sill • pressure beads')

def returns(rig):
    # The canoe opening is wider than the original lined pocket. Close
    # the space behind each hinge with a shallow removable service tray.
    g=Parts()
    xx=span(35.684,40.826,77)
    for y0,y1,d in ((.943,1.346,1),(3.709,3.897,-1)):
        yy=span(y0,y1,14)
        g.rows([[surf(x,y,.228) for y in yy] for x in xx],'!Sealed sandwich',False)
        y=y0 if d>0 else y1
        g.rows([[surf(x,y,h) for h in (.033,.228)] for x in xx],'!Grey primer',False,True,rev=d<0)
        g.hose([surf(x,y+d*.024,.215) for x in xx],.012,'!Sealing compound',9,0)
        for k,x in enumerate(span(xx[0]+.053,xx[-1]-.053,17)):
            g.rows([[surf(x+a,j,.22+b) for a,b in ((-.017,-.011),(.017,-.011),(.017,.007),(-.017,.007))]
                    for j in yy],'!Chromate',True,False,True,True)
            for u in (y0+.032,y1-.032):g.bolt(surf(x,u,.209),-Z,.007,'Zinc')
            if k%3==1:
                q=surf(x,y+d*.086,.192)
                g.rod(q,q-Z*.023,.048,'Steel',24,edge=.005)
                g.rod(q-Z*.02,q-Z*.034,.037,'Bulb',24,.029,.004)
                for i in (-1,1):
                    a=q+X*.014*i
                    g.hose([a+Y*u-Z*v for u,v in ((-.041,.015),(-.022,.037),(.022,.037),(.041,.015))],.0025,'Steel',7)
        if d<0:continue
        for j in range(3):
            y=1.016+.046*j
            line=[surf(x,y,.167) for x in xx[2:-2]]
            g.hose(line,.011,'Braid' if j==2 else 'Steel',10,0)
            for p in line[2:-2:6]:
                ferrule(g,p,X,.011,('!Yellow circuit','!Green circuit','!Bound loom')[j])
                g.rod(p+X*.048,p+X*.048+Z*.058,.012,'!Grey primer',8)
        for x in (36.936,38.151,39.041,40.081):
            q=surf(x,1.218,.195)
            g.box(q,(.204,.141,.064),'!Grey primer',edge=.009)
            for e in (-1,1):
                for i in (-1,1):g.bolt(q+X*.082*e+Y*.051*i-Z*.032,-Z,.007)
                a=q+X*.046*e-Z*.032
                g.rod(a,a-Z*.023,.015,'Titanium',14)
                g.rod(a-Z*.018,a-Z*.028,.012,'!Anodized collar',8)
    for x0,x1,d in ((35.683,35.727,1),(40.787,40.827,-1)):
        yy=span(.944,3.896,74)
        g.rows([[surf(x,y,.228) for x in (x0,x1)] for y in yy],'!Sealed sandwich',False,True,rev=True)
        x=x0 if d>0 else x1
        g.rows([[surf(x,y,h) for h in (.035,.228)] for y in yy],'!Grey primer',False,True,rev=d>0)
    rig.mesh(g,'Pocket • Return trays, pipe combs and lamps')

def build(source:dict[str,bpy.types.Object],parent:bpy.types.Collection):
    poses=[pose(f) for f in FRAMES]
    for s in (-1,1):
        rig=Assembly(parent,s,poses)
        truck(rig,source)
        strut(rig)
        doors(rig)
        carriers(rig)
        returns(rig)
