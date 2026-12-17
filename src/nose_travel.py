"""Forward-folding nose installation for the gear chapter.

Aircraft datum, metres. Two measured trunnions, the flight study's unloaded
slider and its exact wheel positions. Four-bar geometry, locks, rams and
reveal motion are illustrative fits to that bay. See AC 2-7-0 sheets 9–10,
2-9-0 sheets 11–14 and Hebborn, A380 Landing Gear and Systems, pp.12,16.
Bake on construction. No scene changes, callbacks or external dependencies.
"""
from math import sin, sqrt, radians
import bpy
from mathutils import Matrix, Vector as V, Quaternion
from machinery import X,Y,Z,O, Parts, pin, span
from noseup import PIVOT, FORWARD, SIDES, WHEEL, folded, flange, journal, spring, door_point, rim_width
from section import surface, trans
from studio import collection

TAG='TN • '
FRAMES=range(1,242)
TURN=radians(100.28)
ANGLE=[TURN*trans(41,201,f)**1.35 for f in FRAMES]
JOINT=V((4.76,0,2.44))
UPPER=.89
LOWER=(JOINT-FORWARD).length-UPPER+.00023

def replace(name):
    return name.startswith('NU • ') and not name.startswith('NU • Sill ')

def cuts(name):
    # The cruise laminate bridges the two slots between the stowed doors.
    # Retain the rebates around the perimeter and replace just these bridges
    # with seals on the opening leaves.
    def slot(x0,x1,y,tag):
        return ([(X,x0),(-X,-x1),(Y,-y),(-Y,-y),(Z,2.4),(-Z,-3.49)],
                (x0,-y,2.4),(x1,y,3.49),tag)
    if 'Forward crown and cheek rivets' in name:
        # The flush fastener strips were still spanning the flight aperture.
        result=[]
        for i,(a,b) in enumerate(((1.429,1.995),(1.995,3.88),(3.88,4.14),(4.14,5.854))):
            slope=(rim_width(b)-rim_width(a))/(b-a)
            w=rim_width(a)-.014
            planes,lo,hi,k=slot(a,b,.766,'N inner rivets '+str(i))
            result.append((planes+[(slope*X+s*Y,slope*a-w) for s in (-1,1)],lo,hi,k))
        return result
    if 'Air data probes' in name:return [slot(5.025,5.045,.726,'N access line')]
    if name not in ('Port • Cut skin','Starboard • Cut skin'):return []
    return [slot(1.429,5.854,.021,'N centre seam'),slot(4.136,4.181,.706,'N transverse seam')]

def transform(p,q=None):
    m=Matrix.Translation(p)
    return m@q.to_matrix().to_4x4() if q is not None else m

def axes(a,b,axis=Y):
    """Right handed frame at the eye. Local Z points down the member."""
    z=(b-a).normalized()
    x=axis.cross(z).normalized()
    return Matrix((x,z.cross(x),z)).transposed().to_quaternion()

def sweep(a,b,axis=Y):
    return [transform(p,axes(p,q,axis)) for p,q in zip(a,b)]

def node(col,name,data=None,parent=None,local=None):
    o=bpy.data.objects.new(TAG+name,data)
    col.objects.link(o)
    if not data:
        o.empty_display_type='PLAIN_AXES'
        o.empty_display_size=.053
    o.rotation_mode='QUATERNION'
    if parent:o.parent=parent
    if local is not None:o.matrix_basis=local
    return o

def animate(o,path):
    """All active integer samples. Keep one key at each end of a dwell."""
    prev=None
    for i,mt in enumerate(path):
        if 0<i<len(path)-1 and path[i-1]==mt==path[i+1]:continue
        pos,rot,scale=mt.decompose()
        if prev is not None and prev.dot(rot)<0:rot.negate()
        o.location=pos
        o.rotation_quaternion=rot
        for key in ('location','rotation_quaternion'):
            o.keyframe_insert(data_path=key,frame=i+1)
        prev=rot
    action=o.animation_data.action
    action.name=o.name
    for channel in action.layers[0].strips[0].channelbags[0].fcurves:
        for point in channel.keyframe_points:point.interpolation='LINEAR'
    return o

