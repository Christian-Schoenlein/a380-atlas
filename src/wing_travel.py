"""Wing undercarriage study for the landing chapter.

The wing pintle and wheel centres are those of retracted.py. Aircraft
Characteristics 2-7-0 and 2-9-0 supply the door and linkage arrangement.
The pin centres, stay lengths, spring travel and ram timing here are fitted
for this particular loft. All motion is baked as ordinary object transforms.
"""
from math import acos, sin, cos, tau, radians, sqrt, hypot, ceil
import bpy
import machinery as m
from machinery import X, Y, Z, V, Matrix, Parts, span, link, pin
import retracted as up
from studio import collection
from section import trans, mix
from belly import keel
from foils import wing

Q=up.WROOT
P=V(up.WING[5:8])
L=(Q-P).length
TILT=acos((Q.z-P.z)/L)
RADIAL=V((Q.x-P.x,Q.y-P.y,0)).normalized()
PINTLE=RADIAL.cross(Z)
F0,F1=32.435,34.231
HINGE=6.733
LIP=4.392
MAIN=V((0,1.701,1.651))
OUTER=V((33.325,HINGE,3.555))
HINGE_AXIS=V((1,0,.060)).normalized()
FAIRING=V((33.325,5.822,3.347))
FAIRING_AXIS=V((1,0,.067)).normalized()
I=Matrix.Identity(4)
T=Matrix.Translation
RX=lambda a:Matrix.Rotation(a,4,'X')
RY=lambda a:Matrix.Rotation(a,4,'Y')


def replace(name):
    return name.startswith('WU–')


def cuts(name):
    """Continue the stowed passage to the underwing skin. The inclined
    ceiling leaves the upper covers and spoiler beds intact."""
    regions=[]
    for s,where in ((-1,'Port'),(1,'Starboard')):
        side='L' if s<0 else 'R'
        x0,x1=F0,F1
        a,b=3.595,HINGE
        low=2.025
        roof=-Z+Y*(.343*s)-X*.269
        k=roof.dot(V((33.38,s*4.4,3.696)))
        if name==where+' • fixed wing lower cover':
            # Narrow return at the forward chine. Only the leading 8 cm
            # of the existing main door reach the bottom wing skin.
            lip=[(X,30.902),(-X,-31.014),(s*Y,3.862),(-s*Y,-3.937),(Z,2.483),(-Z,-2.62)]
            regions.append((lip,(30.902,3.862 if s>0 else -3.937,2.483),
                            (31.014,3.937 if s>0 else -3.862,2.62),'W'+side+' • Forward rebate'))
        if name in [where+' • Belly fairing',where+' • Pack outlets, saddle & door lines']:
            a=3.919
        elif name not in [where+' • fixed wing lower cover',where+' • Flap root',
                          where+' • Inner flap',side+' • Field, seams, tank lids & static wicks',
                          side+' • Flap and aileron skeletons',side+' • Trailing edge webs']:
            continue
        planes=[(X,x0),(-X,-x1),(Y*s,a),(-Y*s,-b),(Z,low),(roof,k)]
        regions.append((planes,(x0,a if s>0 else -b,low),(x1,b if s>0 else -a,4.78),'W'+side+' • Pintle hatch'))
    return regions


def basis(x,y,z):
    return Matrix((x,y,z)).transposed().to_4x4()


def pivot(q,r):
    return T(q)@r@T(-q)


def hinge(a,b,n,la,lb,sgn=1):
    """Elbow at the intersection of two circles in the hinge plane."""
    d=b-a
    l=d.length
    j=(la*la-lb*lb+l*l)/(2*l)
    h2=la*la-j*j
    if h2<-.00001:raise ValueError(('Overextended stay',l,la,lb))
    return a+d*(j/l)+n.cross(d).normalized()*(sgn*sqrt(max(0,h2)))


def along(a,b,axis):
    z=(b-a).normalized()
    y=z.cross(axis).normalized()
    return T(a)@basis(y.cross(z),y,z)


