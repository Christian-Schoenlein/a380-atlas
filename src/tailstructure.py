"""Cutaway empennage in the static pose of tail.py. SI metres.

Fitted to the existing analytical surfaces. Internal stations and equipment
geometry are an illustration. References and limits in qa/tailstructure.txt.
"""
from types import SimpleNamespace
from studio import *
from tail import hpoint,vpoint,horizontal,vertical
from section import mix,clamp,surface

X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
M=SimpleNamespace()
# Root plane, wet box end, surge bay end, then the dry outboard box.
H_RIB=(.735,1.26,1.777,2.30,2.85,3.407,3.966,4.50,5.34,5.848,
       6.34,6.879,7.408,7.936,8.458,8.955,9.454,9.954,10.45,
       10.946,11.44,11.93,12.412,12.878,13.305,13.693,14.064,14.396,14.621)
V_RIB=(10.988,11.361,12.02,12.67,13.283,13.881,14.44,15.175,15.923,16.674,
       17.425,18.19,18.947,19.71,20.475,21.237,22.0,22.735,23.47,23.886)

def finishes():
    for key,label,tint,rough,metal in [
        ('carbon','CFRP laminate','29393e',.40,.23),('spar','Sealed spar','576963',.44,.27),
        ('web','Rib primer','8a9e90',.48,.29),('edge','Edge primer','bcc9aa',.43,.28),
        ('foot','Shear fitting','7c8f89',.36,.54),('phos','Passivated fittings','c6a367',.36,.69),
        ('cast','Valve blocks','778588',.4,.53),('blue','Union nuts','286b92',.29,.49),
        ('orange','Fire sleeve','af492b',.52,.07),('ochre','Circuit identification','e9ae32',.39,.17),
        ('fuel','Wet box sealant','918360',.49,.18),('baffle','Fuel resistant primer','b5ae86',.46,.22),
        ('wet','Joint compound','443e32',.52,.04),('jacket','Power cable','dadbcb',.54,.02)]:
        tex=(155,.15,.00035,.105) if key in ('carbon','spar','web','fuel','baffle','cast') else None
        setattr(M,key,mat('Empennage • '+label,tint,rough,metal,noise=tex))
    M.plate=imgmat('Empennage • Identification plates',ASSET/'tailstructure/tags.png',rough=.39,metal=.26)