def emit(g,col,name,parent=None,rest=None):
    me=bpy.data.meshes.new(TAG+name)
    me.from_pydata(g.v,[],g.f)
    for k in g.keys:me.materials.append(bpy.data.materials['A380 • '+k])
    me.polygons.foreach_set('material_index',g.m)
    me.polygons.foreach_set('use_smooth',g.s)
    if rest is not None:me.transform(rest.inverted())
    me.update()
    return node(col,name,me,parent)

def carried(g,col,name,path):
    return animate(emit(g,col,name,rest=path[0]),path)

def repeat(p):
    return [p]*len(FRAMES)

def elbow(a,b,l,r,sign=1):
    """Circle intersection on the vertical plane through the centre line."""
    d=b-a
    u=d.normalized()
    t=(l*l-r*r+d.length_squared)/(2*d.length)
    assert l*l-t*t>=-1.e-6,(a,b,l,r)
    return a+t*u+sign*sqrt(max(0,l*l-t*t))*u.cross(Y)

def ram(col,name,start,end,r,axis=Y):
    # Use solid, overlapping shafts. No stretch scales, even on a long throw.
    ds=[(q-p).length for p,q in zip(start,end)]
    lo,hi=min(ds),max(ds)
    length=.79*lo
    stages=1 if hi<1.46*lo else 2
    assert hi<(1+stages)*length-.02*lo,(name,lo,hi)
    path=sweep(start,end,axis)
    g=Parts()
    pin(g,O,Y,1.14*r,.86*r)
    g.rod(.45*r*Z,length*Z,r,'Casting',32,edge=.11*r)
    for t,width,rad,k in ((.09,.34,1.11,'Steel'),(.16,.18,1.055,'Zinc'),(.66,.34,1.06,'Titanium'),
                          (.86,.26,1.1,'Casting'),(.93,.65,1.12,'Steel'),(1,.21,.92,'Seal')):
        g.rod(t*length*Z,(t*length+width*r)*Z,rad*r,k,28,edge=.06*r)
    # Parallel return pipe and swaged banjos guide the eye along the cylinder.
    for t in (.21,.79):
        p=t*length*Z
        g.rod(p+.86*r*X,p+1.4*r*X,.28*r,'Zinc',8)
        g.rod(p+1.25*r*X-.22*r*Z,p+1.25*r*X+.22*r*Z,.23*r,'Steel',10)
    g.rod(.21*length*Z+1.25*r*X,.79*length*Z+1.25*r*X,.094*r,'Silver',10)
    animate(emit(g,col,name+' • barrel'),path)
    if stages==2:
        g=Parts()
        g.rod(-length*Z,O,.748*r,'Titanium',20,edge=.05*r)
        g.rod(-.28*r*Z,.11*r*Z,.83*r,'Steel',22,edge=.035*r)
        mid=[p.lerp(q,.5)+.46*length*(q-p).normalized() for p,q in zip(start,end)]
        animate(emit(g,col,name+' • intermediate sleeve'),sweep(mid,end,axis))
    g=Parts()
    g.rod(-length*Z,-.48*r*Z,.52*r,'Chrome',28,edge=.04*r)
    g.rod(-1.19*r*Z,-.48*r*Z,.59*r,'Titanium',16,.72*r,.05*r)
    g.rod(-1.16*r*Z,-.94*r*Z,.73*r,'Zinc',8)
    pin(g,O,Y,r,.77*r)
    animate(emit(g,col,name+' • polished slider'),[transform(q,m.to_quaternion()) for q,m in zip(end,path)])