def state(frame):
    """Construct positive-Y kinematics only. The opposite side mirrors
    each coordinate frame and each local part separately."""
    # Let the forward axle of the body truck leave the aft edge of the
    # wing door's arc. The two main units clear one another in this order
    # in both directions. The duration is specific to the demonstration.
    t=trans(99,201,frame)
    door=trans(59,99,frame)-trans(201,241,frame)
    R=Matrix.Rotation(-TILT*t,4,PINTLE)@basis(PINTLE,RADIAL,Z)
    B=RX(up.WING[8]*t)@RY(-radians(6.5)*(1-trans(.04,.44,t)))
    d=mix(3.564,L,trans(.04,.65,t))
    p=Q-(R@Z)*d
    axle=p+B@(Z*.164)
    # The cardan is free to trim the beam relative to the pintle. Align
    # the barrel with its actual lower journal, including the .164 m offset.
    normal=(Q-axle).normalized()
    v=normal.cross(PINTLE).normalized()
    A=basis(v.cross(normal),v,normal)
    leg=T(Q)@A
    ram=T(axle)@A
    bogie=T(p)@B
    main=pivot(MAIN,RX(-radians(79)*door))
    angle=73*(1-t)+13*t*(1-trans(230,241,frame))
    upper=pivot(OUTER,Matrix.Rotation(radians(angle),4,HINGE_AXIS))
    fair=upper@pivot(FAIRING,Matrix.Rotation(radians(3.85*sin(t*tau*.5)),4,FAIRING_AXIS))
    frames={'Truck':bogie,'Barrel':leg,'Ram':ram,'Main':main,'Fairing':fair,'Outer':upper}
    bars={}
    jacks={}
    coils={}
    def point(dx,dy,dz):return Q+R@V((dx,dy,dz))
    def fixed(dx,dy,dz):return Q+PINTLE*dx+RADIAL*dy+Z*dz
    # Two cardan pins, a hinged sidestay and a light over-centre toggle.
    a=point(-.388,-.151,-1.914)
    b=fixed(-.388,-1.902,-.105)
    length=hypot(1.902-.151,1.914-.105)*1.001
    knee=hinge(a,b,PINTLE,length*.502,length*.498,-1)
    bars['Lower sidestay']=(a,knee,PINTLE)
    bars['Upper sidestay']=(knee,b,PINTLE)
    c=point(-.538,-.22,-.96)
    u=knee-PINTLE*.15
    knuckle=hinge(c,u,PINTLE,.4,.4,-1)
    bars['Toggle foot']=(c,knuckle,PINTLE)
    bars['Toggle head']=(knuckle,u,PINTLE)
    for i,offset in enumerate((-.048,.048)):
        coils['Downlock '+str(i+1)]=(u.lerp(knuckle,.74)+PINTLE*offset,
                                   a.lerp(knee,.61)+PINTLE*(offset-.15),PINTLE)
    jacks['Retract']=(fixed(.328,-.657,-.029),point(.328,-.028,-1.896),PINTLE)
    jacks['Trim']=(leg@V((-.19,0,-2.337)),bogie@V((-.717,0,.137)),Y)
    # Opposite torque and slave scissors flank the lower sliding member.
    for e,word in ((-1,'Slave'),(1,'Torque')):
        lo=ram@V((e*.149,0,.156))
        hi=leg@V((e*.183,0,-2.362))
        v=A@Y
        mid=hinge(lo,hi,v,.57,.566,e)
        bars[word+' foot']=(lo,mid,v)
        bars[word+' head']=(mid,hi,v)
    for i,x in enumerate((31.453,34.666)):
        jacks['Door '+str(i+1)]=(V((x,1.822,2.428)),
                                main@V((x,2.284,keel(x,2.284)+.113)),X)
    for i,x in enumerate((33.31,33.855)):
        jacks['Shield '+str(i+1)]=(leg@V((x-Q.x,.17,-1.484)),
                                  fair@V((x,5.006,wing(x,5.006)+.09)),X)
    return frames,bars,jacks,coils


