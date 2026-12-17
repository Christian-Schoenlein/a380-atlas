"""High lift and ground spoiler exhibit. Local sections follow Airbus AC 2-3-0
sheets 3, 4 and 8, 300 t column. This is a separate, static display pose.
"""
from studio import *
from foils import *
from highlift import SLATS,TRAILING,SPOILERS,TRACKS
from wings import leading,trailing,spoiler,stations
from skin import fus_mark

DROOP_Z=Spline([7.23,10.48,13.835],[4.10,4.78,5.32])
SLAT_Z=Spline([14.975,17.26,20.915,24.975,25.94,30.41,35.28,38.34],[5.34,5.61,5.85,6.04,6.21,6.40,6.58,6.75])
FLAP_Z=Spline([4.29,12.41,18.992,25.59],[1.71,3.66,4.92,5.61])
TRACK_Z=[2.37,3.12,3.42,3.89,4.35]
FRACTION_DRIVE=[.625,.478,.553,.329,.451,.48,.611,.261]

def pin(b,c,w,r,axis=Vector((0,1,0))):
    c=Vector(c);a=axis*w*.5
    b.cylinder(c-a,c+a,r,P.trim,24)
    for k in (-1,1):
        p=c+a*k;d=axis*k
        b.cylinder(p,p+d*.009,r*.86,P.al,20)
        b.cylinder(p+d*.009,p+d*.019,r*.518,P.nickel,6)
        b.ring(p+d*.006,d,r*.75,.0036,P.satin,16,5)

def ram(b,c,t,scale=1.):
    c,t=Vector(c),Vector(t)
    b.cylinder(c,c.lerp(t,.634),.056*scale,P.trim,24)
    b.cylinder(c.lerp(t,.62),t,.032*scale,P.nickel,24)
    for f in (.055,.211,.541,.603):
        b.ring(c.lerp(t,f),t-c,.056*scale,.006*scale,P.al,20,7)
    for point in (c,t):pin(b,point,.175*scale,.071*scale)

# All section functions return actual aircraft X and Z in metres. An ordinate
# v of 0 or 1 samples the lower or upper surface. The two sets of splines
# are driven by ground height at the span station, including the swept tip.
_slx=[0.,.002,.01,.03,.067,.14,.26,.41,.62,.825,1]
_slu=Spline(_slx,[.182,.243,.317,.406,.506,.613,.761,.868,.954,.994,1.0])
_sll=Spline(_slx,[.182,.13,.072,.022,.0,.012,.116,.344,.674,.89,.985])
def slat(y,u,v):
    a,c=chord(y)
    length=c*leading(y)
    base=SLAT_Z(y)
    extent=foil(leading(y),y,True)+.012-base-.08*(1-trans(25,36,y))
    return a-.413*length+u*length*.913,base+extent*mix(_sll(u),_slu(u),v)

def lip(y,u,v):
    # Fixed rounded leading edge behind the slat.
    a,c=chord(y);r=leading(y)
    lo,hi=foil(r,y),foil(r,y,True)
    h=sqrt(clamp(u)*(2-u))
    return a+c*r*(.545+.455*u)+.003,mix(lo,hi,.457+h*(v-.457))

_ld=[0,.003,.012,.045,.089,.2,.4,.66,.85,1.]
_du=Spline(_ld,[.252,.339,.413,.531,.632,.779,.914,.98,.997,1.])
_dl=Spline(_ld,[.252,.185,.126,.046,.006,0.,.024,.039,.028,0.])
def droop(y,u,v):
    a,c=chord(y);r=leading(y)
    down=DROOP_Z(y);hi=foil(r,y,True);lo=foil(r,y)
    z=mix(down,hi,mix(_dl(u),_du(u),v))
    z+=max(0.,lo-down)*(1-v)*trans(.2,1,u)
    return a+c*r*u+.179*(1-u)-.006,z