def leg(source,col):
    # Original meshes stay shared. Their transforms in the stowed study
    # define the reference frame for the whole unloaded lower assembly.
    path=[transform(PIVOT,Quaternion(Y,a)) for a in ANGLE]
    shaft=animate(node(col,'Main fitting • 100.28° forward'),path)
    inv=path[-1].inverted()
    for n,o in source.items():
        if not n.startswith(('NU • LH ','NU • RH ','NU • Steering ','NU • Takeoff ','NU • Oleo,')):continue
        copy=node(col,n[5:],o.data,shaft,inv@o.matrix_world)
        if 'Radial tyre' in n:copy['Gear tyre']='N'
    g=Parts()
    journal(g,PIVOT,.554,.108)
    journal(g,JOINT,.162,.065)
    for s,side in SIDES:
        a=V((4.972,.061*s,2.178))
        b=PIVOT+.431*s*Y
        flange(g,a,b,.073,.098)
        for f in (.227,.715):
            g.bolt(a.lerp(b,f)+.049*s*Y,s*Y,.012,'Zinc')
        flange(g,JOINT+.078*s*Y,a,.034,.054)
        flange(g,JOINT+.078*s*Y,a.lerp(b,.39),.035,.059)
    emit(g,col,'Cast lower forks and drag bearing',shaft,path[0])
    # The cross pin at the forward station must be split. The slider
    # and scissor crown pass through the middle of this opening.
    g=Parts()
    for s,side in SIDES:
        for pivot in (PIVOT,FORWARD):
            q=pivot+s*.612*Y
            g.rod(q-s*.086*Y,q,.049,'Chrome',24,edge=.003)
            g.rod(q-s*.011*Y,q,.081,'Titanium',28,edge=.003)
        p=FORWARD+.502*s*Y
        journal(g,p,.066,.073)
    emit(g,col,'Pintle blocks and split forward bearings')
    return shaft,path

def stay(col,path):
    fixed=repeat(FORWARD)
    end=[m@(JOINT-PIVOT) for m in path]
    knee=[elbow(FORWARD,b,UPPER,LOWER) for b in end]
    a,b,c=FORWARD,knee[0],end[0]
    g=Parts()
    for s,side in SIDES:
        p=a+.498*s*Y
        q=b+.19*s*Y
        journal(g,b+.165*s*Y,.048,.045)
        # The outsides stay clear of both the steering lamps and the slider.
        bend=a.lerp(b,.765)+.46*s*Y
        flange(g,p,bend,.044,.058)
        flange(g,bend,q,.042,.054)
        g.rod(bend-.047*Y,bend+.047*Y,.05,'Casting',20,edge=.006)
        for f in (.21,.62,.94):
            g.bolt(p.lerp(bend,f)+.027*s*Y,s*Y,.011,'Zinc')
    carried(g,col,'Dragstay • splayed upper arms',sweep(fixed,knee))
    g=Parts()
    for s,side in SIDES:flange(g,b+.15*s*Y,c+.141*s*Y,.02,.036)
    carried(g,col,'Dragstay • lower fork',sweep(knee,end))
    # A second two-link mechanism braces the inside of the dragstay.
    front=[p.lerp(FORWARD,.09) for p in knee]
    rear=[p.lerp(q,.533) for p,q in zip(knee,end)]
    length=(front[0]-rear[0]).length+.00018
    kink=[elbow(p,q,.54*length,.46*length,1) for p,q in zip(front,rear)]
    for j,(aa,bb) in enumerate(((front,kink),(kink,rear))):
        g=Parts()
        h=.303 if j==0 else .139
        journal(g,aa[0] if j==0 else bb[0],h,.019 if j==0 else .027)
        if not j:
            g.rod(aa[0]-.297*Y,aa[0]-.448*Y,.015,'Steel',24,edge=.002)
            g.bolt(aa[0]-.448*Y,-Y,.012,'Zinc')
        if j:
            journal(g,aa[0],.088,.026)
            g.rod(bb[0]-.135*Y,bb[0]-.448*Y,.017,'Steel',24,edge=.002)
            g.rod(bb[0]-.17*Y,bb[0]-.386*Y,.023,'Casting',18,edge=.003)
            g.bolt(bb[0]-.448*Y,-Y,.012,'Zinc')
        for s,side in SIDES:
            offset=(.043 if j else .069)*s*Y
            flange(g,aa[0]+offset,bb[0]+offset,.011,.021)
            if not j:spring(g,aa[0]+s*.089*Y,bb[0]+s*.089*Y,.010,14)
            for p in (aa[0],bb[0]):g.rod(p,p+.099*s*Y,.009,'Zinc',14)
        carried(g,col,'Lockstay • '+('fork and latch' if j else 'return springs'),sweep(aa,bb))
    # The release jack sits on extensions of the port-side cross pins,
    # leaving a clear path for the centre knuckle as it passes over centre.
    ram(col,'Lock release',[p-.426*Y for p in front],[q-.426*Y for q in rear],.014)