class Side:
    def __init__(self,parent,source,s,states):
        self.s=s
        self.source=source
        self.key='R' if s==1 else 'L'
        self.prefix='TW–'+self.key+' • '
        self.mirror=Matrix.Diagonal((1,s,1,1))
        self.base=collection(self.prefix+'Wing gear',parent)
        self.states=states
        self.nodes={}
        self.group=self.base
    def select(self,name):
        self.group=collection(self.prefix+name,self.base)
    def mesh(self,g,name,owner=None,leaf=False):
        ob=up.finish(g,self.prefix+name,self.group,self.s)
        if owner:ob.parent=self.nodes[owner]
        if leaf:ob['Gear leaf']='W'
        return ob
    def node(self,key,name=None):
        ob=bpy.data.objects.new(self.prefix+(name or key),None)
        self.group.objects.link(ob)
        ob.empty_display_type='PLAIN_AXES'
        ob.empty_display_size=.125
        self.nodes[key]=ob
        self.animate(ob,[q[0][key] for q in self.states])
        return ob
    def animate(self,ob,matrices,stretch=None):
        ob.rotation_mode='QUATERNION'
        prev=None
        for i,mat in enumerate(matrices):
            if 0<i<len(matrices)-1 and matrices[i-1]==mat==matrices[i+1]:
                if stretch is None or stretch[i-1]==stretch[i]==stretch[i+1]:continue
            f=1+i
            mat=self.mirror@mat@self.mirror
            ob.location=mat.translation
            q=mat.to_quaternion()
            if prev is not None and q.dot(prev)<0:q.negate()
            ob.rotation_quaternion=q
            prev=q
            ob.keyframe_insert(data_path='location',frame=f)
            ob.keyframe_insert(data_path='rotation_quaternion',frame=f)
            if stretch is not None:
                ob.scale=(1,1,stretch[i])
                ob.keyframe_insert(data_path='scale',index=2,frame=f)
        act=ob.animation_data.action
        act.name=ob.name
        for fc in act.layers[0].strips[0].channelbags[0].fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    def copy(self,source,name,owner,local=I):
        ob=bpy.data.objects.new(self.prefix+name,source.data)
        self.group.objects.link(ob)
        ob.parent=self.nodes[owner]
        ob.matrix_basis=local@source.matrix_world
        return ob


def wheels(r):
    r.select('01   Bogie and four braked wheels')
    r.node('Truck','Beam journal and trim')
    pfx='WU–'+r.key+' • '
    local=T((P.x,P.y*r.s,P.z))@RX(up.WING[8]*r.s)
    count=0
    for n,src in sorted(r.source.items()):
        if not n.startswith(pfx):continue
        part=n[len(pfx):]
        if not (part.startswith('Axle beam') or part.startswith('0')):continue
        ob=r.copy(src,part,'Truck',local.inverted())
        if 'Tyre station' in src:
            ob['Gear tyre']='W'
            ob['Tyre station']=src['Tyre station']
            ob['Unloaded diameter']=1.4
            count+=1
    assert count==4,count
    # Brake branch lines down the protected side of the beam.
    g=Parts()
    for e in (-1,1):
        for dx in (-.85,.85):
            for j in range(2):
                oy=e*(.217+.035*j)
                path=[V(k) for k in [(0,oy,.17),(dx*.32,oy,.197+.038*j),
                    (dx*.799,oy,.208+.045*j),(dx+.129,oy,.207),
                    (dx+.174,oy*1.21,.161),(dx+.142,oy*1.53,.094)]]
                g.hose(path,.012,'Hose' if not j else 'Braid',8)
                for k in (-1,-2):up.ferrule(g,path[k],path[k]-path[k-1],.012,'!Anodized collar')
    r.mesh(g,'Brake and tachometer branches','Truck')