def flap(y,u,v):
    a,c=chord(y);rear=trailing(y);length=(1-rear)*c
    lo=foil(rear,y)
    dep=FLAP_Z(y)
    start=lo-.086-.062*trans(4.29,12.41,y)
    # Forward return under the aft edge of the box and rounded, tapered nose.
    depth=sqrt(max(.38,length*length-(start-dep)**2))
    thickness=(foil(rear,y,True)-lo)*.501+.084
    curve=thickness*sqrt(max(0.,1-(max(0.,.16-u)/.16)**2))*(1-u)**1.384
    datum=mix(start,dep+.473*.018,u)+.0075*(1-u)+.049*sin(u*pi)
    nose=1.605-.782*trans(5.5,12.41,y)-.442*trans(12.41,23,y)
    return a+c*rear+nose+depth*u,datum+(v-.473)*(curve+.018*u)

def raised(y,u,v):
    a,c=chord(y)
    f=spoiler(y);x=a+f*c;z=foil(f,y,True)+.054
    length=c*(trailing(y)-f)-.025
    # Slightly different outboard height to follow the spoiler line.
    tilt=radians(45.2-6.7*trans(24,33,y))
    H=(v-1)*(.054-.031*u**2)
    return x+.009+length*u*cos(tilt)-H*sin(tilt),z+length*u*sin(tilt)+H*cos(tilt)

def at(fn,y,s,u,v,h=0):
    x,z=fn(y,u,v)
    return Vector((x,s*y,z+h))

def cover(b,fn,s,l,r,finish,base,edge=P.trim,chordwise=36):
    span=stations(l,r,.102)
    topbot=[]
    for v in (1,0):
        rows=[[tuple(at(fn,y,s,.5-.5*cos(j*pi/chordwise),v)) for j in range(chordwise+1)] for y in span]
        colour=finish if v else base
        b.grid(rows,colour,rev=(s<0)==bool(v))
        topbot.append(rows)
    top,bot=topbot
    for i,where in [(0,s<0),(-1,s>0)]:
        if sum((a-b)**2 for a,b in zip(top[0][i],bot[0][i]))>1.e-10:
            b.grid([[row[i] for row in top],[row[i] for row in bot]],edge,s=False,rev=where)
    for idx in (0,-1):
        t,d=top[idx],bot[idx]
        for j in range(chordwise):
            f=[t[j],t[j+1],d[j+1],d[j]]
            if f[2]==f[1]:f.pop(2)
            if f[0]==f[-1]:f.pop()
            b.poly(f,edge,rev=(idx==0)==(s>0))
    return b

def detail(b,fn,s,l,r,us,md=P.seam):
    for u in us:
        b.tube([at(fn,y,s,u,1,.002) for y in stations(l,r,.073)],.0037,md,6)
        for y in np.arange(l+.08,r-.066,.133):
            p=at(fn,y,s,u+.012,1,.0013)
            b.ball(p,(.0056,.0056,.002),P.rivet,7,3)
    for y in (l+.04,r-.04):
        b.tube([at(fn,y,s,u,1,.0025) for u in np.linspace(.075,.98,36)],.0034,md,6)