def main_ram(col,shaft,path):
    a=V((3.724,.617,3.85))
    b=PIVOT+V((-.093,.499,.237))
    g=Parts()
    g.rod(a+.06*Y,a+.152*Y,.048,'Titanium',24)
    g.box(a+.134*Y,(.18,.038,.171),'Casting',edge=.013)
    g.box(a+.169*Y-.043*X,(.06,.037,.119),'Titanium',edge=.006)
    for f in (-1,1):
        p=a+V((.059*f,.11,.045))
        g.bolt(p,-Y,.012,'Zinc')
        g.hose([p,p-.056*Y,p-.094*Y-.041*Z,a+.073*Y-.027*Z],.008,'Hose',10)
    emit(g,col,'Pressure line and cylinder clevis')
    g=Parts()
    flange(g,PIVOT+.493*Y,b,.041,.067)
    flange(g,PIVOT+.365*Y,b,.03,.044)
    journal(g,b,.079,.053)
    emit(g,col,'Push ram • bell crank',shaft,path[0])
    ram(col,'Push-to-retract',repeat(a),[m@(b-PIVOT) for m in path],.056)

def keeper(col,shaft,path):
    # The roller follows the axle. A separate catch tips out of the way as
    # the wheel rises, then swings around the roller on the last few frames.
    axle=folded(WHEEL)
    c=axle+V((-.258,0,.187))
    g=Parts()
    for s,side in SIDES:
        flange(g,axle+V((-.137,.077*s,.044)),c+Y*.077*s,.022,.035)
        flange(g,axle+V((-.043,.077*s,.128)),c+Y*.077*s,.018,.026)
        g.rod(c+.039*s*Y,c+.053*s*Y,.054,'Steel',32,edge=.004)
    journal(g,c,.105,.034)
    g.rod(c-.048*Y,c+.048*Y,.043,'Chrome',36,edge=.005)
    emit(g,col,'Axle • rolling keeper',shaft,path[-1])
    root=c+V((-.137,0,.106))
    latch=root+V((.139,0,.148))
    g=Parts()
    g.hose([c+V((.026,0,-.062)),c+V((.002,0,-.079)),c+V((-.041,0,-.075)),
            c+V((-.087,0,-.033)),root,root+V((.048,0,.079))],.0185,'Steel',16)
    g.rod(root,root+V((.048,0,.079)),.023,'Steel',18)
    g.rod(root+V((.048,0,.079)),root+V((.102,0,.119)),.018,'Zinc',18)
    hook=emit(g,col,'Uplock • swinging hook',rest=transform(root))
    animate(hook,[transform(root,Quaternion(Y,radians(61)*(1-trans(187,201,f)))) for f in FRAMES])
    g=Parts()
    journal(g,root,.097,.045)
    journal(g,latch,.091,.032)
    for s,side in SIDES:
        a,b=root+.065*s*Y,latch+.065*s*Y
        flange(g,a,b,.018,.039)
        flange(g,a,(a.x-.097,a.y,4.354),.019,.044)
        flange(g,b,(b.x+.093,b.y,4.354),.019,.038)
        g.box((c.x,.101*s,4.379),(.472,.064,.105),'Casting',edge=.017)
        for dx in (-.185,.193):
            p=V((c.x+dx,.139*s,4.436))
            g.box(p,(.099,.135,.044),'Primer',edge=.006)
            g.bolt(p-.021*Z,-Z,.011,'Zinc')
    g.box((c.x+.105,0,4.269),(.14,.157,.121),'Joint',edge=.021)
    g.rod((c.x+.111,0,4.272),(c.x+.273,0,4.272),.051,'Steel',24,edge=.006)
    for j in (-1,1):
        g.rod((c.x+.248,.023*j,4.271),(c.x+.301,.023*j,4.271),.015,'Zinc',8)
        g.hose([(c.x+.291,.023*j,4.271),(c.x+.343,.031*j,4.278),
                (c.x+.384,.057*j,4.376),(3.031,.076*j,4.414),
                (3.275,.076*j,4.348),(3.47,.128*j,4.287)],.009,'Hose',9)
    g.box((3.47,0,4.285),(.095,.297,.049),'Primer',edge=.009)
    for s in (-1,1):
        p=V((3.47,.128*s,4.278))
        g.rod(p-.036*X,p+.039*X,.016,'Zinc',8)
        g.rod(p,p+.028*Z,.014,'Joint',12)
    # A fork under the top plate carries the preload spring's fixed eye.
    a=root+V((.025,-.111,.036))
    b=latch+V((.117,-.111,-.051))
    tip=(b-a).normalized()*.036
    for p in (a-tip,b+tip):
        g.rod(p+.048*Y,p-.009*Y,.012,'Steel',18,edge=.002)
        g.bolt(p-.009*Y,-Y,.009,'Zinc')
    lug=b+tip+.039*Y
    flange(g,lug,latch-.067*Y,.011,.022)
    flange(g,lug,(lug.x+.036,-.104,4.353),.012,.024)
    spring(g,a,b,.012,14)
    emit(g,col,'Uplock • twin sensors, pawl and leads')