def oleo(r):
    r.select('02   Telescoping oleo')
    r.node('Barrel','Pintle and main fitting')
    r.node('Ram','Polished slider')
    g=Parts()
    for a,b,lo,hi,k in [(-2.346,-2.163,.19,.185,'Casting'),
                        (-2.21,-.217,.184,.198,'Casting'),
                        (-.347,-.048,.204,.171,'Casting')]:
        g.rod(Z*a,Z*b,lo,k,44,hi,.008)
    for h,rad,w,k in [(-2.391,.166,.018,'Seal'),(-2.371,.197,.025,'Steel'),
                      (-2.33,.201,.015,'Titanium'),(-2.16,.205,.026,'Casting'),
                      (-1.906,.207,.04,'Casting'),(-1.11,.206,.025,'Casting'),
                      (-.954,.208,.028,'Casting'),(-.337,.214,.032,'Titanium')]:
        g.rod(Z*(h-w),Z*(h+w),rad,k,44,edge=.005)
    for a in m.circle(18):
        p=(X*cos(a)+Y*sin(a))*.182-Z*2.186
        g.bolt(p,-Z,.01,'Zinc')
    pin(g,m.O,X,.487,.146)
    for f in (-1,1):
        a=X*f*.409
        g.rod(a-X*.055,a+X*.055,.184,'Steel',40,edge=.009)
        g.rod(a-X*.026,a+X*.026,.19,'Casting',38,edge=.006)
        g.bolt(X*f*.517,X*f,.043,'Bronze')
        link(g,-Z*.489,a*.816,.082,.084,Y)
    for x,y,z in [(-.388,-.151,-1.914),(-.538,-.22,-.96),(.328,-.028,-1.896)]:
        q=V((x,y,z))
        p=V((.097*(1 if x>0 else -1),-.094,z))
        link(g,p,q,.05,.077,Y)
        link(g,p+Z*.304,q,.05,.061,Y)
        pin(g,q,X,.086,.055)
    for e in (-1,1):
        pin(g,V((.183*e,0,-2.362)),Y,.147,.05)
    for x in (33.31,33.855):
        c=V((x-Q.x,.17,-1.484))
        link(g,V((.32*c.x,.11,-1.464)),c,.029,.041,Y)
        pin(g,c,X,.035,.025)
    r.mesh(g,'Main fitting, gland and cardan ears','Barrel')
    g=Parts()
    g.rod(-Z*.065,Z*.357,.171,'Casting',44,.149,.01)
    g.rod(Z*.348,Z*1.295,.142,'Chrome',48)
    g.rod(Z*.324,Z*.373,.165,'Steel',44,edge=.005)
    g.rod(Z*.383,Z*.408,.147,'Titanium',40,edge=.005)
    for e in (-1,1):
        pin(g,V((.149*e,0,.156)),Y,.147,.05)
    r.mesh(g,'Chrome ram, boots and lower clevis','Ram')
    # The exposed loops slide beneath the comb at the gland. Upstream
    # runs stay with the outer casting and the axle branches ride the beam.
    hard=Parts();soft=Parts()
    for e in (-1,1):
        for j,k in enumerate(['!Green circuit','!Anodized collar','!Bound loom','!Yellow circuit']):
            x=(j-1.5)*.032
            h=X*x+Y*(e*.22)
            a=h-Z*2.34;b=h-Z*.38
            hard.rod(a,b,.011,'Steel',10)
            for t in (a,b,a.lerp(b,.581)):up.ferrule(hard,t,Z,.011,k)
            hard.hose([b,h-Z*.206,h*.9-Z*.123,X*(x+.21*e)+Y*(e*.144)-Z*.08],.01,'Braid')
            soft.hose([V((x,e*.207,-.047)),V((x,e*.228,.152)),
                       V((x-.036,e*.23,.473)),V((x-.049,e*.192,.718)),
                       V((x,e*.185,.923)),V((x,e*.22,1.249))],
                      .0105,'Braid' if j==2 else 'Hose',8)
            up.ferrule(soft,V((x,e*.228,.152)),Z,.011,k)
        for z in (-2.095,-1.62,-1.19,-.502):
            a=Y*(e*.198)+Z*z
            hard.box(a,(.183,.041,.032),'Casting',edge=.007)
            hard.box(a+Y*(e*.034),(.181,.009,.021),'Titanium')
            for x in (-.078,.078):hard.bolt(a+Y*(e*.038)+X*x,Y*e,.009)
        soft.box(Y*(e*.245)+Z*.174,(.167,.03,.03),'Casting',edge=.005)
    r.mesh(hard,'Normal and alternate brake circuits','Barrel')
    r.mesh(soft,'Braided return loops','Ram')