def fore(v,s,label,side,stroke=1.):
    from lift_cycle import contours
    slat,droop,lip,_,_=contours(stroke)
    act=v.library(side+' • Slat tracks')
    mov=v.library(side+' • Nose devices')
    for name,l,r in SLATS:
        if not name.startswith(('Slat','Droop')):continue
        is_slat='Slat' in name
        fn=slat if is_slat else droop
        # The inboard end of the first slat in each bank is relieved over
        # the engine pylon. The short fixed shoe remains around the strut.
        if name in ('Slat 2','Slat 5'):
            end=15.215 if name=='Slat 2' else 26.117
            def shoe(y,u,v):
                t=leading(y)*(u-.002*u)
                x=chord(y)[0]+t*chord(y)[1]
                return x,mix(foil(t,y),foil(t,y,True),v)
            cover(Batch(),shoe,s,l+.005,end-.005,lambda i,j:P.nickel if j<10 else P.wing3,P.wing).finish(label+' • '+name+' pylon cuff',mov)
            l=end
        if is_slat:
            b=cover(Batch(),lip,s,l+.005,r-.005,P.wing,P.seam)
            b.finish(label+' • Fixed lip behind '+name,mov)
        b=cover(Batch(),fn,s,l+.006,r-.006,lambda i,j:P.nickel if j<10 else P.wing3,lambda i,j:P.nickel if j<11 else P.wing)
        detail(b,fn,s,l+.007,r-.007,[.18,.844])
        b.tube([at(fn,y,s,.077,0,.03) for y in stations(l+.013,r-.013,.112)],.017,P.al,10)
        o=b.finish(label+' • '+name+' extended',mov)
        o['High lift device']=name
        o['Span stations']=[l,r]
        if is_slat:
            b=Batch()
            for y in [mix(l,r,.193),mix(l,r,.793)]:
                # The hollow track curves into the fixed nose, between
                # retaining lips. Rollers sit either side of the web.
                head=at(slat,y,s,.292,.37)
                foot=at(lip,y,s,.91,.418)
                size=.88-.28*trans(22.5,38,y)
                def point(f,u=0,h=0):
                    return head.lerp(foot,f)+Vector((0,u*size,(h+.097*sin(pi*f))*size))
                for u in (-.062,.062):
                    for h,w,d in [(0,.019,.106),(.051,.042,.016),(-.051,.042,.016)]:
                        pts=[point(t,u,h) for t in np.linspace(0,1,23)]
                        b.grid([[tuple(q+Vector((0,a*w*size,b0*d*size))) for a,b0 in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]] for q in pts],P.al,True,s=False,cap=True)
                for f in np.linspace(.16,.91,18):
                    b.beam(point(f,-.052,.011),point(f,.052,.011),.018*size,.019*size,P.satin)
                for f in (.025,.407,.699):
                    pin(b,point(f),.158*size,.036*size)
                for d in (-1,1):
                    b.beam(point(.001,d*.103,.148),point(.09,d*.103,-.022),.048,.052,P.trim,.005)
                b.tube([point(t,.126,.018+.022*cos(t*pi*3)) for t in np.linspace(.07,.82,32)],.012,P.dark,8)
            b.finish(label+' • '+name+' curved tracks',act)


def rear(v,s,label,side,stroke=1.):
    from lift_cycle import contours
    _,_,_,flap,raised=contours(stroke)
    aft=v.library(side+' • High-lift flaps')
    panels=v.library(side+' • Ground spoilers')
    actuators=v.library(side+' • Spoiler rods')
    for name,l,r in TRAILING[1:4]:
        b=cover(Batch(),flap,s,l+.009,r-.009,lambda i,j:P.al if j<6 else P.wing3,P.wing)
        detail(b,flap,s,l+.016,r-.016,[.102,.818])
        for y in np.linspace(l+.096,r-.096,2+round((r-l)/1.31)):
            b.tube([at(flap,y,s,u,1,.002) for u in np.linspace(.016,.984,29)],.0037,P.seam,6)
            for u in [.108,.806,.883]:
                b.ball(at(flap,y,s,u,1,.001),(.008,.008,.003),P.al,8,4)
        o=b.finish(label+' • '+name+' extended',aft)
        o['High lift device']=name
        o['Span stations']=[l,r]
    for yc in [7.23,12.65,16.48,19.87,22.54,24.69]:
        def mark(x,y):
            yy=yc+y*s
            return tuple(at(flap,yy,s,.246+x/(flap(yy,1,1)[0]-flap(yy,0,1)[0]),1,.008))
        fus_mark(label+' • Flap movement marking',aft,'roll',mark,P.ink,rev=s<0)
    for i,(l,r) in enumerate(SPOILERS):
        l=max(4.451,l+.013);r-=.013
        b=cover(Batch(),raised,s,l,r,P.wing3,P.wing2,P.trim,21)
        detail(b,raised,s,l+.005,r-.005,[.122,.873])
        for u in [.064,.281,.772]:
            b.tube([at(raised,y,s,u,0,-.013) for y in stations(l+.022,r-.022,.106)],.023,P.trim,9)
        for y in np.linspace(l+.046,r-.046,round((r-l)/.335)+2):
            b.beam(at(raised,y,s,.08,0,-.019),at(raised,y,s,.829,0,-.019),.044,.035,P.al,.004,hint=(0,1,0))
        o=b.finish(label+' • Raised spoiler '+str(i+1),panels)
        o['High lift device']='Spoiler '+str(i+1)
        o['Span stations']=[l,r]
        b=Batch()
        for y in [mix(l,r,u) for u in (.076,.452,.886)]:
            p=at(raised,y,s,.006,.42)
            pin(b,p,.178,.043)
            for d in (-1,1):
                q=p+Vector((0,d*.061,0))
                b.beam(q+Vector((-.131,0,-.031)),q,.029,.041,P.trim,.005,hint=(0,1,0))
        y=mix(l,r,FRACTION_DRIVE[i])
        x,_,z=wpoint(mix(spoiler(y),trailing(y),.78),s*y,True)
        a=Vector((x,s*y,z-.116));t=at(raised,y,s,.454,0,-.067)
        ram(b,a,t,.932 if i<5 else .813)
        for d in [-1,1]:
            q=Vector((0,d*.083,0))
            b.beam(t+q,at(raised,y,s,.244,0,-.019)+q,.025,.054,P.trim,.005,hint=(0,1,0))
            b.beam(t+q,at(raised,y,s,.539,0,-.019)+q,.025,.068,P.trim,.006,hint=(0,1,0))
        b.tube([a+Vector((0,-.055,0)),a+Vector((.106,-.043,.095)),a+Vector((.182,.013,.047)),a+Vector((.146,.122,-.031)),a+Vector((.029,.11,-.115))],.012,P.dark,10)
        b.finish(label+' • Lift rod '+str(i+1),actuators)