def laminate(original,name,fwd,s):
    # The cruise liner has a lip above the fixed outer shell. Return this
    # lip inboard, leaving the exterior, lettering and fasteners untouched.
    me=original.data.copy()
    me.name=TAG+name
    for v in me.vertices:
        x,y,z=v.co
        dz=z-surface(x,y,False)
        if dz<.0004:continue
        xa,xb=(1.419,4.155) if fwd else (4.165,5.874)
        yn=abs(y)
        w=rim_width(x)
        x+=.039*trans(.089,0,x-xa)-.038*trans(.089,0,xb-x)
        y=s*(yn-.046*trans(.092,0,w-yn))
        v.co=(x,y,surface(x,y,False)+dz)
    me.update()
    return me

def seals(g,fwd,s):
    # Close the edge of the inner liner to the paint; bridge the weather
    # joints with flexible strips carried on the moving leaves.
    def q(u,v,z):return door_point(s,fwd,u,v,z)
    for v in (0,1):
        def wall(u):
            x,y,z=q(u,v,0)
            x+=.039*trans(.089,0,x-(1.419 if fwd else 4.165))-.038*trans(.089,0,(4.155 if fwd else 5.874)-x)
            y-=v*.046*s
            return [q(u,v,-.0052),(x,y,surface(x,y,False)+.0045)]
        g.rows([wall(u) for u in span(0,1,86)],'Seal',False,rev=(s<0)^(v==1))
    for u in (0,1):
        def wall(v):
            x,y,z=q(u,v,0)
            y-=.046*s*trans(.092,0,abs(y-q(u,1,0).y))
            x+=.039 if not u else -.038
            return [q(u,v,-.0052),(x,y,surface(x,y,False)+.0045)]
        g.rows([wall(v) for v in span(0,1,28)],'Seal',False,rev=(s>0)^(u==1))
    g.rows([[q(u,0,-.003)-s*Y*h for h in (0,.00399)] for u in span(0,1,82)],'Seal',False)
    u=1 if fwd else 0
    g.rows([[q(u,v,-.003)+X*h for h in (0,.005 if fwd else -.005)]
            for v in span(0,1,32)],'Seal',False)