def plate(b,i,p,u,v):
    x,y=(i%4)/4,1-(i//4+1)/4
    b.poly([p+(u*a+v*c)*.5 for a,c in [(-1,-1),(1,-1),(1,1),(-1,1)]],M.plate,
           uv=[(x+.002+a*.246,y+.002+c*.246) for a,c in [(0,0),(1,0),(1,1),(0,1)]])

def pin(b,p,axis,r=.008,m=None,n=6):
    # Countersunk shoulder and hex head, with the back embedded in the flange.
    u,v,w=frame(axis)
    offset=[(u*co+v*si)*r for co,si in circle(n)]
    b.grid([[tuple(p+q*scale+w*(r*d)) for q in offset] for d,scale in [(-.14,1.12),(.42,.85)]],
           m or P.rivet,True,s=False)
    b.face(tuple(range(len(b.v)-n,len(b.v))),m or P.nickel)

def lathe(b,p,axis,stations,n=18):
    u,v,w=frame(axis);ring=[u*x+v*y for x,y in circle(n)]
    b.grid([[tuple(p+w*z+q*r) for q in ring] for z,r,_ in stations],lambda i,j:stations[i][2],True,cap=True)

def ferrule(b,o,d,r,colour):
    w=unit(d)*r
    b.cylinder(o-w*1.58,o+w*1.59,1.32*r,P.nickel,10)
    b.cylinder(o-w*.71,o+w*.71,1.58*r,colour,6)

def line(b,pts,r,m,rad=.037,ends=True):
    points=[Vector(p) for p in pts];curve=[points[0]]
    for a,o,c in zip(points,points[1:],points[2:]):
        d=min(rad,(a-o).length*.4,(c-o).length*.4)
        l=unit(a-o)*d;h=unit(c-o)*d
        curve.extend(o+l*(1-t)**2+h*t*t for t in (0,.25,.5,.75,1))
    curve.append(points[-1])
    b.tube(curve,r,m,9)
    if ends:
        ferrule(b,curve[0],curve[1]-curve[0],r,M.blue)
        ferrule(b,curve[-1],curve[-1]-curve[-2],r,M.phos)

class Foil:
    """s is span or height. t runs from the nose through the hinge to the trailing edge.
    d is signed fraction of local half-thickness. X cross S points to the inspection side N.
    """
    def __init__(self,fin):
        self.fin=fin
        self.S,self.N=(Z,-Y) if fin else (Y,Z)
        self.ribs=V_RIB if fin else H_RIB
        self.f,self.a,self.h=(.135,.542,.70) if fin else (.17,.600,.7185)
        self.start,self.end=self.ribs[0],self.ribs[-1]
        self.name='Fin' if fin else 'Starboard'
        self.act=(11.69,14.807,17.812,20.857) if fin else (3.13,5.592,7.673,9.707)

    @lru_cache(maxsize=2048)
    def chord(self,s):
        if self.fin:
            le,h,te,r=vertical(s)
            # Ignore the dorsal fillet at the root of the swept leading edge.
            if s<11.65:le=max(le,56.014+(s-11.65)*.965)
            return le,h,te
        le,te,_,_=horizontal(s)
        return le,mix(le,te,self.h),te

    def span(self,s,t):
        le,h,te=self.chord(s)
        return (h-le)/self.h if t<=self.h else (te-h)/(1-self.h)

    def point(self,s,t,d=0):
        if self.fin:
            le,h,te=self.chord(s)
            x=le+(h-le)*t/self.h if t<=self.h else h+(te-h)*(t-self.h)/(1-self.h)
            return Vector((x,vpoint(x,s,-1)[1]*d,s))
        x,y,hi=hpoint(t,s)
        lo=hpoint(t,s,False)[2]
        # Local relief around the lower root gasket and the recessed logo lamp.
        floor=1-.195*exp(-((s-2.35+1.23*t)/.245)**2) if 1.33<s<2.63 else 1.
        roof=1-.235*exp(-((s-6.92)/.205)**2-((t-.568)/.047)**2) if 6.5<s<7.36 else 1.
        u=.5*((floor+roof)*d+roof-floor)
        return Vector((x,y,(lo+hi+u*(hi-lo))*.5))

    def r(self,s,t):
        return (self.point(s,t,1)-self.point(s,t,0)).length

    def finish(self,b,c,name):
        return b.finish(self.name+' • '+name,c)

def spar(g,c,t,start,end,name,kind='main'):
    """Tapered I section with separate shoulders, chamfered caps and staggered fasteners."""
    b=Batch()
    main=kind=='main';tail=kind=='tail'
    steps=ceil((end-start)/.107)
    data=list(np.linspace(start,end,steps+1))
    def section(s):
        r=g.r(s,t)
        w=min(.069 if main else .046,r*.23)
        wall=min(.010 if main else .006,r*.051)
        return r,w,wall
    rows=[];caps=[[],[]]
    for s in data:
        p=g.point(s,t);r,w,a=section(s)
        v=g.N*r;u=X*w
        rows.append([p+X*(a*i)+v*(j*.871) for i,j in [(-1,-1),(-1,1),(1,1),(1,-1)]])
        for k,d in enumerate((-1,1)):
            profile=[(-1,.871),(-1,.914),(-.91,.924),(.91,.924),(1,.914),(1,.871),(.32,.871),(.21,.828),(-.21,.828),(-.32,.871)]
            caps[k].append([p+u*i+v*j*d for i,j in profile[::d]])
    b.grid(rows,M.carbon if tail else M.spar,True,s=False,cap=True)
    for k in range(2):
        b.grid(caps[k],lambda i,j:M.edge if j==(2 if k else 6) else M.foot,True,s=False,cap=True)
    if not tail:
        for i,s in enumerate(np.arange(start+.059,end-.036,.098 if main else .145)):
            r,w,a=section(s)
            for d in (-1,1):
                pin(b,g.point(s,t)+g.N*(d*r*.924)+X*w*(.55 if i%2 else -.55),g.N*d,min(.009,w*.21))
    g.finish(b,c,name)

def panel(b,g,s,t0,t1,n,ma,solid=False):
    """Web with true openings. Each flared eye returns through the web to the reverse face."""
    a=.008 if t0<g.h else .005
    def point(t,d,w):
        return g.point(s,t,d)+g.S*w
    if solid:
        b.grid([[point(t,d,w) for d,w in [(-.883,-a),(-.883,a),(.883,a),(.883,-a)]]
                for t in np.linspace(t0,t1,18)],ma,True,s=False,cap=True)
        return
    for i in range(n):
        t=mix(t0,t1,(i+.5)/n)
        dt=(t1-t0)/n/2;rw=dt*g.span(s,t)
        rh=g.r(s,t)*.857
        r=min(rw,rh)
        # Round-ended apertures are shallower near the nose and the feather edge.
        ax=min(r*.96,rw*.66);az=min(r*1.12,rh*.625)
        if t0<.04:ax*=.79;az*=.83
        if t0>g.h:ax=min(.75*rw,r*1.55)
        loops=[[] for _ in range(6)]
        for cs,sn in circle(40 if r>.14 else 24):
            edge=max(abs(cs),abs(sn))
            ext=point(t+dt*cs/edge,.865*sn/edge,0)
            center=g.point(s,t)
            hole=center+X*(ax*cs)+g.N*(az*sn)
            rim=(X*cs+g.N*sn)*min(.021,.11*r)
            for row,p,w in zip(loops,[ext,hole+rim,hole,hole,hole+rim,ext],
                                [-a,-a,-1.85*a,1.85*a,a,a]):
                row.append(p+g.S*w)
        # Small heads on the reinforcement flanges, separate from the ribs.
        if r>.178:
            for cs,sn in circle(10):
                hp=center+X*((ax+.032)*cs)+g.N*((az+.032)*sn)
                for side in (-1,1):
                    pin(b,hp+g.S*(side*a),side*g.S,.0067,M.phos)
        b.grid(loops,lambda j,k:ma if j in (0,4) else M.edge if j in (1,3) else M.foot,
               True,s=False)

def rib(g,b,s,t0,t1,n,ma,solid=False):
    panel(b,g,s,t0,t1,n,ma,solid)
    # Continuous top and bottom rib feet. The narrow aft flap feathers with its outer shell.
    steps=max(8,n*4)
    for d in (-1,1):
        rows=[]
        for t in np.linspace(t0,t1,steps+1):
            p=g.point(s,t);v=g.r(s,t)*g.N*d
            w=min(.039,g.r(s,t)*.24)
            rows.append([p+v*z+g.S*(i*w) for i,z in [(-1,.851),(1,.851),(1,.90),(-1,.90)][::d]])
        b.grid(rows,M.edge if ma!=M.baffle else M.baffle,True,s=False,cap=True)
        if t0>=g.f and t1<.95:
            for i,t in enumerate(np.linspace(t0,t1,2+round(g.span(s,t0)*(t1-t0)/.115))[1:-1]):
                r=g.r(s,t);w=min(.039,r*.24)
                p=g.point(s,t)+g.N*(.900*r*d)+g.S*(w*.53*(-1 if i%2 else 1))
                pin(b,p,g.N*d,min(.0086,w*.263),P.trim)
    if t0==g.f:
        # Stamped angle and double line of bolts at both web-to-spar joints.
        for t,sign in ((t0,1),(t1,-1)):
            p=g.point(s,t)
            r=g.r(s,t)
            if r<.123:continue
            for side in (-1,1):
                q=p+X*(sign*.081)+g.S*side*.013
                b.beam(q-g.N*r*.826,q+g.N*r*.826,.103,.012,M.foot,hint=g.S)
                for k in (-.68,-.34,0,.34,.68):
                    a=q+g.N*k*r+g.S*side*.006+X*(.021*sign)
                    pin(b,a,side*g.S,.010,M.phos)
                for k in (-1,1):
                    q=p+g.N*(k*.838*r)+g.S*side*.011
                    w=min(.16,r*.39)
                    b.grid([[q+X*(sign*x*w)-g.N*(k*z*w)+g.S*side*v
                             for x,z in [(0,0),(1,.02),(.95,.12),(.18,.93),(.0,1)]] for v in (0,.012)],
                           M.spar,True,s=False,cap=True,rev=sign*k*side<0)
                    for x,z in [(.65,.133),(.17,.61)]:pin(b,q+g.S*side*.012+X*sign*x*w-g.N*k*z*w,g.S*side,.0075)

    for t in np.linspace(t0,t1,n+1)[1:-1]:
        r=g.r(s,t)
        w=min(r*.16,.033)
        for d in (-1,1):
            p=g.point(s,t)+g.S*d*.010
            b.beam(p-g.N*(r*.848),p+g.N*(r*.848),w*1.85,.009,M.foot,hint=g.S)
            b.beam(p-g.N*(r*.846)+g.S*d*.014,p+g.N*(r*.846)+g.S*d*.014,.010,.030,ma,hint=g.S)
            if r>.18:
                for k in (-.68,0,.68):pin(b,p+g.N*(r*k)+g.S*d*.005+X*w*.52,g.S*d,.007)

def align(g,s,b,first):
    # Sweep the rib foot with the local profile. This is especially important
    # at the tips where the leading edge sweeps across even a narrow flange.
    le=g.chord(s)[0];length=g.span(s,.3)
    for i in range(first,len(b.v)):
        p=Vector(b.v[i])
        sp=p.dot(g.S)
        if abs(sp-s)<1e-6:continue
        t=(p.x-le)/length
        a=g.point(s,t)
        d=(p-a).dot(g.N)
        r=(g.point(s,t,1 if d>0 else -1)-a).length
        b.v[i]=g.point(sp,t,d/r)

def fixed(g,c):
    spar(g,c,g.f,g.start,g.end,'Front spar & caps')
    spar(g,c,g.a,g.start,g.end,'Rear spar & caps')
    frame,bay,nose,shear=Batch(),Batch(),Batch(),Batch()
    for i,s in enumerate(g.ribs):
        batches=[frame,nose,bay,shear]
        starts=[len(b.v) for b in batches]
        wet=not g.fin and i<=8
        abut=i in (0,len(g.ribs)-1) or (wet and i in (7,8))
        chord=g.span(s,.3)
        n=5 if wet else max(2,round(chord*(g.a-g.f)/.775))
        rib(g,frame,s,g.f,g.a,n,M.baffle if wet else M.web,abut)
        f0=.042 if i==len(g.ribs)-1 else .024
        rib(g,nose,s,f0,g.f,max(1,round((g.f-f0)*chord/.492)),M.spar)
        # Nose closing shoe.
        nose.beam(g.point(s,f0,-.8),g.point(s,f0,.8),.023,.025,M.foot,hint=X)
        if i%2==0 or i==len(g.ribs)-1 or min(abs(s-q) for q in g.act)<.4:
            rib(g,bay,s,g.a,g.h-.018,max(1,round((g.h-.018-g.a)*chord/.53)),M.spar)
        for t in (g.f,g.a):
            r=g.r(s,t)
            p=g.point(s,t)
            for d in (-1,1):
                off=X*(d*.032)
                shear.beam(p+off-g.N*(.833*r),p+off+g.N*(.833*r),.058,.064,M.foot,hint=g.S)
                for k in (-.72,-.37,.0,.37,.72):
                    pin(shear,p+g.N*(k*r)+d*.061*X,X*d,min(.011,r*.061),M.phos)
        for b,j in zip(batches,starts):align(g,s,b,j)
    g.finish(frame,c,'Box ribs, flared holes & baffles')
    g.finish(shear,c,'Spar posts & shear fasteners')
    g.finish(nose,c,'Leading edge formers')
    g.finish(bay,c,'Trailing edge support ribs')
    for d,side in [(-1,'Far' if g.fin else 'Lower'),(1,'Near' if g.fin else 'Upper')]:
        b=Batch()
        for t in [.057]+list(np.linspace(g.f,g.a,9)[1:-1]):
            rows=[]
            for s in np.linspace(g.start,g.end,96):
                p=g.point(s,t)
                w=min(g.r(s,t)*.145,.037)
                v=g.r(s,t)*d*g.N
                rows.append([p+v*z+X*w*x for x,z in [(-1,.917),(-.68,.917),(-.43,.841),(.43,.841),(.68,.917),(1,.917),(1,.907),(.79,.907),(.52,.825),(-.52,.825),(-.79,.907),(-1,.907)][::-d]])
            b.grid(rows,lambda i,j:M.spar if j in (2,8) else M.carbon,True,s=False,cap=True)
        g.finish(b,c,side+' • Hat stringers')

def movable(g,c,first):
    a,d=(10.458,15.865) if first else (15.977,23.886)
    if not g.fin:a,d=(1.742,6.288) if first else (6.401,14.63)
    name=(('Lower' if first else 'Upper')+' rudder' if g.fin else ('Inner' if first else 'Outer')+' elevator')
    t0=g.h+.035
    spar(g,c,t0,a,d,name+' • Nose spar','moving')
    spar(g,c,.91,a,d,name+' • Aft spar','tail')
    b=Batch();frames=[a]+[s for s in g.ribs if a+.275<s<d-.275]+[d]
    for i,s in enumerate(frames):
        n=max(1,round(g.span(s,.8)*(.91-t0)/.485))
        rib(g,b,s,t0,.91,n,M.web,i in (0,len(frames)-1))
        rib(g,b,s,.91,.962,1,M.spar,True)
    g.finish(b,c,name+' • Ribs & end plates')
    b=Batch()
    rows=[]
    for s in np.linspace(a,d,64):
        p=g.point(s,.963);r=g.r(s,.963)
        rows.append([p+X*(min(.016,r*.36)*i)+g.N*(r*j) for i,j in [(-1,-.77),(-1,.77),(1,.77),(1,-.77)]])
    b.grid(rows,M.carbon,True,s=False,cap=True)
    for j in (-1,1):
        b.grid([[g.point(s,g.h+.118,j*k)+X*(i*.017) for i,k in [(-1,.87),(-1,.915),(1,.915),(1,.87)][::j]]
                for s in np.linspace(a,d,64)],M.foot,True,s=False,cap=True)
    g.finish(b,c,name+' • Bond rails & trailing closure')

def hinges(g,c):
    """Fixed and moving halves end just short of the painted hinge rebates."""
    fixed,moving=Batch(),Batch()
    stations=(11.155,12.40,13.69,15.51,16.33,18.95,21.37,22.89,23.64) if g.fin else (
              2.045,2.88,4.23,5.896,6.634,8.209,9.25,10.695,12.19,13.58,14.31)
    for s in stations:
        r=g.r(s,g.h);q=min(.102,.38*r)
        for side,b in [(-1,fixed),(1,moving)]:
            t=g.a if side<0 else g.h+.035
            root=g.point(s,t)
            axis=g.point(s,g.h)+X*side*(q*1.63+.021)
            u=unit(g.point(s+.08,g.h)-g.point(s-.08,g.h))
            for j in (-1,1):
                p=root+g.N*(j*.62*g.r(s,t))
                b.beam(p,axis,q*.56,q*.66,M.foot,hint=g.S)
                b.beam(p-g.N*j*q*.45,p+g.N*j*q*.45,q*1.41,q*.51,M.cast,hint=X)
                pin(b,p-X*side*q*.263,-side*X,q*.175,M.phos)
            lathe(b,axis,u,[(-.74*q,.49*q,P.trim),(-.67*q,.62*q,M.phos),(-.55*q,.63*q,M.foot),
                    (-.46*q,.743*q,P.trim),(.46*q,.743*q,M.foot),(.55*q,.63*q,M.phos),
                    (.67*q,.62*q,P.trim),(.74*q,.49*q,P.trim)],14)
            for j in (-1,1):
                pin(b,axis+u*j*q*.74,u*j,q*.32,P.nickel)
            # Narrow central clevis follows the hinge sweep at fixed clearance.
            e0=g.point(s,g.h)+X*side*(.018 if not g.fin else .007)
            b.grid([[o+g.N*q*j for o,j in [(axis,-.33),(axis,.33),(e0,.33),(e0,-.33)]] for axis,e0 in
                    [(axis+u*w*q,e0+u*w*q) for w in (-.31,.31)]],M.cast,True,s=False,rev=side<0,cap=True)
    g.finish(fixed,c,'Hinge forks & knuckles')
    g.finish(moving,c,'Hinge horns & pivot bearings')

def actuator(g,c,i,port=False):
    """Static servo, hydraulic block, local electric drive, gland, pins and flexible pigtails."""
    s=g.act[i];S,N=g.S,g.N;sign=-1 if port else 1
    electric=g.fin or i%2==0
    green=i in (1,2) if g.fin else port
    circuit=P.green if green else M.ochre
    kind='EBHA' if g.fin else 'EHA' if electric else 'Servo'
    b=Batch()
    delta=g.point(s,g.h).x-g.point(s,g.a).x
    # Packaging envelope contracts toward the tip.
    k=min(1.,delta/1.065,g.r(s,g.h)/.191)
    base=g.point(s,g.a)+X*(.12*k)
    L=delta-.305*k
    if L>1.10:base+=X*(L-1.10);L=1.10
    q=lambda x,y=0,z=0:base+X*(L*x)+S*(k*y)+N*(k*z)
    def turn(off,profile,n=18):
        lathe(b,off,X,[(x*L,r*k,m) for x,r,m in profile],n)
    def block(p,d,m,r=.006):
        b.box(p,(L*d[0],k*d[1],k*d[2]),m,r*k,Matrix((X,S,N)).transposed(),1)
    start=g.point(s,g.a)
    for w in (-1,1):
        p=start+N*(g.r(s,g.a)*w*.41)
        b.beam(p,q(.04),.068*k,.067*k,M.foot,.006*k,hint=S)
        pin(b,p+X*.032*k,X,.014*k,M.phos)
    turn(base,[(0,.046,P.trim),(.094,.047,M.cast),(.123,.091,M.phos),
        (.149,.092,P.trim),(.164,.084,P.al),(.618,.084,M.cast),
        (.632,.098,M.phos),(.661,.097,M.cast),(.689,.079,P.trim),
        (.716,.072,M.phos),(.736,.067,P.gasket),(.752,.053,P.nickel),
        (.907,.053,M.phos),(.929,.058,P.trim),(.965,.046,P.trim)],24)
    for x in (.189,.594):b.ring(q(x),X,.084*k,.006*k,P.trim,18,5)
    for x in (0,1):
        p=q(x)
        lathe(b,p,S,[(z*k,r*k,m) for z,r,m in [
             (-.093,.037,M.phos),(-.084,.049,M.foot),(-.045,.049,P.trim),(-.041,.07,M.cast),
             (.041,.07,P.trim),(.045,.049,M.foot),(.084,.049,M.phos),(.093,.037,P.trim)]],18)
        for w in (-1,1):pin(b,p+S*(.093*k*w),S*w,.022*k)
    # Fork halves follow the swept rebates. Each ends before the relevant
    # shell wall to retain the narrow visible panel break in the static model.
    for j in (-1,1):
        for half in (-1,1):
            rows=[]
            for w in (-.014,.014):
                offset=(j*.068+w)*k
                edge=g.point(s+offset,g.h)+X*half*(.007 if g.fin else .017)
                spar=g.point(s+offset,g.h+.035)
                a,other=(q(1)+S*offset,edge) if half<0 else (edge,spar)
                rows.append([o+N*k*t for o,t in [(a,-.031),(a,.031),(other,.043),(other,-.043)]])
            b.grid(rows,M.foot,True,s=False,cap=True)
        n=g.point(s+j*.068*k,g.h+.035)
        for side in (-1,1):
            p=n+N*(.54*side*g.r(s,g.h+.035))
            b.beam(edge+X*.023,p,.032*k,.045*k,M.foot,.003*k,hint=S)
            pin(b,p-X*.018*k,-X,.011*k,M.phos)
    block(q(.396,.097),(.383,.12,.143),M.cast)
    block(q(.404,.130,.073),(.311,.127,.013),P.trim,.003)
    for x in (.277,.527):
        for y in (.082,.176):pin(b,q(x,y,.081),N,.006*k)
    for y,z in [(-.058,.064),(.058,.064),(-.058,-.064),(.058,-.064)]:
        b.cylinder(q(.123,y,z),q(.665,y,z),.005*k,P.nickel,8)
        pin(b,q(.664,y,z),X,.009*k,M.phos)
    # Parallel accumulator and manifold.
    turn(q(0,-.122),[(.212,.023,M.phos),(.23,.042,M.cast),(.274,.05,P.trim),
          (.489,.05,P.al),(.514,.046,M.cast),(.54,.022,M.phos),(.557,.017,M.phos)])
    for x in (.26,.474):
        block(q(x,-.098,-.035),(.028,.102,.049),M.cast)
        b.ring(q(x,-.122),X,.049*k,.004*k,M.phos,14,5)
    if electric:
        turn(q(0,.214,-.017),[(.194,.024,P.trim),(.225,.053,M.cast),(.246,.066,M.blue),
             (.268,.066,P.trim),(.602,.063,P.al),(.623,.068,M.cast),(.663,.058,P.trim),
             (.694,.029,P.gasket)],18)
        for y,z in circle(12):
            b.cylinder(q(.28,.214+.063*y,-.017+.063*z),q(.594,.214+.063*y,-.017+.063*z),.0035*k,P.al,6)
        block(q(.403,-.189,-.001),(.476,.105,.118),M.carbon,.012)
        for a in range(7):
            block(q(.403,-.228+.013*a,.063),(.428,.006,.014),P.trim,0)
        line(b,[q(.672,.217,.01),q(.741,.211,.075),q(.78,.059,.11),q(.752,-.164,.106),
                q(.698,-.185,.041),q(.636,-.188,.02)],k*.014,P.gasket)
    else:
        for x in (.275,.501):
            p=q(x,.151,-.015)
            b.cylinder(p,p+S*.061*k,.041*k,P.trim,14)
            b.cylinder(p+S*.061*k,p+S*.093*k,.031*k,M.phos,12)
            pin(b,p+S*.093*k,S,.017*k)
    # Plate is on the physical face. Flip artwork before reflecting the port assembly.
    plate(b,2 if g.fin else 0 if electric else 1,q(.401,.13,.0804),X*(.183*L),S*(.091*k*sign))
    # Bosses and hard lines to the charged accumulator.
    for j in (-1,1):
        a,bx=.358+j*.088,.387+j*.119
        o=q(a,-.117,.045)
        b.cylinder(o-N*.01*k,o+N*.023*k,.014*k,M.phos,8)
        b.cylinder(o+N*.019*k,o+N*.025*k,.016*k,M.blue,6)
        o=q(bx,.086,.079)
        b.cylinder(o,o+N*.022*k,.014*k,M.phos,6)
        pts=[q(a,-.117,.067),q(a,-.119,.095),q(a,-.063,.118),
             q(bx,.047,.118),q(bx,.086,.10)]
        line(b,pts,k*.007,P.al)
        ferrule(b,q(a,-.036,.118),S,.007*k,M.blue if j>0 else M.phos)
    # Bolted gland, witness paint and feed connectors.
    for y,z in circle(12):
        pin(b,q(.664,.087*y,.087*z),X,.0061*k,M.phos)
    for x in (.184,.588):
        b.cylinder(q(x),q(x+.009),.086*k,P.trim,24)
        block(q(x+.008,.022,.084),(.035,.008,.003),M.orange,.0006)
    if electric:
        for x in (.255,.54):
            block(q(x,-.202,.072),(.035,.115,.008),M.cast,.002)
            for y in (-.242,-.161):pin(b,q(x,y,.077),N,.006*k,M.phos)
        for x,m in [(.69,M.blue),(.707,M.phos)]:
            b.cylinder(q(x,.215,.008),q(x+.023,.215,.008),.024*k,m,10)
    for j in (-1,1):
        b.ring(q(1,.092*j),S,.033*k,.004*k,M.phos,16,5)
    # External supplies to the block end in the rear spar raceway.
    for j,m in enumerate([M.jacket] if kind=='EHA' else [M.orange,P.gasket]):
        offset=.073*j-.165
        p=start+N*(g.r(s,g.a)*(-.64+.18*j))+X*.052
        line(b,[p,p+S*(offset*k)+X*.101*k,q(.10,offset,-.104),q(.194,offset,-.074),
                q(.267,offset,-.023)],.013*k,m)
        block(q(.27,offset,-.023),(.056,.05,.058),M.cast)
        b.cylinder(q(.227,offset,-.023),q(.254,offset,-.023),.02*k,M.blue,8)
        ferrule(b,p+S*(offset*k)+X*.089*k,S,.015*k,circuit if j==0 else P.trim)
    name=('Lower' if i<2 else 'Upper')+' rudder' if g.fin else ('Inner' if i<2 else 'Outer')+' elevator'
    side='Port' if port else g.name
    ob=b.finish(f'{side} • {name} {kind} {i+1}',c)
    if port:ob.scale.y=-1
    ob['Circuit']=(('Green' if green else 'Yellow') if kind!='EHA' else '')+(
        (' / '+['E3','E1','E2','E1'][i]) if g.fin else (('E1' if (i==0)==port else 'E2') if electric else ''))

def feeds(g,c,port=False):
    b=Batch()
    colour=P.green if port else M.ochre
    for i,ma in enumerate([P.al,P.al,M.jacket,P.gasket] if not g.fin else [P.al,P.al,M.jacket,P.gasket,P.al,P.al]):
        d=-.64+i*.18
        loc=lambda s:g.point(s,g.a,d)+X*.052
        start=g.start+.045;end=g.act[-1]+.125
        b.tube([loc(s) for s in np.linspace(start,end,88)],.013 if i<2 else .009,ma,8)
        for j,s in enumerate(np.arange(start+.08,end-.03,.746)):
            axis=unit(loc(s+.01)-loc(s-.01))
            m=colour if i==0 else P.green if i==4 else M.blue if i==1 else M.phos if i==5 else M.orange
            ferrule(b,loc(s),axis,.012 if i<2 else .009,m)
            if j%2==0:
                b.cylinder(loc(s)-axis*.085,loc(s)-axis*.044,.0148 if i<2 else .0104,m,8)
    ob=b.finish(('Port' if port else g.name)+' • Control lines & couplings',c)
    if port:ob.scale.y=-1

def wetbox(g,c):
    # Sealed end ribs and spars form the other four walls of each tank.
    # Lift off the upper covers to see the baffled cells in plan.
    for a,d,name in [(.735,4.50,'Trim tank'),(4.50,5.34,'Vent surge bay')]:
        for side in (-1,1):
            b=Batch()
            b.grid([[g.point(s,t,side*.924) for t in np.linspace(g.f,g.a,33)]
                    for s in np.linspace(a,d,ceil((d-a)/.10)+1)],M.fuel,rev=side<0)
            for t in (g.f+.012,g.a-.012):
                b.tube([g.point(s,t,side*.897) for s in np.linspace(a,d,32)],.010,M.wet,7)
            for s in (a+.044,d-.044):
                b.tube([g.point(s,t,side*.894) for t in np.linspace(g.f,g.a,26)],.009,M.wet,7)
            g.finish(b,c,name+(' • Upper cover' if side>0 else ' • Lower cover'))
    b=Batch()
    # Fuel transfer, vent and quantity sensing. The pipes pass through the baffle eyes.
    for i,t in enumerate((.299,.471)):
        r=.051 if not i else .038
        p=lambda y:g.point(y,t,-.16 if not i else .216)
        b.tube([p(s) for s in np.linspace(.746,4.47,44)],r,P.al,18)
        for j,s in enumerate((.888,1.43,1.972,2.48,3.012,3.56,4.11,4.396)):
            q=p(s);w=unit(p(s+.01)-p(s-.01))
            ferrule(b,q,w,r,M.blue if j%3==0 else M.foot)
            if j<7:
                a=g.point(s,t,-.83)
                b.beam(a,q,.033,.031,M.foot,hint=X)
                b.box(a,(.14,.087,.019),M.baffle,.003,seg=1)
                for k in (-1,1):pin(b,a+X*.047*k+Z*.009,Z,.008)
    for s,t in [(1.543,.387),(2.583,.225),(3.677,.534),(4.257,.346)]:
        p=g.point(s,t,-.821);q=g.point(s,t,.798)
        b.cylinder(p,q,.021,M.cast,14)
        for a in (.06,.16,.51,.84,.943):
            o=p.lerp(q,a)
            b.cylinder(o-Z*.012,o+Z*.012,.029,M.phos if a==.51 else P.nickel,12)
        for o,d in [(p,1),(q,-1)]:
            b.cylinder(o,o+Z*.037*d,.056,M.foot,12)
            for x,y in circle(4):pin(b,o+Z*.037*d+(X*x+Y*y)*.042,Z*d,.007)
        line(b,[q-Z*.018,q+X*.073-Z*.019,q+X*.08-Z*.076,
                q+X*.08-Z*.119,q-Z*.164],.006,M.jacket)
    # Transfer pump with wire grille, double mounting flange and flexible return.
    p=g.point(1.012,.382,-.615)
    lathe(b,p,Z,[(-.128,.104,M.phos),(-.115,.123,P.trim),(-.09,.129,M.cast),(-.069,.127,P.trim),
            (-.042,.118,M.cast),(.082,.117,M.cast),(.111,.084,P.trim),(.254,.083,P.al),
            (.261,.106,M.phos),(.279,.105,M.cast),(.301,.088,P.trim),(.321,.065,M.cast)],24)
    for x,y in circle(18):
        off=(X*x+Y*y)
        b.cylinder(p+off*.084+Z*.108,p+off*.084+Z*.247,.004,P.trim,6)
        pin(b,p+off*.095+Z*.279,Z,.008)
    for j in range(-4,5):
        h=sqrt(.061**2-(.012*j)**2)
        b.cylinder(p+X*h+Y*.012*j+Z*.323,p-X*h+Y*.012*j+Z*.323,.003,P.nickel,6)
    for t,d in [(.299,-.16),(.471,.216)]:
        o=g.point(1.012,t,d)
        line(b,[p+Z*(.036 if t<.35 else .228),p+X*(o.x-p.x)*.46+Z*(.036 if t<.35 else .228),
                o-X*(o.x-p.x)*.4,o],.031 if t<.35 else .025,P.al,.089)
    g.finish(b,c,'Transfer pipes, pump & quantity probes')
    b=Batch()
    # Hinged baffle doors, bonded seats and pale bonding jumpers.
    for s in g.ribs[1:7]:
        for t in (.213,.557):
            o=g.point(s,t,-.691)
            r=g.r(s,t);z=min(.053,r*.13)
            b.box(o+Y*.014,(.172,.019,z*1.94),M.wet,.006,seg=1)
            b.box(o+Y*.026,(.147,.013,z*1.76),M.cast,.005,seg=1)
            p=o+Y*.036+Z*z*.89
            b.cylinder(p-X*.088,p+X*.088,.009,P.nickel,8)
            for x in (-.059,0,.059):
                b.cylinder(p+X*(x-.013),p+X*(x+.013),.014,M.phos,10)
            for x in (-1,1):
                pin(b,o+Y*.034+X*.056*x,Y,.0075)
            line(b,[p-X*.061,p-X*.104+Y*.066,p-X*.135+Y*.041+Z*.034,
                    p-X*.155+Z*.031-Y*.024],.005,M.jacket,.022,False)
    g.finish(b,c,'Baffle doors, bonding jumpers & seals')

def surge(g,c):
    b=Batch()
    # Starboard 344AB, underside. AC 5-4-6 locates these two items in XY.
    def at(x,y):
        a,b,_,_=horizontal(y)
        return g.point(y,(x-a)/(b-a),-.858)
    for x,y,i in [(62.75,5.19,6),(63.97,4.64,7)]:
        p=at(x,y)
        lathe(b,p,Z,[(-.009,.105,M.foot),(.01,.109,P.trim),(.025,.092,M.phos),
              (.045,.086,M.cast),(.122,.085,P.trim),(.139,.063,P.nickel),(.151,.05,P.trim)],22)
        for a,d in circle(12):pin(b,p+Z*.011+(X*a+Y*d)*.095,Z,.008)
        for j in range(-3,4):
            h=sqrt(.046**2-(.011*j)**2)
            b.cylinder(p+Z*.152+X*h+Y*.011*j,p+Z*.152-X*h+Y*.011*j,.003,M.phos,7)
        o=p+X*(.227 if i==6 else -.229)+Z*.042+Y*(-.099 if i==6 else .113)
        b.beam(o-Z*.012,o-Z*.064,.029,.03,M.foot)
        for j in (-1,1):
            o2=o+X*j*.071
            b.box(o2-Z*.032,(.032,.073,.014),M.foot,.002,seg=1)
        b.box(o,(.182,.096,.018),M.cast,.003,seg=1)
        plate(b,i,o+Z*.01,X*.168,Y*.084)
    p=at(63.97,4.64)+Z*.071
    line(b,[p,p-X*.19,p-X*.32+Z*.126,at(63.29,5.10)+Z*.265,
            at(62.75,5.19)+Z*.254,at(62.75,5.19)+Z*.131],.027,P.al,.087)
    for i,q in enumerate([p-X*.143,at(63.29,5.10)+Z*.265,at(62.75,5.19)+Z*.206]):
        if i!=1:ferrule(b,q,X if i==0 else Z,.027,M.blue)
        else:
            a=at(63.29,5.10)
            b.beam(a,q,.033,.031,M.foot,hint=X)
            b.box(a,(.126,.074,.022),M.baffle,.003,seg=1)
            for j in (-1,1):pin(b,a+X*.043*j+Z*.011,Z,.007)
    g.finish(b,c,'344AB • Relief valve & flame arrestor')

def mirror(source,parent):
    col=collection(source.name.replace('Starboard','Port'),parent)
    for ob in source.objects:
        o=copy(ob,ob.name.replace('Starboard','Port'),col)
        o.scale.y=-1
    return col

def root_joints(g,c):
    # The fuselage centre box in auxiliary.py ends at 659.9 mm. Carry each
    # pair of matching root shoes in the closed half beyond 660 mm.
    b=Batch()
    for x,z in [(60.382,7.755),(61.501,7.762),(62.672,7.763),(63.518,7.766)]:
        for j in (-1,1):
            o=Vector((x,.710,z+j*(.311 if x<62 else .21)))
            b.box(o,(.182,.087,.136),M.foot,.014,seg=2)
            for k in (-1,1):
                q=o+X*k*.049-Y*.042
                pin(b,q,-Y,.010,P.nickel)
                p=o+X*k*.049+Z*j*.066
                pin(b,p,Z*j,.014,M.phos)
                d=o+Y*.076-X*.033*k-Z*j*.076
                b.beam(o+Y*.025,d,.036,.035,P.trim,hint=X)
    g.finish(b,c,'Root shoes & shear lugs')

def build():
    finishes()
    root=collection('Tailplane structure')
    for fin in (True,False):
        g=Foil(fin)
        parent=collection('Vertical stabiliser • Skeleton' if fin else 'Starboard • THS skeleton',root)
        c=collection(g.name+' • Structural box',parent);fixed(g,c)
        d=collection(g.name+' • Rudder structure' if fin else 'Starboard • Elevator structure',parent)
        for first in (True,False):movable(g,d,first)
        hinges(g,d)
        if not fin:
            other=collection('Port • THS skeleton',root)
            mirror(c,other);mirror(d,other)
            tank=collection('Starboard • Trim tank & surge bay',parent)
            root_joints(g,tank)
            wetbox(g,tank);mirror(tank,other);surge(g,tank)
        for port in ([False] if fin else [False,True]):
            h=collection(('Port' if port else g.name)+' • Flight controls',other if port else parent)
            for i in range(4):actuator(g,h,i,port)
            feeds(g,h,port)