def tracks(e,v,s,label,side,stroke=1.):
    from lift_cycle import contours
    _,_,_,flap,_=contours(stroke)
    cf=v.library(side+' • Fairings')
    mech=v.library(side+' • Dropped hinge links')
    for index,(y,width,cant,ordinates) in enumerate(TRACKS):
        x0=ordinates[0][0];x1=ordinates[-1][0]
        join=mix(x0,x1,.411)
        low=Spline(*list(zip(*ordinates)))(join)
        pivot=Vector((join,s*y,low+.087))
        ref=e.attached[label+str(index+2)+' • Flap track fairing']
        head=e.clip(ref,cf,'Forward',[(0,join-.003,-1)])
        tail=e.clip(ref,cf,'After',[(0,join+.003,1)])
        # Set the lowest point of each canted fairing. Rotate the trailing
        # segment about its transverse hinge and retain the forward section.
        V=np.empty(len(tail.data.vertices)*3,np.float32)
        tail.data.vertices.foreach_get('co',V)
        delta=V.reshape((-1,3))-np.asarray(pivot)
        lo=0.;hi=1.2
        for j in range(24):
            ang=(lo+hi)*.5
            z=(cos(ang)*delta[:,2]-sin(ang)*delta[:,0]).min()+pivot.z
            if z<TRACK_Z[index]:hi=ang
            else:lo=ang
        ang*=stroke
        move=Matrix.Translation(pivot)@Matrix.Rotation(ang,4,'Y')@Matrix.Translation(-pivot)
        tail.matrix_world=move@tail.matrix_world
        # The seal line on the upper side of each cover follows the flap
        # underside. Preserve the loaded height and round the corners of
        # the transition, including the leading return of the flap.
        if index<4:
            world=tail.matrix_world.copy()
            inverse=world.inverted_safe()
            for vert in tail.data.vertices:
                p=world@vert.co
                h=abs(p.y)
                xbase=flap(h,0,0)[0];xend=flap(h,1,0)[0]
                u=clamp((p.x-xbase)/(xend-xbase),.015,1.)
                roof=flap(h,u,0)[1]-.044
                gap=min(.123,max(.005,(roof-TRACK_Z[index])*.45))
                if p.z>roof-gap:
                    p.z=mix(p.z,roof-gap/(1.+(p.z-roof+gap)/gap),stroke)
                    vert.co=inverse@p
            tail.data.update()
        tail['Ground clearance in m']=TRACK_Z[index]
        tail['Track']=index+2
        b=Batch()
        # Paired lugs support the cover and the underside saddle. Track 6
        # attaches to the outer flap inboard of the aileron.
        yy=min(y,25.409)
        base=Vector((join-.562,y*s,wing(join-.562,y)-.055))
        link=move@Vector((mix(x0,x1,.689),y*s,Spline(*list(zip(*ordinates)))(mix(x0,x1,.689))+.257))
        fix=at(flap,yy,s,.479,.178)
        shoe=at(flap,yy,s,.158,.147)
        for sign in (-1,1):
            q=Vector((0,.199*sign,.0))
            for a,d in [(base,pivot),(pivot,link),(base,shoe),(shoe,link),(link,fix),(shoe,fix)]:
                b.beam(a+q,d+q,.054,.096,P.al,.012,hint=(0,1,0))
            for p in (pivot,link,fix,shoe):pin(b,p+q,.097,.077)
        ram(b,base,link)
        b.cylinder(pivot-Vector((0,.329,.0)),pivot+Vector((0,.329,.0)),.053,P.satin,20)
        # Elastomer side cheeks bridge the small change in angle at the split.
        for sig in (-1,1):
            rows=[]
            for h in [.146,.272,.436,.553,.721,.821]:
                d=(1-h)*cant*4*tanh(width*.46)
                p=Vector((join,s*(y+d+sig*width*.395),mix(low,wing(join,y),h)))
                rows.append([p-Vector((.035,0,0)),move@(p+Vector((.035,0,0)))])
            b.grid(rows,P.trim,rev=(sig>0)==(s>0))
        b.finish(label+str(index+2)+' • Fairing stays and pivots',mech)
    # Inboard flap root fitting, between the first fairing and body.
    b=Batch()
    y=4.615
    front=Vector(wpoint(trailing(y)-.013,y*s,False))
    lower=front+Vector((.611,.0,-.526))
    for sign in (-1,1):
        q=Vector((0,.107*sign,0))
        b.beam(front+q,lower+q,.067,.144,P.trim,.009,hint=(0,1,0))
        b.beam(lower+q,at(flap,y,s,.314,.289)+q,.069,.147,P.al,.01,hint=(0,1,0))
    ram(b,front+Vector((-.621,0,0)),lower)
    b.finish(label+'1 • Inboard flap support',mech)