def doors(source,parent,fwd,s,side):
    name=('Forward ' if fwd else 'Aft ')+side
    col=collection(TAG+name+' • door and jacks',parent)
    key='NU • Door '+side+' • '+('forward' if fwd else 'aft')+' leaf and compression seal'
    # The canted hinge carriers lower the shoulders out of the rebate
    # before the leaves start to swing. Both door edges remain rigid.
    if fwd:
        p=V((2,.66*s,3.486))
        slope=.211
        turn=radians(89)
        stations=(2.011,3.615,3.978)
    else:
        p=V((4.165,.633*s,2.935))
        slope=.095
        turn=radians(69.2)
        stations=(4.258,4.478,4.992)
    axis=(X-slope*Z).normalized()
    track=Z+(.152 if fwd else 0)*X
    def move(f):
        t=(trans(1,41,f) if fwd else 1.)*(1-trans(201,241,f))
        angle=turn*trans(.105,1,t)
        slide=.073*trans(0,.204,t)+(.294 if fwd else .209)*sin(angle)
        return p-slide*track,Quaternion(axis,s*angle)
    path=[transform(*move(f)) for f in FRAMES]
    pivot=animate(node(col,name+' • hinge line'),path)
    leaf=node(col,name+' • leaf',laminate(source[key],name,fwd,s),pivot,transform(-p))
    leaf['Gear leaf']='N'
    if not fwd:node(col,name+' • MK',source['NU • Door '+side+' • MK registration'].data,pivot,transform(-p))
    casing,runner,g=Parts(),Parts(),Parts()
    seals(g,fwd,s)
    for x in stations:
        hinge=p+(x-p.x)*(X-slope*Z)
        pin(runner,hinge,axis,.054,.023)
        guide=.425 if fwd else .349
        runner.rod(hinge,hinge+guide*track,.015,'Chrome',20)
        casing.rod(hinge+.04*track,hinge+(guide+.018)*track,.022,'Casting',20,edge=.004)
        casing.rod(hinge+.034*track,hinge+.056*track,.026,'Steel',18,edge=.003)
        for t,rad,k in ((.031,.02,'Seal'),(.056,.026,'Zinc'),(.061,.023,'Steel')):
            casing.rod(hinge+t*track,hinge+(t+.005)*track,rad,k,18)
        for t in (.112,.327):
            a=hinge+t*track
            b=a+s*Y*(.758-abs(a.y))
            if fwd and x==3.615 and t==.112:b-=.058*X
            if fwd and x==2.011:b-=.02*X
            casing.rod(a,b,.021,'Titanium',12)
            casing.box(b,(.087,.024,.083),'Casting',edge=.008)
            casing.box(b+.028*s*Y,(.036,.037,.058),'Titanium',edge=.004)
            for dx in (-.029,.029):casing.bolt(b+dx*X-.013*s*Y,-s*Y,.006,'Zinc')
        for d in (-1,1):
            a=hinge+axis*(d*.038)
            b=V((a.x,a.y-.026*s,surface(a.x,a.y-.026*s,False)+.039))
            g.rod(a,b,.015,'Casting',14,.025,.004)
            g.bolt(a+d*.016*axis,d*axis,.01,'Steel')
            g.box(b,(.054,.082,.026),'Casting',edge=.006)
    emit(g,col,name+' • edge returns and goosenecks',pivot,transform(p))
    emit(casing,col,name+' • hinge guides')
    animate(emit(runner,col,name+' • sliding carriers'),[transform(m.translation-p) for m in path])
    x=3.532 if fwd else 4.654
    y=(.53 if fwd else .488)*s
    a=V((x,y,surface(x,y,False)+(.239 if fwd else .074)))
    b=V((x,(.63 if fwd else .676)*s,3.695 if fwd else 3.362))
    g=Parts()
    if fwd:
        # Twin open-web lugs stand the spherical eye off the door. Their feet
        # straddle a rib, so the strut clears the edge of the aperture.
        for sign in (-1,1):
            top=a+sign*.036*X
            for dy in (-.123,.086):
                foot=top+dy*s*Y
                foot.z=surface(foot.x,foot.y,False)+.042
                g.rod(foot,top,.021,'Casting',12,.014,.003)
                g.box(foot,(.042,.059,.022),'Casting',edge=.004)
                for j in (-1,1):g.bolt(foot+.012*Z+.02*j*Y,Z,.005,'Zinc')
            g.rod(top-X*.012,top+X*.012,.029,'Casting',24,edge=.003)
        g.rod(a-.137*Z-.042*X-.078*s*Y,a-.137*Z+.042*X-.078*s*Y,.012,'Titanium',14)
    else:g.rod(a-.046*Z,a,.038,'Casting',16,.026)
    pin(g,a,X,.052,.025)
    emit(g,col,name+' • jack lug',pivot,transform(p))
    g=Parts()
    pin(g,b,X,.049,.026)
    c=V((x,.8045*s,b.z))
    g.rod(b,c,.026,'Titanium',18)
    g.box(c-.012*s*Y,(.094,.023,.082),'Casting',edge=.006)
    for dx in (-.032,.032):g.bolt(c+dx*X-.024*s*Y,-s*Y,.008,'Steel')
    emit(g,col,name+' • jack bracket')
    ram(col,name+' jack',repeat(b),[m@(a-p) for m in path],.029,X)

def build(source,parent):
    col=collection(TAG+'Nose • steering and retraction',parent)
    shaft,path=leg(source,col)
    stay(col,path)
    main_ram(col,shaft,path)
    keeper(col,shaft,path)
    for s,side in SIDES:
        for fwd in (True,False):doors(source,parent,fwd,s,side)