def connections(r):
    r.select('03   Sidestay, toggle and scissors')
    for key,(a,b,axis) in r.states[0][1].items():
        g=Parts()
        length=(b-a).length
        p=m.O;q=Z*length
        if key.endswith('sidestay'):
            lower=key.startswith('Lower')
            # The outside fork of the upper arm wraps the tongue of the
            # lower one as the two members fold nearly parallel.
            offset=.033 if lower else .097
            for e in (-1,1):
                u=X*e*offset
                link(g,p+u,q+u,.025,.073,X)
                g.rod(p+u+Z*.146+Y*.045,q+u-Z*.143+Y*.045,.015,'Titanium',12)
                for t in (.15,.45,.84):
                    g.bolt(q*t+u+X*(e*.024),X*e,.011,'Zinc')
                for t in (p,q):
                    g.rod(t+u-X*.026,t+u+X*.026,.088,'Casting',28,edge=.006)
                    g.rod(t+u-X*.03,t+u+X*.03,.062,'Bronze',24,edge=.005)
            if lower:
                pin(g,p,X,.119,.067)
                pin(g,q,X,.168,.061)
                pin(g,q*.61-X*.097,X,.112,.026)
            else:
                pin(g,q,X,.129,.072)
            for t in (.215,.777):
                g.rod(q*t-X*offset,q*t+X*offset,.033,'Casting',14)
        elif key.startswith('Toggle'):
            link(g,p,q,.028,.041,X)
            if key.endswith('foot'):pin(g,p,X,.055,.032)
            pin(g,q,X,.057,.032)
            if key.endswith('head'):pin(g,q*.26,X,.058,.018)
        else:
            w=.123 if key.endswith('foot') else .087
            for e in (-1,1):
                u=X*(e*w)
                link(g,p+u,q+u,.017,.041,X)
            if key.endswith('foot'):
                pin(g,q,X,.144,.043)
                g.rod(q*.37-X*w,q*.37+X*w,.021,'Casting',12)
        ob=r.mesh(g,key)
        r.animate(ob,[along(*q[1][key]) for q in r.states])
    for key in r.states[0][3]:
        g=Parts()
        spring=[V((.021*cos(t*tau*18),.021*sin(t*tau*18),t)) for t in span(.08,.92,144)]
        g.hose([m.O]+spring+[Z],.0047,'Titanium',7,0)
        ob=r.mesh(g,key+' • Spring')
        r.animate(ob,[along(*q[3][key]) for q in r.states],
                  [(q[3][key][0]-q[3][key][1]).length for q in r.states])
    r.select('04   Actuators and door links')
    for key in r.states[0][2]:
        size={'Retract':.064,'Trim':.045,'Door':.033,'Shield':.023}[key.split()[0]]
        transforms=[q[2][key] for q in r.states]
        travel=[(b-a).length for a,b,n in transforms]
        short=min(travel);long=max(travel)
        span0=short*.892
        # The barrel and rod keep their true diameters and lengths. Longer
        # strokes nest an intermediate polished sleeve inside the barrel.
        levels=max(2,ceil(long/(short*.84)))
        for i in range(levels):
            g=Parts();r0=size*(1-.41*i/(levels-1))
            end=i==levels-1
            g.rod(m.O,Z*span0,r0,'Casting' if i==0 else 'Chrome',24,edge=.004)
            if i==0:
                pin(g,m.O,X,size*1.56,size*.94)
                for t,mat in ((.093,'Steel'),(.186,'!Green circuit'),(.81,'Casting'),(.94,'Titanium')):
                    g.rod(Z*(t*span0),Z*(t*span0+size*.39),r0*1.133,mat,20,edge=.002)
                g.rod(Y*size+Z*span0*.092,Y*size+Z*span0*.8,.007,'Steel',10)
                for t in (.092,.8):
                    v=Z*(span0*t)
                    g.rod(v,v+Y*(size*1.26),.012,'Titanium',8)
                    up.ferrule(g,v+Y*size,Z,.007,'!Anodized collar')
            else:
                if end:pin(g,Z*span0,X,size*1.32,size*.83)
                g.rod(Z*(span0-size*.91),Z*(span0-size*.62),r0*1.2,'Titanium',20,edge=.003)
            ob=r.mesh(g,key+(' • Cylinder' if i==0 else ' • Piston' if end else ' • Sleeve '+str(i)))
            r.animate(ob,[along(a,b,n)@T(Z*((d-span0)*i/(levels-1)))
                          for (a,b,n),d in zip(transforms,travel)])