def build(e):
    v=e.Show(22,'Extended wing surfaces',False)
    v.s.collection.children.unlink(e.soft)
    v.s.world=e.master.world
    for c in e.master.collection.children:
        if c.name in ('Studio • Sun & sky','Studio • Apron'):v.s.collection.children.link(c)
    def keep(o,n,k,p):
        if not k.startswith('03'):return True
        if p[-1].endswith('Flight controls'):return 'Aileron' in n
        if p[-1].endswith('High-lift mechanisms'):return 'Slat torque tube' in n
        if p[-1].endswith('Track covers'):return False
        if p[-1].endswith('Edge structure'):return 'shear webs' in n or 'edge webs' in n
        if 'Movement caution' in n:return abs(o.bound_box[0][1])>25.59
        return True
    v.filter(keep)
    for s,label,side in [(-1,'L','Port'),(1,'R','Starboard')]:
        fore(v,s,label,side)
        rear(v,s,label,side)
        tracks(e,v,s,label,side)
    v.add('High lift',(79.821,-56.782,22.154),(36.925,-.624,6.807),30.1,dx=.051)
    v.add('Spoiler panels',(53.812,-32.945,15.919),(38.492,-15.733,5.978),38.5)
    v.add('Landing flaps',(58.451,-8.71,7.559),(38.71,-17.245,4.267),35.2)
    v.add('Slats and engines',(10.76,-40.514,10.715),(32.925,-22.112,6.163),41)
    v.add('Slat tracks extended',(34.819,-22.972,4.027),(34.308,-21.704,6.544),42.4,.51)
    v.add('Droop nose',(14.947,-12.316,6.312),(24.282,-10.045,5.182),39.4)
    v.add('Deflected tracks',(45.637,-29.211,3.535),(40.33,-18.747,4.493),34,.31)
    v.add('Flap linkage',(41.275,-16.216,3.151),(39.057,-13.657,4.327),37,.56)
    v.add('Raised spoiler ram',(43.089,-16.383,7.545),(38.492,-16.977,6.527),43)
    v.add('Flap profile',(51.031,-35.104,6.551),(40.837,-17.744,5.179),49)
    v.add('Over the spoilers',(50.503,-6.331,14.456),(37.599,-20.218,6.526),36)
    v.add('On the rollout',(91.901,62.268,12.34),(36.27,.508,7.72),29.52,dx=-.059)
    v.finish()