def fixed(r):
    r.select('05   Wheel pocket')
    skin='!Sealed sandwich';primer='!Grey primer'
    g=Parts();plates=Parts()
    up.landing(g,plates,up.WING,False,r.s)
    # The static installation has a circular opening at the top of a
    # closed wall. Open it down to the sill, splaying the outboard wall
    # around the tyre path. Keep the existing inspection plates and roof.
    for i,(x,y,z) in enumerate(g.v):
        if z<2.25:
            g.v[i]=(x,y,z+.065*trans(2.25,1.996,z))
    ob=r.mesh(g,'Wheel pocket • Ribbed walls and service lines')
    import airborne
    airborne.carve(ob.data,I,[([(X,F0),(-X,-F1),(Y*r.s,3.468),(-Z,-3.69)],
                    (F0,3.468 if r.s>0 else -4.01,1.52),(F1,4.01 if r.s>0 else -3.468,3.69),'W • Throat'),
                    ([(X,31.29),(-X,-34.85),(Y*r.s,3.477),(-Z,-2.523)],
                     (31.29,3.477 if r.s>0 else -3.70,1.52),(34.85,3.70 if r.s>0 else -3.477,2.523),'W • Bevel')])
    g=Parts()
    for a,b in ((31.374,F0),(F1,34.747)):
        xx=span(a,b,24)
        def edge(x):return V((x,3.831,keel(x,3.831)+.111))
        g.rows([[V((x,3.572,2.536)),V((x,3.588,2.407)),edge(x)] for x in xx],skin,False,True)
        g.hose([edge(x) for x in xx],.014,'!Sealing compound',9,0)
        for x in xx[2::6]:
            g.hose([(x,3.57,2.527),(x,3.58,2.407),edge(x)],.017,primer,9,0)
    r.mesh(g,'Wheel pocket • Splayed threshold')
    r.mesh(plates,'Inspection plates')
    r.select('06   Trunnion well')
    g=Parts()
    xa=F0+.024;xb=F1-.024
    def roof(x,y):
        slope=3.661+.343*(y-4.4)-.269*(x-33.38)
        # A raised return bridges the passage already relieved for the
        # main leg, then blends back into the closely fitted tray.
        return slope+.054*trans(.30,.145,abs(x-33.193))*trans(4.18,3.8,y)
    def lower(x,y):return wing(x,y)+.106
    def pt(x,y):return V((x,y,roof(x,y)))
    ys=span(3.576,HINGE-.025,24)
    g.rows([[pt(x,y) for x in span(xa,xb,14)] for y in ys],skin,False,True,rev=True)
    for i,x in enumerate((xa,xb)):
        e=1 if i==0 else -1
        g.rows([[(x,y,h(x,y)) for h in (lower,roof)] for y in ys],skin,False,False,rev=i==0)
        g.hose([(x,y,lower(x,y)) for y in ys],.016,'!Sealing compound',9,0)
        for t in (.15,.38,.63):
            g.hose([(x+e*.017,y,mix(lower(x,y),roof(x,y),t)) for y in ys],.011,
                   '!Bound loom' if t==.15 else 'Steel',9,0)
        for y in ys[1::3]:
            a=V((x,y,lower(x,y)+.041));b=pt(x,y)-Z*.034
            g.rod(a,b,.021,primer,9)
            for t in (.04,.48,.96):
                g.bolt(a.lerp(b,t)+X*e*.018,X*e,.008)
    for y in ys[1::3]:
        # Clear the brake circuit clamp at the passage entry.
        if 4.07<y<4.13:y+=.11
        g.hose([pt(x,y)-Z*.012 for x in span(xa,xb,14)],.018,primer,8,0)
        for x in span(xa+.085,xb-.085,9):
            g.bolt(pt(x,y)-Z*.03,-Z,.007,'Zinc')
    x=xa+.066
    for j in range(3):
        q=V((x+j*.054,4.05,roof(x+j*.054,4.05)-.065))
        t=V((q.x,6.553,roof(q.x,6.553)-.079))
        g.rod(q,t,.012,'Steel',10)
        for k in (.076,.47,.833):
            up.ferrule(g,q.lerp(t,k),t-q,.014,'!Green circuit' if j==0 else '!Anodized collar')
    r.mesh(g,'Trunnion well • Fluted cover, sills and feed tubes')
    # Rolled side returns line the opening behind the articulated covers.
    # Their lower edges follow the junction of the canoe and wing skins.
    g=Parts()
    for e,x in ((1,xa),(-1,xb)):
        j=x-e*.012
        def rail(y):
            z=min(keel(j,y+.031),wing(j,y))+.043 if y<4.215 else wing(j,y)+.043
            return V((j,y,z))
        stations=span(3.849,4.24,56)+span(4.24,HINGE-.014,34)[1:]
        g.rows([[rail(y),V((x,y,wing(x,y)+.106))] for y in stations],primer,
               False,True,rev=e<0)
        g.hose([rail(y) for y in stations],.009,'!Sealing compound',9,0)
    r.mesh(g,'Channel • Rolled side returns')
    g=Parts()
    for e in (-1,1):
        p=Q+PINTLE*.41*e
        t=pt(p.x,p.y)-Z*.031
        g.box(t,(.194,.421,.063),primer,edge=.013)
        for w in (-1,1):
            t1=t+Y*.151*w
            link(g,p+Y*.083*w,t1,.058,.063,X)
            g.bolt(t1-Z*.034+X*.078*e,-Z,.013)
        g.rod(p-PINTLE*.053,p+PINTLE*.053,.193,'Casting',36,edge=.007)
        for j in m.circle(12):
            g.bolt(p+(RADIAL*cos(j)+Z*sin(j))*.161+PINTLE*.053*e,PINTLE*e,.011,'Zinc')
    for p in (r.states[0][1]['Upper sidestay'][1],r.states[0][2]['Retract'][0]):
        t=pt(p.x,p.y)-Z*.064
        g.box(t,(.345,.20,.054),primer,edge=.012)
        for e in (-1,1):
            link(g,p+PINTLE*.095*e,t+PINTLE*.118*e,.04,.055,Y)
            g.bolt(t+Z*(-.027)+X*.149*e,-Z,.012)
        pin(g,p,PINTLE,.146,.069)
    r.mesh(g,'Pintle saddles and upper cardan pins')


def doors(r):
    r.select('07   Belly and auxiliary leaves')
    r.node('Main','Main hinge • 79 degrees')
    prefix='WU–'+r.key+' • Door • '
    leaf='Contoured faces, locks and sealant'
    ob=r.copy(r.source[prefix+leaf],leaf,'Main')
    ob['Gear leaf']='W'
    def inside(x,y,h):
        return V((x,y,keel(x,y)+h))
    g=Parts()
    xx=span(30.922,34.848,60);yy=span(1.724,3.911,45)
    g.rows([[inside(x,y,.021) for y in yy] for x in xx],'!Sealed sandwich',False,True,rev=True)
    for y in (1.767,3.856):
        g.hose([inside(x,y,.029) for x in xx[1:-1]],.011,'!Sealing compound',9,0)
    for x in span(30.987,34.773,13):
        for e in (-1,1):
            g.hose([inside(x+.031*e,y,.032) for y in yy[1:-1]],.011,'!Chromate',8,0)
        section=[(-.033,.026),(-.019,.05),(-.015,.057),(.015,.057),(.019,.05),(.033,.026)]
        g.rows([[inside(x+dx,y,d) for dx,d in section] for y in yy[1:-1]],'!Grey primer',False,False)
        for y in yy[3:-1:6]:g.bolt(inside(x,y,.056),Z,.006)
        for y in (1.813,3.791):
            g.rod(inside(x-.049,y,.045),inside(x+.049,y,.045),.021,'Steel',14,edge=.004)
    r.mesh(g,'Inner reinforcement and seals','Main')
    g=Parts()
    for x in (31.46,32.741,34.48):
        h=MAIN+X*x
        pin(g,h,X,.079,.023)
        link(g,h,h+Z*.088+Y*.153,.029,.025,X)
    for i in (1,2):
        a,b,_=r.states[0][2]['Door '+str(i)]
        for e in (-1,1):
            link(g,b+X*e*.052,b+X*e*.091-Z*.075,.019,.032,X)
    r.mesh(g,'Three hinge knuckles and jack shoes','Main')
    g=Parts()
    for i in (1,2):
        a,b,_=r.states[0][2]['Door '+str(i)]
        g.box(a-Y*.103,(.129,.187,.142),'!Grey primer',edge=.013)
        pin(g,a,X,.061,.035)
        for e in (-1,1):g.bolt(a+X*e*.07-Y*.105,X*e,.009)
    for x in (31.46,32.741,34.48):
        h=MAIN+X*x
        for e in (-1,1):
            t=h+X*.063*e
            link(g,t,t-Y*.047+Z*.135,.014,.025,X)
            g.rod(t-X*.014,t+X*.014,.031,'Steel',15,edge=.003)
    r.mesh(g,'Main door actuator heels')
    # Radius the chine into the actual wing underside. The stepped span
    # profile keeps the two returns continuous at their tangent edge.
    from functools import lru_cache
    @lru_cache(maxsize=256)
    def chine(x):
        y0=3.928
        a=y0;b=4.23
        for j in range(16):
            mid=(a+b)*.5
            if keel(x,mid)<wing(x,mid):a=mid
            else:b=mid
        return a
    def aux(x,t):
        a=chine(x)
        if t<.75:
            y=mix(3.928,a,1-(1-t/.75)**2.4)
            z=keel(x,y)
        else:
            y=mix(a,LIP-.006,(t-.75)/.25)
            z=wing(x,y)
        return V((x,y,z-.006))
    def panel(word,sample,owner,detail=False):
        g=Parts()
        def point(x,t,d=0):
            p=sample(x,t)
            n=X.cross(sample(x,min(1,t+.002))-sample(x,max(0,t-.002))).normalized()
            return p+d*n
        xx=span(F0+.006,F1-.006,48);tt=span(0,1,44)
        for d in (0,.021):
            g.rows([[point(x,t,d) for t in tt] for x in xx],
                   '!Sealed sandwich' if d else 'Pearl',False,True,rev=d!=0)
        for i,x in enumerate((xx[0],xx[-1])):
            g.rows([[point(x,t,d) for d in (0,.021)] for t in tt],'Seal',False,True,rev=i==0)
            g.hose([point(x,t,-.001) for t in tt],.006,'Joint',8,0)
        for i,t in enumerate((0,1)):
            g.rows([[point(x,t,d) for d in (0,.021)] for x in xx],'Seal',False,True,rev=i==1)
            g.hose([point(x,t,-.001) for x in xx],.0058,'Joint',8,0)
        # The fixed side of each sliding return carries the underseal.
        if owner in ('Main','Outer'):
            y=LIP if owner=='Main' else FAIRING.y
            g.rows([[(x,y+dy,wing(x,y+dy)+.028) for dy in (-.017,.017)]
                    for x in xx],'Seal',False,True)
        for x in span(F0+.049,F1-.049,6):
            g.hose([point(x,t,.034) for t in tt[1:-1]],.017,'!Grey primer',9,0)
            for t in (.067,.929):
                g.rod(point(x,t,.002),point(x,t,-.003),.007,'Titanium',10)
        for t in (.046,.5,.95):
            g.hose([point(x,t,.035) for x in xx[1:-1]],.016,'!Chromate',9,0)
        if detail:
            for x in (32.91,33.484):
                p=point(x,.563,-.002)
                g.hose([point(x+.071*cos(a),.563+.051*sin(a),-.002) for a in m.circle(36)],
                       .003,'Joint',6,0,True)
                g.rod(p,p-Z*.004,.007,'Joint',9)
        r.mesh(g,word,owner,True)
    panel('Auxiliary door • Radiused chine',aux,'Main')
    r.select('08   Hinged door and leg fairing')
    r.node('Outer','Outboard hinge')
    r.node('Fairing','Fairing follower')
    middle=FAIRING.y
    for name,y0,y1,detail in [('Leg fairing',LIP,middle,True),('Hinged door',middle,HINGE,False)]:
        def face(x,t):
            y=mix(y0+.008,y1-.008,t)
            return V((x,y,wing(x,y)-.006))
        panel(name,face,'Fairing' if detail else 'Outer',detail)
    moving=Parts();fixed=Parts()
    for x in (32.68,33.096,33.51,33.95):
        p=OUTER+HINGE_AXIS*((x-OUTER.x)/HINGE_AXIS.x)
        q=FAIRING+FAIRING_AXIS*((x-FAIRING.x)/FAIRING_AXIS.x)
        pin(moving,p,HINGE_AXIS,.066,.019)
        pin(moving,q,FAIRING_AXIS,.068,.024)
        link(moving,p,p-Y*.106+Z*.022,.028,.019,X)
        for e in (-1,1):
            t=p+HINGE_AXIS*.053*e
            link(fixed,t,t+Y*.047+Z*.087,.012,.017,X)
            fixed.rod(t-HINGE_AXIS*.013,t+HINGE_AXIS*.013,.025,'Steel',15,edge=.003)
    r.mesh(moving,'Fairing hinge barrels','Outer')
    r.mesh(fixed,'Fixed hinge brackets')
    g=Parts()
    for j in (1,2):
        a,b,_=r.states[0][2]['Shield '+str(j)]
        c=r.states[0][0]['Fairing'].inverted()@b
        for e in (-1,1):
            link(g,c+X*.028*e,c+X*.074*e-Z*.064,.019,.029,X)
    r.mesh(g,'Fairing links, sills and hinge barrels','Fairing')


def build(source,parent):
    states=[state(f) for f in range(1,242)]
    for sign in (-1,1):
        side=Side(parent,source,sign,states)
        wheels(side)
        oleo(side)
        connections(side)
        fixed(side)
        doors(side)
