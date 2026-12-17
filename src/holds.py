"""Lower deck • A380 D-AIMK. All part coordinates and radii in metres."""
from studio import *
from section import surface,half,mix
from outlines import CARGO
from types import SimpleNamespace
import random,json

H=SimpleNamespace()
FLOOR=3.096
PITCH=2.156
FRONT=17.36
AFT=FRONT+PITCH*3
AISLE=.643

def finishes():
    if not hasattr(P,'al'):paint()
    def finish(k,c,*args,**kwargs):return mat('LD • '+k,c,*args,**kwargs)
    H.canvas=finish('Marine twill','141e36',.62,noise=(440,.33,.00067,.26),sheen=.27)
    H.blue=finish('Slate jersey','3b4960',.79,noise=(371,.44,.00052,.24),sheen=.22)
    H.fleece=finish('Night fleece','526580',.81,noise=(341,.37,.00071,.2),sheen=.32)
    H.ticking=finish('Cotton ticking','fffae9',.64,noise=(551,.24,.00042,.09),sheen=.25)
    H.linen=finish('Fog blue percale','ccd8dd',.61,noise=(550,.23,.00044,.15),sheen=.22)
    H.tape=finish('Woven restraints','a89d89',.55,noise=(510,.28,.00035,.29),sheen=.19)
    H.carpet=finish('Heather carpet','303949',.89,noise=(317,.65,.0021,.65),sheen=.12)
    H.coil=finish('Interphone moulding','89847b',.37)
    H.resin=finish('Flame retardant aramid','d0cfc4',.51,.02,noise=(273,.24,.00037,.13))
    H.ash=finish('Rub strips','919da1',.39,.52,noise=(86,.25,.00042,.20))
    H.step=finish('Non-slip','252a31',.81,noise=(291,.57,.0012,.34))
    H.silver=finish('Alclad, work hardened','b8c2c6',.345,.69,noise=(67,.11,.00049,.172))
    H.chrome=finish('Chrome','d4d7d8',.146,.92)
    H.mirror=finish('Silvered mirror','edeeee',.044,.99)
    H.lit=finish('Opaline white','fff1d9',.22,.11,emit=4.5)
    H.read=finish('Reading lamp','fff3df',.27,emit=12)
    H.blueled=finish('Call LED','5ebcfd',.2,emit=2)
    H.green=finish('Status','82fcaf',.2,emit=1.6)
    H.orange=finish('Rescue orange','ff4e10',.26,.12,coat=.45)
    H.belt=finish('Black lashing','35373a',.51,noise=(340,.36,.0006,.4))
    H.copper=finish('Ratchet','bc9253',.25,.78)
    H.cargo=[finish('Tarpaulin '+str(i),c,.44,.034,noise=(197,.19,.00084,.19),sheen=.074)
             for i,c in enumerate(('284870','898e8f','172f51','545f71'))]
    H.kraft=[finish('Kraft '+str(i),c,.63,noise=(153,.22,.0007,.2)) for i,c in enumerate(('bc905e','d5ae79','c6a381','b88f69','eee9df'))]
    H.ink=imgmat('LD • Printed placards',ASSET/'holds/placards.png',rough=.39)
    H.atlas=json.loads((ASSET/'holds/placards.json').read_text())

def label(b,key,p,w,h=None,right=(1,0,0),up=(0,0,1)):
    x,y,a,d=H.atlas[key]
    h=h or w*d/a
    c=Vector(p);u=Vector(right)*(w*.5);v=Vector(up)*(h*.5)
    b.poly([tuple(c-u-v),tuple(c+u-v),tuple(c+u+v),tuple(c-u+v)],H.ink,
           uv=[((x+i*a)/4096,1-(y+j*d)/2048) for i,j in [(0,1),(1,1),(1,0),(0,0)]])

def instance(b,key,name,col,p=(0,0,0),rot=0):
    if key not in H.cache:H.cache[key]=b.finish(name,col)
    else:return copy(H.cache[key],name,col,p,(0,0,rot))
    ob=H.cache[key];ob.location=p;ob.rotation_euler.z=rot
    return ob

def roundrect(w,h,r,n=7,cx=0,cz=0):
    return [(cx+a*(w*.5-r)+r*cos(t),cz+b*(h*.5-r)+r*sin(t))
            for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in [(i+k/n)*pi/2 for k in range(n+1)]]

def plaque(b,x,y,z,w,h,r,dep,ma):
    pts=roundrect(w,h,r,5,x,z)
    b.grid([[(u,v,t) for u,t in pts] for v in (y+dep,y)],ma,closed=True,cap=True)
def screw(b,p,axis=(0,-1,0),r=.0045):
    q=Vector(p);n=Vector(axis)
    b.cylinder(q,q+n*.0017,r,P.nickel,8,r*.85)
    b.cylinder(q+n*.0017,q+n*.00191,r*.43,P.ink,6)
def lamp(b,p,axis,r,ma):
    q=Vector(p);n=Vector(axis)
    for t,dt,s,m in [(0,.006,1,P.trim),(.006,.004,.89,P.nickel),(.010,.003,.76,ma)]:
        b.cylinder(q+n*t,q+n*(t+dt),r*s,m,24,r*s*.96)

# Berth units use X along the mattress, positive Y into the recess.
def pod(upper):
    b=Batch()
    # Coaming with formed edge return and a rounded rectangular cutout.
    def lip(w,h,r,y):
        return [(x,y,z) for x,z in roundrect(w,h,r,8,.077,.466)]
    # Match the aperture corners without folded quads on the straight edges.
    outer=[]
    for i,(a,c) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for j in range(9):
            u=(i+j/8)*pi/2
            outer.append((a*1.076+.0004*cos(u),0,.45+c*.447+.0004*sin(u)))
    rim=[outer,lip(1.714,.739,.084,0),lip(1.704,.729,.079,.002),lip(1.696,.721,.075,.007),
         lip(1.694,.719,.074,.014),lip(1.694,.719,.074,.027),lip(1.701,.726,.078,.032)]
    b.grid(rim,P.liner,closed=True,rev=True)
    b.grid([[(x,.032,z) for x,y,z in outer],rim[-1]],P.wall,closed=True,rev=False)
    b.grid([outer,[(x,.032,z) for x,y,z in outer]],P.wall,closed=True,s=False)
    b.box((0,.439,.017),(2.15,.82,.034),P.wall,.007)
    if not upper:b.box((0,.444,.883),(2.15,.826,.034),P.liner,.008)
    b.box((0,.842,.45),(2.15,.028,.84),P.wall,.007)
    for s in (-1,1):
        b.box((1.063*s,.436,.45),(.026,.805,.84),P.liner,.009)
        b.box((.792*s,.438,.046),(.287,.728,.024),P.sill,.01)
    plaque(b,-.421,.815,.508,.577,.482,.056,.013,P.sill)
    plaque(b,-.421,.811,.508,.569,.475,.052,.006,P.liner)
    for x in (-.491,-.351):
        for z in (.48,.557):screw(b,(x,.81,z))
    label(b,'vent',(-.421,.810,.556),.117)
    # Padded wall pocket, seams and a folded safety card.
    plaque(b,.337,.811,.326,.454,.263,.02,.018,H.canvas)
    b.box((.345,.794,.428),(.225,.011,.118),P.yellow,.003)
    label(b,'crew',(.345,.788,.464),.175)
    b.grid([[(.337+.224*q,.809-.041*(1-q*q)*t,.197+t*.209-.012*(1-q*q)*t)
              for q in np.linspace(-1,1,18)] for t in (0,.4,.85,1)],H.blue)
    b.tube([(.337+.224*q,.809-.041*(1-q*q),.406-.012*(1-q*q)) for q in np.linspace(-1,1,18)],.005,H.canvas)
    # Return grille running the length of the ceiling cove.
    b.box((0,.753,.815),(2.061,.144,.082),P.wall,.026)
    b.box((0,.679,.811),(1.942,.009,.023),P.dark,.003)
    for x in np.linspace(-.97,.97,45):b.box((x,.673,.811),(.004,.006,.025),P.wall)
    b.box((0,.079,.855),(2.008,.05,.024),P.trim,.006)
    b.box((0,.077,.843),(1.983,.012,.004),P.gasket)
    # Flexible-neck lamp, air diffuser and call station.
    b.cylinder((-.724,.56,.866),(-.724,.56,.851),.059,P.sill,28)
    b.cylinder((-.724,.56,.85),(-.724,.56,.839),.042,P.gasket,24)
    b.ball((-.724,.56,.846),(.034,.034,.035),P.nickel,20,10)
    lamp(b,(-.719,.553,.82),(.23,-.27,-.935),.022,P.dark)
    b.cylinder((-1.052,.273,.617),(-1.021,.273,.617),.046,P.sill,22)
    arm=[(-1.022+.136*sin(t*pi/2),.273+.028*t,.617+.066*sin(t*pi)-.051*t) for t in np.linspace(0,1,13)]
    b.tube(arm,.011,P.trim,10)
    q=Vector(arm[-1]);n=unit((.46,.1,-.87))
    b.cylinder(q-n*.018,q+n*.038,.024,P.nickel,22,.036)
    lamp(b,q+n*.038,n,.036,H.read)
    plaque(b,-.847,.805,.439,.233,.123,.02,.024,P.ink)
    label(b,'light',(-.847,.804,.476),.19)
    for i in range(4):
        x=-.925+i*.052
        b.cylinder((x,.804,.422),(x,.795,.422),.019,H.coil,18)
        b.cylinder((x,.794,.422),(x,.793,.422),.006,[P.liner,P.liner,H.blueled,H.green][i],12)
    # Embedded number plate carrier and placard.
    label(b,'belt',(-.651,-.001,.861),.212,.049)
    # Personal flashlight in retaining clips with hanging loop.
    x=-.828
    b.box((x,-.011,.715),(.05,.024,.141),H.coil,.006)
    b.cylinder((x,-.037,.634),(x,-.037,.781),.021,H.orange,20,.024)
    for z in (.665,.755):b.cylinder((x,-.037,z),(x,-.037,z+.008),.024,H.copper,18)
    b.cylinder((x,-.037,.781),(x,-.037,.809),.029,P.gasket,22)
    b.cylinder((x,-.037,.809),(x,-.037,.812),.022,P.nickel,18)
    b.box((x,-.06,.737),(.012,.008,.028),P.nickel,.003)
    b.tube([(x+.014*sin(t)*(1-.68*cos(t)),-.04-.008*sin(t),.559+.076*cos(t)) for t in np.linspace(0,2*pi,32,endpoint=False)],.003,H.belt,6,True)
    # Elliptical speaker and diagonal slots.
    b.ball((-.958,.0004,.726),(.052,.006,.078),P.sill,22,10)
    for j in range(-4,5):
        d=.014*j;w=.041*sqrt(1-(j/4.7)**2)
        b.cylinder((-.958-w,-.006,.726+d-w*.64),(-.958+w,-.006,.726+d+w*.64),.004,P.ink,8)
    return b

def bedding(b,i):
    # Sewn superelliptical cushions, different profile on either face.
    def pillow(x,y,z,w,d,h,angle,ma):
        c,s=cos(angle),sin(angle)
        def edge(u,v,t):
            f=max(0,(1-u**4)*(1-v**4))
            X=u*w*.5*(1-.09*v**8);Y=v*d*.5*(1-.12*u**8)
            wrinkle=.006*(sin(u*24+i)+.5*sin(37*v+12*u))*(1-f)
            return (x+X*c-Y*s,y+X*s+Y*c,z+wrinkle+t*h*(.012+.488*f**.52))
        for t in (-1,1):b.grid([[edge(u,v,t) for u in np.linspace(-1,1,27)] for v in np.linspace(-1,1,23)],ma,rev=t<0)
        edges=[]
        for j in range(4):
            for q in np.linspace(-1,1,25,endpoint=False):edges.append(edge(*[(q,-1),(1,q),(-q,1),(-1,-q)][j],0))
        b.tube(edges,.003,H.ticking,6,True)
    b.box((0,.432,.098),(2.054,.746,.115),H.blue,.046,seg=4)
    for height in (.069,.126):
        b.tube([(x,y,height) for x,y in roundrect(2.045,.745,.062,8,0,.432)],.003,H.fleece,6,True)
    pillow(-.733,.442,.222,.483,.58,.134,(-1)**i*.063,H.ticking)
    # Rippled covering with a turned-over hem, longitudinal quilting and piping.
    def blanket(u,v):
        x=-.452+1.393*u+.042*sin(4*v+i)*(1-u)**6+.008*sin(12*v+i)
        y=.441+.306*v+.016*sin(x*9+i+v)
        z=.184+.05*(1-v**4)+.011*sin(9*x+2*v+i)*sin(v*5+2*x)+.007*cos(14*v+3*x+i)
        z+=.018*exp(-((u-.04)/.065)**2)+.004*sin(40*u+5*v)*abs(v)**3
        z+=.009*cos(23*v+3*x)*sin(pi*u)-.015*exp(-((x-.125)/.048)**2)
        return x,y,z
    u0=np.linspace(0,1,53);v0=np.linspace(-1,1,33)
    b.grid([[blanket(u,v) for u in u0] for v in v0],H.linen if i%4==0 else H.ticking)
    boundary=([blanket(u,-1) for u in u0]+[blanket(1,v) for v in v0[1:]]+
              [blanket(u,1) for u in u0[-2::-1]]+[blanket(0,v) for v in v0[-2:0:-1]])
    def hem(t):
        result=[]
        for x,y,z in boundary:
            t1=sin(pi*t)
            xx=x+.008*t1*((x-.245)/.69)**5
            yy=y+.016*t1*((y-.441)/.31)**5
            result.append((xx,yy,.152+(z-.152)*t))
        return result
    b.grid([hem(t) for t in (0,.25,.5,.75,1)],H.linen,closed=True)
    b.tube(hem(.49),.0019,H.ticking,5,True)
    b.tube(boundary,.003,H.ticking,6,True)
    def fold(u,v):
        x,y,z=blanket(u,v)
        return x+.013*sin(5*v+i),y,z+.005+.022*sin(pi*u/.15)+.005*sin(v*15+u*5)
    b.grid([[fold(u,v) for u in np.linspace(.002,.15,12)] for v in v0],H.linen)
    b.tube([fold(.15,v) for v in v0],.004,H.ticking,6)
    # Belt passes over the bedding and through a two-piece buckle.
    section=[(.081,.085),(.088,.156),(.117,.187)]
    for v in np.linspace(-1,1,29):
        x,y,z=blanket(.414,v);section.append((y,z+.011))
    section.extend([(.771,.174),(.784,.084)])
    b.grid([[(.125+a,y,z) for a in (-.024,.024)] for y,z in section],H.tape)
    for a in (-.022,.022):b.tube([(.125+a,y,z) for y,z in section],.00145,H.belt,5)
    z=section[6][1]+.006
    b.box((.125,section[6][0],z),(.07,.091,.012),H.chrome,.005,(.13,0,0))
    b.box((.125,section[6][0],z+.007),(.057,.061,.012),P.trim,.004,(.13,0,0))
    label(b,'lift',(.125,section[6][0],z+.015),.044,.018,up=(0,1,.13))

def drape(b,i):
    # Header hooks run at constant pitch in fabric space, hem bows at the centre.
    width=[.315,.227,.28,.476,.39,.244,1.14,.28,.345,.57,.296,.363][i]
    def pleat(u,v):
        a=u*pi*22+.36*sin(4*v+3*u+i)+.11*sin(v*12+i)
        x=.983-u*width-.02*v**3+.035*sin(pi*v)*u**2
        y=.077-.022*sin(a)-.007*sin(2*a)-.032*v**2-.007*sin(6*u+i)*v
        z=.839-.713*v+.008*cos(a)*v**2-.011*sin(pi*u)*v
        return x,y,z
    b.grid([[pleat(u,v) for u in np.linspace(0,1,116)] for v in np.linspace(0,1,17)],H.canvas)
    for v in (.034,.972,1):
        b.tube([pleat(u,v) for u in np.linspace(0,1,116)],.0019,H.blue,5)
    for u in np.linspace(.02,.98,11):
        x,y,z=pleat(u,0);b.cylinder((x,y,z-.003),(x,.078,.851),.004,P.sill,6)
    x,y,z=pleat(1,.51)
    b.box((x-.015,y-.003,z),(.047,.006,.057),H.blue,.002)

def ladder(col):
    b=Batch()
    # Seven rises including the bridge to the main-deck sill.
    def stair(t):return 18.607+.108*t,5.15-(5.15-FLOOR)*t/7
    for j in range(7):
        x,z=stair(j)
        b.box((x,0,z-.021),(.167,.646,.034),P.al,.005)
        b.box((x,0,z-.006),(.147,.625,.012),H.step,.004)
        for k in range(7):b.box((x-.058+k*.019,0,z-.0005),(.0025,.606,.001),P.ink)
        b.box((x+.077,0,z-.003),(.011,.64,.005),P.subtle,.002)
        for s in (-1,1):
            b.box((x+.066,.27*s,z-.0006),(.009,.058,.001),P.yellow)
            screw(b,(x+.083,.292*s,z-.021),(1,0,0),.006)
    for s in (-1,1):
        a,bz=stair(0);c,d=stair(7)
        b.beam((a,.342*s,bz-.04),(c,.342*s,d+.027),.05,.112,P.wall,.008,(1,0,0))
        for j in range(7):
            x,z=stair(j)
            screw(b,(x,.368*s,z-.027),(0,s,0),.009)
        p=[(19.212,.353*s,3.456),(19.32,.353*s,3.49)]
        p+=[(19.32+.132*sin(t),.353*s,3.622-.132*cos(t)) for t in np.linspace(.08,1.92,12)]
        p.extend([(19.275,.353*s,4.172),(18.951,.353*s,5.113)])
        b.tube(p,.021,P.nickel,14)
        b.cylinder((18.951,.353*s,5.107),(18.951,.408*s,5.107),.023,P.nickel)
        b.cylinder((18.951,.407*s,5.107),(18.951,.414*s,5.107),.033,P.sill)
        b.box((18.934,s*.408,5.05),(.826,.013,.196),P.wall,.004)
        b.box((18.934,s*.397,4.966),(.822,.009,.023),P.trim)
    for x in (18.531,19.339):b.box((x,0,5.046),(.019,.797,.194),P.wall,.003)
    b.finish('CCRC • main deck companionway & tubular rails',col)

def sanitary(col,lights):
    b=Batch()
    # Forward-facing wet cell, sliding leaves recessed behind the portal.
    for s in (-1,1):
        b.box((16.868,.571*s,4.013),(1.004,.035,1.814),P.liner,.012)
        b.box((17.335,s*.464,4.014),(.044,.334,1.814),P.wall,.014)
        b.box((17.318,s*.362,4.013),(.025,.146,1.78),P.sill,.01)
        b.box((17.36,s*.304,4.01),(.012,.018,1.765),P.al,.005)
        b.box((17.346,s*.433,3.21),(.03,.241,.124),P.sill,.005)
        b.box((16.895,s*.549,3.176),(.9,.014,.128),P.sill)
    b.box((17.335,0,4.864),(.05,1.244,.113),P.liner,.012)
    b.box((17.321,0,3.108),(.098,.60,.023),P.al,.005)
    label(b,'lav',(17.361,0,4.866),.308,.061,(0,1,0))
    b.box((16.855,0,3.105),(.911,1.089,.015),H.step,.005)
    b.box((16.402,0,4.01),(.062,1.14,1.819),P.liner,.009)
    b.box((16.498,.157,3.365),(.127,.587,.505),P.wall,.028)
    def oval(rx,ry,z):
        return [(16.687+rx*c,.128+ry*s,z) for c,s in circle(48)]
    b.grid([oval(rx,ry,z) for rx,ry,z in [(.14,.125,3.116),(.148,.128,3.215),(.244,.182,3.376),(.268,.199,3.458),(.257,.197,3.48),(.209,.149,3.474),(.161,.122,3.361),(.069,.057,3.286)]],P.liner,True,cap=True)
    b.grid([oval(.243,.192,3.485),oval(.254,.199,3.496),oval(.259,.198,3.507),oval(.237,.186,3.521)],P.white2,True,cap=True)
    b.box((16.49,.128,3.538),(.079,.213,.03),P.sill,.008)
    lamp(b,(16.434,.131,3.901),(1,0,0),.048,P.ink)
    label(b,'flush',(16.448,.131,3.901),.054,.017,(0,1,0))
    label(b,'air',(16.435,.387,3.906),.088,.083,(0,1,0))
    label(b,'soap',(16.724,-.501,4.291),.066,.022,(-1,0,0))
    b.box((17.069,.519,4.158),(.115,.062,.197),P.sill,.013)
    b.box((17.069,.483,4.162),(.091,.022,.146),P.nickel,.007)
    b.box((17.069,.461,4.155),(.021,.022,.083),P.trim,.007)
    label(b,'latch2',(17.069,.47,4.213),.057,.017)
    for k in range(8):
        b.box((16.961,-.432,3.236+.014*k),(.009,.152,.006),P.sill,.002,seg=1)
    b.box((16.958,-.435,3.643),(.013,.161,.392),P.sill,.005)
    b.box((16.969,-.435,3.643),(.013,.153,.382),P.wall,.004)
    b.box((16.979,-.43,3.798),(.013,.11,.041),P.trim,.006)
    b.cylinder((16.991,-.48,3.795),(16.991,-.38,3.795),.007,P.nickel,12)
    label(b,'lock',(16.976,-.435,3.724),.127,.024,(0,1,0))
    b.box((16.446,.134,4.32),(.03,.491,.555),P.wall,.014)
    b.box((16.462,.134,4.32),(.007,.458,.516),H.mirror,.003)
    for s in (-1,1):
        b.box((16.464,.132+.252*s,4.32),(.026,.019,.517),H.lit,.009)
    b.box((16.729,-.443,3.511),(.452,.211,.79),P.wall,.035)
    b.box((16.729,-.431,3.914),(.509,.241,.044),H.ash,.02)
    b.ball((16.759,-.413,3.941),(.169,.081,.013),H.chrome,24,10)
    b.tube([(16.594,-.482,3.926),(16.594,-.482,4.022),(16.606,-.473,4.036),(16.666,-.423,4.039),(16.682,-.412,4.024)],.013,H.chrome,12)
    b.box((16.757,-.526,4.266),(.226,.046,.263),P.liner,.019)
    b.box((16.757,-.499,4.189),(.172,.015,.025),P.trim,.006)
    b.box((16.759,-.488,4.161),(.127,.01,.046),H.ticking,.003)
    b.tube([(16.613,.55,3.86),(16.613,.499,3.86),(16.633,.484,3.86),(16.953,.484,3.86),(16.965,.495,3.86),(16.965,.55,3.86)],.012,P.nickel,10)
    b.cylinder((16.864,.458,3.661),(17.006,.458,3.661),.068,H.ticking,25)
    b.box((16.935,.492,3.732),(.158,.114,.008),P.nickel,.003)
    b.box((16.935,.529,3.696),(.153,.03,.072),P.sill,.004)
    b.finish('CCRC • washroom, recessed sliding door & vanity',col)
    area('CCRC • vanity',(16.744,-.02,4.775),(16.835,.05,3.19),.37,3.2,lights,(1,.86,.72))

def crew(parent):
    col=collection('CCRC    Crew rest • 12 berths',parent)
    pods=collection('CCRC    Berth shells & personal service units',col)
    soft=collection('CCRC    Bedding & curtains',col)
    roof=collection('CCRC    Roof • remove for cutaway',col)
    lights=collection('CCRC    Night lighting',col)
    b=Batch();r=Batch()
    start=16.35
    length=AFT-start;mid=(start+AFT)*.5
    b.box((mid,0,FLOOR-.035),(length,3.063,.068),P.trim,.011)
    b.box((mid,0,FLOOR-.004),(length-.008,3.044,.008),H.carpet,.003)
    b.box((AFT+.02,0,4.02),(.04,3.056,1.852),P.wall,.012)
    b.box((AFT-.006,0,4.028),(.016,1.214,1.743),P.sill,.008)
    b.box((AFT-.019,0,4.03),(.017,1.196,1.72),P.liner,.008)
    label(b,'map',(AFT-.029,.009,4.402),.37,.218,(0,-1,0))
    label(b,'code',(AFT-.03,0,4.701),.237,None,(0,-1,0))
    for sy in (-1,1):
        for zz in (3.266,4.021,4.785):
            screw(b,(AFT-.028,.535*sy,zz),(-1,0,0),.006)
    for j in range(11):b.box((AFT-.029,0,3.338+j*.013),(.008,.44,.006),P.ink,.002,seg=1)
    for s in (-1,1):
        b.box((mid,1.517*s,4.014),(length,.031,1.825),P.wall,.009)
        b.box((mid,.624*s,3.129),(length,.027,.063),P.sill,.006)
        b.box((mid,.61*s,3.118),(length,.006,.009),P.cove)
        b.box((16.853,1.051*s,4.014),(1.006,.882,1.826),P.sill,.01)
        for j in range(3):
            z=3.426+.577*j
            b.box((16.848,.599*s,z),(.953,.023,.55),P.wall,.008)
            b.box((17.174,.578*s,z),(.089,.021,.047),P.trim,.008)
            b.box((17.174,.563*s,z),(.066,.015,.018),P.nickel,.006)
        for j in range(3):
            x=FRONT+PITCH*(j+.5)
            for k in range(2):
                i=(6 if s<0 else 0)+j*2+1-k
                p=(x,s*AISLE,FLOOR+.012+k*.90)
                rot=pi if s<0 else 0
                name='Berth %02d'% (i+1)
                key='pod'+str(k)
                instance(pod(k) if key not in H.cache else None,key,name+' • formed module',pods,p,rot)
                if k:r.box((x,s*(AISLE+.444),p[2]+.883),(2.15,.826,.034),P.liner,.008)
                linens=Batch();bedding(linens,i);drape(linens,i)
                label(linens,'bed'+str(i+1),(-.805,-.001,.861),.051,.045)
                if i==8:label(linens,'exit',(.074,-.001,.86),.144,.049)
                ob=linens.finish(name+' • linen & restraint',soft,p);ob.rotation_euler.z=rot
                if k==1:
                    area(name+' • reading pool',(x-.816*s,s*(AISLE+.312),p[2]+.462),
                         (x-.324*s,s*(AISLE+.43),p[2]+.19),.118,.83,lights,(.99,.911,.79))
            b.box((x,s*.64,4.007),(2.15,.011,.005),P.sill)
        for x in [FRONT,FRONT+PITCH,FRONT+2*PITCH]:
            b.box((x,s*.638,4.01),(.006,.009,1.804),P.sill)
    # Interphone on the post between pairs one and three.
    x=FRONT+PITCH-.064
    label(b,'cabin',(x,.641,3.888),.119,.024)
    b.box((x,.626,3.806),(.093,.037,.082),H.coil,.011)
    label(b,'inter',(x,.606,3.806),.078,.032)
    b.box((x,.617,3.626),(.058,.046,.233),H.coil,.012)
    b.box((x,.583,3.622),(.047,.036,.204),P.sill,.014)
    for z in (3.542,3.71):b.box((x,.566,z),(.054,.045,.053),H.coil,.017)
    lamp(b,(x,.56,3.675),(0,-1,0),.012,P.ink)
    b.tube([(x+.014*cos(pi*t)+.006*sin(135*pi*t),.592+.006*cos(135*pi*t),3.523-.221*sin(pi*t)) for t in np.linspace(0,1,600)],.0024,H.coil,6)
    b.finish('CCRC • carpeting, end returns, lockers & interphone',col)
    # Panelised ceiling trimmed around the clear main-deck opening.
    for x1,x2,y1,y2 in [(start,18.52,-1.534,1.534),(18.52,19.35,-1.534,-.416),
                         (18.52,19.35,.416,1.534),(19.35,AFT,-1.534,1.534)]:
        r.box(((x1+x2)/2,(y1+y2)/2,4.936),(x2-x1,y2-y1,.04),P.liner,.005)
    for s in (-1,1):
        r.box((mid,.577*s,4.913),(length,.12,.048),P.wall,.016)
        r.box((mid,.534*s,4.89),(length-.043,.034,.014),H.lit,.006)
    for j,x in enumerate((16.836,17.92,19.776,20.722,21.671,22.603,23.546)):
        r.cylinder((x,0,4.917),(x,0,4.897),.083,P.wall,32,.069)
        r.cylinder((x,0,4.896),(x,0,4.891),.054,P.ink,28)
        for dx in np.linspace(-.047,.047,9):
            r.box((x+dx,0,4.89),(.005,sqrt(.054**2-dx**2)*2,.009),P.wall)
        r.box((x+.273,0,4.915),(.003,1.051,.003),P.sill)
    r.box((20.58,-1.06,4.913),(.651,.71,.005),P.sill)
    r.box((20.58,-1.06,4.909),(.642,.702,.005),P.liner)
    label(r,'exit',(20.58,-1.06,4.906),.17,.042,up=(0,-1,0))
    r.finish('CCRC • lift-off ceiling, grilles and escape panel',roof)
    for j,x in enumerate((17.967,20.092,22.58)):
        area('CCRC • indirect '+str(j+1),(x,0,4.836),(x,0,3.18),.86,[5.2,8.0,6.6][j],lights,(1,.845,.651),.31)
    ladder(col);sanitary(col,lights)

# LD3. Origin is the inner edge of the base rail. The sloping outboard
# shoulder follows the lower fuselage, and reverses with the container.
def ld3(style):
    b=Batch()
    outline=[(.011,.028),(1.552,.028),(1.997,.706),(1.997,1.614),(.011,1.614)]
    b.box((.781,0,.017),(1.562,1.534,.034),H.ash,.008)
    for x in (.064,1.489):
        b.box((x,0,.039),(.089,1.525,.025),H.silver,.004)
    b.grid([[(x,y,z) for x,z in outline] for y in (.749,-.749)],H.silver,closed=True,s=False)
    for j,(x,z) in enumerate(outline):
        b.box((x,0,z),(.022,1.532,.023),P.nickel,.005)
    for x in (.001,2.006):
        for y in (-.475,0,.475):
            low=.063 if x<1 else .755
            b.box((x,y,(low+1.594)/2),(.009,.051,1.594-low),H.ash,.003,seg=1)
            for z in np.arange(low+.042,1.59,.138):
                b.cylinder((x,y,z),(x+(-.006 if x<1 else .006),y,z),.005,P.nickel,7)
    for x in (.495,1.01,1.52):
        b.box((x,0,1.617),(.049,1.514,.009),H.ash,.003,seg=1)
        for y in np.linspace(-.71,.71,12):b.cylinder((x,y,1.621),(x,y,1.623),.006,P.nickel,7)
    for k in range(2):
        label(b,'noload',(.298+1.482*k,-.516,1.615),.165,.046,up=(0,1,0))
    for s in (-1,1):
        for j,(x,z) in enumerate(outline):
            x1,z1=outline[j-1];y=.738*s
            # Recessed chevron gussets and double flanges.
            def cut(p,t):
                X,Z=p
                length=hypot(X-x,Z-z)
                return (x+t*(X-x)/length,.752*s,z+t*(Z-z)/length)
            prev=outline[j-1];nxt=outline[(j+1)%len(outline)]
            b.poly([(x,.752*s,z),cut(nxt,.088),cut(prev,.088)],H.ash,rev=s>0)
            for u in (prev,nxt):
                xx,yy,zz=cut(u,.05)
                b.cylinder((xx,yy,zz),(xx,.758*s,zz),.007,H.chrome,8)
            b.beam((x,y,z),(x1,y,z1),.027,.023,P.nickel,0,(0,1,0))
            b.beam((x,.754*s,z),(x1,.754*s,z1),.013,.018,P.trim,0,(0,1,0))
            for t in np.linspace(.035,.965,max(3,int(hypot(x1-x,z1-z)/.1))):
                px,pz=x+(x1-x)*t,z+(z1-z)*t
                b.cylinder((px,.763*s,pz),(px,.766*s,pz),.0053,P.nickel,7)
        b.poly([(x,.713*s,z) for x,z in outline],H.ash if s<0 else H.silver,rev=s>0)
        if s>0:
            for x in (.413,.881,1.293):
                b.box((x,.731,.828),(.04,.033,1.537),H.ash,.006,seg=1)
                for z in np.linspace(.11,1.562,12):b.cylinder((x,.745,z),(x,.752,z),.0052,P.nickel,8)
            for x in (.19,1.781):
                z=.145 if x<1 else .866
                b.box((x,.725,z),(.19,.012,.07),P.dark,.005,seg=1)
                b.cylinder((x-.093,.749,z),(x+.093,.749,z),.012,P.nickel,12)
            continue
        b.box((1.593,-.727,1.268),(.762,.026,.606),H.silver,.007)
        b.box((1.435,-.726,.692),(.25,.026,.527),H.silver,.007)
        b.box((.756,-.728,1.539),(1.462,.022,.126),H.silver,.006)
        for x in (.051,1.324):b.box((x,-.739,.757),(.047,.031,1.426),P.nickel,.005)
        # Fold lines radiating from attachment points at the edges of the sheet.
        def tarpaulin(u,v):
            f=.005*sin(21*u+7*v+style)*sin(11*v+4*u)+.003*cos(31*u-5*v)
            f+=.005*sin(48*u+11*v)*((2*v-1)**6)+.0024*sin(27*v)*((2*u-1)**6)
            return .073+1.229*u,-.732-f,.079+1.373*v
        b.grid([[tarpaulin(u,v) for u in np.linspace(0,1,33)] for v in np.linspace(0,1,30)],H.cargo[style])
        for z in (.092,1.43):
            b.box((.689,-.745,z),(1.249,.009,.031),H.belt,.003,seg=1)
        for j in range(4):
            x=.134+.368*j
            b.box((x,-.749,.759),(.046,.009,1.406),H.belt,.003,seg=1)
            for z in (.122,.359,1.417):
                b.box((x,-.756,z),(.061,.007,.084),H.ash,.003,seg=1)
                b.box((x,-.761,z),(.042,.005,.051),H.belt)
                b.cylinder((x-.029,-.764,z),(x+.029,-.764,z),.004,P.nickel,8)
            b.box((x,-.757,.269),(.036,.007,.095),H.canvas)
        for x1,x2 in ((.134,.502),(.87,1.238)):
            for a,c in ((x1,x2),(x2,x1)):
                b.beam((a,-.746,.425),(c,-.746,1.374),.032,.006,H.belt,0,(0,1,0))
        b.cylinder((.052,-.739,1.476),(1.322,-.739,1.476),.022,P.al,16)
        for x in np.linspace(1.397,1.943,6):
            for z in (.992,1.539):b.cylinder((x,-.74,z),(x,-.744,z),.0055,P.nickel,7)
        label(b,'data',(1.652,-.742,1.067),.213)
        label(b,'limit',(1.651,-.742,1.493),.32)
        label(b,'cargo',(.688,-.742,1.048),.284)
        b.box((1.716,-.728,.841),(.247,.025,.113),H.ash,.009)
        b.box((1.716,-.742,.844),(.199,.012,.084),P.dark,.005)
        b.cylinder((1.613,-.754,.85),(1.819,-.754,.85),.012,P.nickel,14)
    return b

def container(col,x,y,z,n,s):
    style=n%4;key='ULD'+str(style)
    p=(x,y,z);rot=s*pi/2
    serial='AKE %05d LH'%((18293+60391*n+21*n**2)%100000)
    instance(ld3(style) if key not in H.cache else None,key,serial+' • LD3',col,p,rot)
    b=Batch();lbl='id'+str(n);tag='tag'+str(n)
    label(b,lbl,(.684,-.741,1.544),.592,.102)
    label(b,lbl,(.651,.717,1.493),.372,.073,(-1,0,0))
    label(b,lbl,(.806,0,1.616),.462,.091,up=(0,1,0))
    label(b,lbl,(2,.228,1.433),.397,.076,(0,1,0))
    label(b,tag,(1.651,-.742,1.305),.333,.208)
    label(b,tag,(1.091,.716,1.17),.257,.16,(-1,0,0))
    ob=b.finish(serial+' • consignment ticket & stencil',col,p);ob.rotation_euler.z=rot

def pallet(col,x,z,n):
    b=Batch();rnd=random.Random(277+n)
    b.box((x,0,z+.022),(2.235,3.175,.044),H.silver,.012)
    for side in (-1,1):
        b.box((x+1.097*side,0,z+.033),(.038,3.173,.039),H.ash,.004)
        b.box((x,1.565*side,z+.033),(2.223,.044,.039),H.ash,.006)
        for y in np.linspace(-1.479,1.479,29):
            b.cylinder((x+1.097*side,y,z+.052),(x+1.097*side,y,z+.054),.013,P.ink,8)
    # Quarter-turn brick bond on alternate courses. Small packing tolerances
    # keep the edge chamfers and poly tape visible under the cargo net.
    for k in range(4):
        h=.356;zc=z+.052+(k+.5)*h
        nx,ny=(4,4) if (k+n)%2 else (3,5)
        dx=2.078/nx;dy=2.962/ny
        for i in range(nx):
            for j in range(ny):
                cx=x+dx*(i-(nx-1)/2);cy=dy*(j-(ny-1)/2)
                b.box((cx,cy,zc),(dx-.008,dy-.007,h-.006),rnd.choice(H.kraft),.009,seg=1)
                b.box((cx,cy,zc+h/2-.002),(.062,dy-.002,.004),H.tape)
                for s in (-1,1):
                    b.box((cx,cy+s*(dy/2-.003),zc+.117),(.062,.003,.121),H.tape)
                    if i==(nx-1 if s>0 else 0):
                        code=rnd.choice(['box','box','handling','fragile'])
                        label(b,code,(cx+s*(dx/2-.002),cy-.063*s,zc+.029),.207,right=(0,s,0))
                    if j==(ny-1 if s>0 else 0):
                        label(b,'handling',(cx-.102*s,cy+s*(dy/2-.001),zc-.047),.188,right=(-s,0,0))
                if k==3:label(b,'box',(cx+.136,cy-.106,zc+h/2-.001),.154,up=(0,1,0))
    # Two families of intersecting over-the-top mesh tapes.
    for along_x in (True,False):
        a,breadth=(1.039,1.483) if along_x else (1.483,1.039)
        runs=15 if along_x else 11
        for j,q in enumerate(np.linspace(-breadth+.045,breadth-.045,runs)):
            wide=j in (1,runs-2,runs//2)
            halfwidth=.022 if wide else .009
            offset=.01 if along_x else .004
            def pos(l,t,v=0):return (x+l,q+v,z+t) if along_x else (x+q+v,l,z+t)
            pts=[(-a-.063,.048),(-a-.023,.234),(-a-offset,1.455),(-a+.009,1.478+offset),(-a+.082,1.48+offset),
                 (a-.082,1.48+offset),(a-.009,1.478+offset),(a+offset,1.455),(a+.023,.234),(a+.063,.048)]
            b.grid([[pos(l,t,v) for v in (-halfwidth,halfwidth)] for l,t in pts],P.yellow if wide else H.belt)
            for s in (-1,1):
                b.ring(pos(s*(a+.061),.068),(1,0,0) if along_x else (0,1,0),.026,.005,H.copper,12,5)
                if wide:
                    b.box(pos(s*(a+.026),.443),(.041,.062,.105) if along_x else (.062,.041,.105),H.copper,.006,seg=1)
                    b.box(pos(s*(a+.048),.443),(.018,.029,.081) if along_x else (.029,.018,.081),P.trim,.004,seg=1)
        for s in (-1,1):
            for h in np.linspace(.191,1.38,6):
                b.box(pos(s*(a+.018),h,-q),(.005,breadth*2,.021) if along_x else (breadth*2,.005,.021),H.belt)
    b.box((x+1.075,.382,z+1.108),(.006,.393,.259),P.liner,.003)
    label(b,'tag'+str(n),(x+1.079,.382,z+1.108),.378,right=(0,1,0))
    b.finish('PMC %02d • strapped consolidation pallet'%n,col)

# Cargo tackle and lining. Each bay has its own trays, doors, removable
# headliner, port/starboard wall group and independently selectable loads.
BAYS=[('FWD',6.50,16.35,6,3.19),('T',31.7,41.4,6,3.22),('AFT',41.4,49.60,5,3.22),('BULK',49.60,52.4,3,3.29)]
def floor_z(j,x):
    if j==3:return 3.245+.172*(x-49.6)
    return BAYS[j][4]-.052
def edge(j,x):
    if j==1:return 1.229
    if j==3:return 1.184-.037*(x-49.6)
    if j==2:return 1.69-.443*max(0,(x-47.77)/1.83)
    return 1.644+.047*min(1,(x-6.50)/2)
def side(j,x,s):
    z=floor_z(j,x);y=edge(j,x)
    if j==1:return [(x,s*a,h) for a,h in [(y,z-.009),(1.24,z+.167),(1.273,3.918),(1.273,4.729),(1.18,4.94)]]
    if j==3:
        t=(x-49.6)/2.8
        shape=[(y,z-.009),(y+.116,z+.138),(1.893-.219*t,z+.615),(2.122-.16*t,4.701),(2.03-.16*t,4.94)]
    else:
        dy=.097*max(0,(x-48)/1.6)
        shape=[(y,z-.009),(y+.072,z+.151),(2.197-dy,3.938),(2.312-dy,4.663),(2.19-dy,4.94)]
    return [(x,s*a,h) for a,h in shape]
def cap(j,x):
    return side(j,x,-1)[::-1]+side(j,x,1)

def tray():
    b=Batch()
    b.box((0,0,-.041),(.381,.182,.021),P.trim)
    for s in (-1,1):
        b.box((0,.086*s,-.029),(.38,.022,.035),H.silver,.004,seg=1)
        b.box((0,.083*s,-.011),(.377,.016,.003),P.nickel)
        for x in (-.141,.141):
            b.cylinder((x,s*.086,-.01),(x,s*.086,-.008),.006,P.dark,7)
    for x in (-.096,.096):
        b.box((x,0,-.03),(.083,.136,.021),P.dark)
        b.cylinder((x,-.078,-.027),(x,.078,-.027),.011,P.ink,10)
        b.cylinder((x,-.064,-.027),(x,.064,-.027),.027,P.nickel,14)
        for s in (-1,1):
            b.cylinder((x,s*.055,-.027),(x,s*.061,-.027),.0273,P.trim,14)
    return b
def track(pitch):
    b=Batch();unit_tray=tray()
    for i in range(4):
        offset=(i-1.5)*pitch/4
        k=len(b.v)
        b.v.extend([(x+offset,y,z) for x,y,z in unit_tray.v])
        for f,m,s in zip(unit_tray.f,unit_tray.i,unit_tray.s):b.face(tuple(k+v for v in f),unit_tray.mats[m],s)
    return b
def transfer():
    b=Batch()
    b.box((0,0,-.037),(.761,.719,.029),H.ash,.008)
    for x in np.linspace(-.317,.317,5):
        for y in np.linspace(-.292,.292,5):
            b.cylinder((x,y,-.023),(x,y,-.014),.049,P.trim,12,.045)
            b.cylinder((x,y,-.014),(x,y,-.012),.034,P.dark,12)
            b.ball((x,y,-.025),(.025,.025,.025),P.nickel,12,6)
    for s in (-1,1):
        for x in np.linspace(-.364,.364,6):screw(b,(x,s*.344,-.022),(0,0,1),.006)
    return b
def drive():
    b=Batch()
    b.box((0,0,-.034),(.343,.228,.036),P.trim,.012)
    b.box((0,0,-.017),(.315,.18,.013),P.dark,.005)
    for x in (-.078,.078):
        b.cylinder((x,-.083,-.031),(x,.083,-.031),.031,H.step,18)
        for y in [-.062,-.031,0,.031,.062]:
            b.cylinder((x,y-.002,-.031),(x,y+.002,-.031),.0311,P.ink,16)
    for s in (-1,1):
        b.box((0,.104*s,-.012),(.148,.014,.009),P.yellow,.003,seg=1)
        for x in (-.139,.139):screw(b,(x,.101*s,-.016),(0,0,1),.007)
    return b

def hazard(b,x,y,z,w):
    b.box((x,y,z),(w,.07,.002),P.ink)
    for t in np.arange(-w/2+.022,w/2-.078,.127):
        b.poly([(x+t+u,y+v,z+.0015) for u,v in [(0,-.035),(.058,-.035),(.1,.035),(.042,.035)]],P.yellow)
def tackle(j,col):
    name,a,c,n,z=BAYS[j];pitch=(c-a)/n
    b=Batch()
    for i in range(n):
        x=a+(i+.5)*pitch
        turn=(j==0 and i in (2,3)) or (j==2 and i in (3,4))
        if turn:
            for d in (-1,1):
                for slot in range(4 if x<48.65 else 3):
                    count=4 if x<48.65 else 3
                    instance(transfer() if 'transfer' not in H.cache else None,'transfer',name+' • swivel ball deck',col,(x+d*.392,(slot-(count-1)*.5)*.732,z))
            for s in (-1,1):
                y=s*(1.526 if x<48.65 else 1.15)
                hazard(b,x,y,z-.039,pitch-.025)
                if s==1:
                    for dx in (-.6,-.23,.23,.6):
                        b.box((x+dx,y-.016,z-.021),(.094,.112,.058),H.ash,.005,seg=1)
                        b.cylinder((x+dx-.034,y-.033,z-.009),(x+dx+.034,y-.033,z-.009),.021,P.nickel,10)
        else:
            for s in (-1,1):
                lanes=[.298,.834] if j==1 else [.274,.782,1.316]
                for y in lanes:
                    key='tray'+str(j)
                    instance(track(pitch) if key not in H.cache else None,key,name+' • roller channel',col,(x,s*y,z))
                instance(drive() if 'pdu' not in H.cache else None,'pdu',name+' • power drive',col,(x+.326,s*.544,z-.0002))
                y=1.114 if j==1 else 1.639
                b.box((x,s*y,z-.024),(pitch-.008,.075,.054),H.ash,.006,seg=1)
                for dx in (-.591,0,.591):
                    b.box((x+dx,s*y,z+.012),(.151,.073,.043),P.trim,.009,seg=1)
                    b.cylinder((x+dx,s*y,z+.022),(x+dx,s*y,z+.052),.027,P.nickel,12)
                    b.cylinder((x+dx,s*y,z+.052),(x+dx,s*y,z+.054),.013,P.ink,10)
                if j==0:b.box((x,s*.018,z-.024),(pitch-.019,.026,.06),P.trim)
        if i and not turn and j!=2:
            for s in (-1,1):
                y=s*(.307 if j==1 else .672);p=x-pitch/2
                b.box((p,y,z+.009),(.066,.156,.114),H.ash,.008,seg=1)
                b.box((p,y,z+.062),(.074,.141,.029),P.yellow,.005,seg=1)
                b.cylinder((p,y-.082,z+.023),(p,y+.082,z+.023),.012,P.trim,10)
    b.finish(name+' • sill locks, latches & guide rails',col)

def internal_door(j,col):
    if j==3:
        import hatch
        return hatch.gear(col,H)
    x,_,w,_=CARGO[{0:0,2:1}[j]]
    w-=.073 if j==3 else .294
    b=Batch()
    # Hinged access panel follows the same stepped stations as the side lining.
    def sample(u,k):
        xx=x+u*w*.5
        a=np.array(side(j,xx,1))
        m=min(3,int(k));f=k-m
        pt=a[m]*(1-f)+a[m+1]*f
        if j in (0,2):
            # Flush with the compound curvature on the inside of the leaf.
            pt[2]+=.086*max(0.,1.-k)
            pt[1]=half(xx,pt[2])-.18
        return pt
    for u in (-1,1):
        b.tube([sample(u,t)+(0,-.01,0) for t in range(5)],.018,P.gasket,9)
        b.tube([sample(u,t)+(u*.045,-.01,0) for t in range(5)],.015,H.ash,9)
    for t in (.05,3.88):
        b.tube([sample(u,t)+(0,-.015,0) for u in np.linspace(-1,1,25)],.022,P.trim,9)
    for u in np.linspace(-.87,.87,8 if j<3 else 3):
        q=sample(u,.39)
        b.box(q+(0,-.022,0),(.103,.057,.118),P.trim,.009,seg=1)
        b.box(q+(0,-.052,.008),(.076,.03,.044),H.copper,.005,seg=1)
        b.cylinder(q+(-.042,-.067,.01),q+(.042,-.067,.01),.011,P.nickel,10)
        q=sample(u,3.719)
        b.cylinder(q+(-.066,-.013,0),q+(.066,-.013,0),.026,P.nickel,12)
    if j!=3:
        q=sample(-.78,2.54)
        b.box(q+(0,-.034,0),(.294,.089,.354),P.trim,.021)
        label(b,'ctrl',q+(0,-.081,.031),.262,.222)
        b.cylinder(q+(0,-.08,.031),q+(0,-.131,.031),.032,P.gasket,16)
        b.ball(q+(0,-.139,.031),(.031,.024,.031),P.ink)
        for k,m in enumerate((H.green,P.yellow,P.red)):
            lamp(b,q+((k-1)*.084,-.082,-.113),(0,-1,0),.019,m)
        for s in (-1,1):
            q=sample(.647*s,2.658)
            b.tube([q+v for v in [(-.141,0,0),(-.141,-.056,0),(-.132,-.068,0),(.132,-.068,0),(.141,-.056,0),(.141,0,0)]],.013,P.nickel,10)
        q=sample(0,2.39)
        b.box(q+(0,-.024,0),(.443,.036,.122),P.ink,.01)
        label(b,'caution',q+(0,-.043,0),.423,.105)
    if j!=3:
        for i in range(2):
            q=sample(-.372+i*.744,1.66)
            b.box(q+(0,-.013,0),(.356,.043,.088),H.ash,.008)
            label(b,'warning',q+(0,-.036,0),.329,.056)
    ob=b.finish(BAYS[j][0]+' • inner cargo door fittings',col)
    ob['leaf_id']='C'+str({0:1,2:2,3:3}[j])

def threshold(j,wall,col):
    # The loads pass out through true openings in the starboard liner. Cut
    # the ribs and the impact bars with the vinyl so no trim crosses the gap.
    import bmesh
    i=0 if j==0 else 1
    x,z,w,h=CARGO[i]
    k=w/2-.078
    bm=bmesh.new();bm.from_mesh(wall.data)
    for d in (-1,1):
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(x+d*k,0,0),plane_no=(d,0,0),dist=1.e-6)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if abs(f.calc_center_median().x-x)<k-.00001],context='FACES')
    bm.to_mesh(wall.data);bm.free();wall.data.update()
    name=BAYS[j][0];level=BAYS[j][-1]
    def relief(f):return .123*max(0.,f-48.5)
    b=Batch()
    for d in (-1,1):
        xx=x+d*k
        def p(t,f):
            a=side(j,xx,1)
            m=min(3,int(t));u=t-m
            q=np.array(a[m])*(1-u)+np.array(a[m+1])*u
            q[1]=mix(q[1],half(xx,q[2])-.249-(.187+relief(xx))*max(0.,1-t),f)
            return q
        yy=np.linspace(0,4,50)
        b.grid([[p(t,0),p(t,1)] for t in yy],P.wall,rev=d<0,s=False)
        for f in (.055,.907):
            b.tube([p(t,f) for t in yy],.016,P.al,9)
        for t in [.776,1.411,2.104,3.184,3.74]:
            q=p(t,.54)
            b.box(q,(.025,.165,.074),P.trim,.007)
            for u in (-1,1):b.cylinder(q+(0,u*.059,0),q+(-d*.022,u*.059,0),.009,P.nickel,8)
        q=p(2.505,.369)
        b.tube([q+v for v in [(0,0,-.225),(-d*.071,0,-.225),(-d*.096,0,-.194),(-d*.096,0,.194),(-d*.071,0,.225),(0,0,.225)]],.013,P.nickel,10)
    xx=np.linspace(x-k,x+k,44)
    b.grid([[(f,side(j,f,1)[-1][1],4.937),(f,half(f,4.937)-.224,4.937)] for f in xx],P.sill,rev=True)
    b.grid([[(f,edge(j,f),floor_z(j,f)),(f,half(f,level)-.423-relief(f),level-.028)] for f in xx],P.trim)
    for f in np.linspace(x-k+.056,x+k-.056,28):
        z0=level-.024
        y=half(f,level)-.46-relief(f)
        b.box((f,y,z0),(.098,.086,.041),P.al,.005)
        b.cylinder((f-.044,y,z0+.005),(f+.044,y,z0+.005),.023,P.nickel,14)
    b.tube([(f,half(f,level)-.448-relief(f),level-.045) for f in xx],.026,P.satin,10)
    b.finish(name+' • loading sill, rollers and doorway returns',col)

def liner(j,parent):
    name,a,c,n,z=BAYS[j];pitch=(c-a)/n
    col=collection(name+'    Load systems & floor',parent)
    walls=collection(name+'    Wall liners',parent)
    roof=collection(name+'    Roof • remove for cutaway',parent)
    lights=collection(name+'    Service lighting',parent)
    load=collection(name+'    Freight',parent)
    floor=Batch();r=Batch();bulk=Batch()
    for s in (-1,1):
        b=Batch()
        for i in range(n*2):
            x0=a+pitch*i*.5;x1=x0+pitch*.5;x=(x0+x1)*.5
            xs=np.linspace(x0,x1,5)
            b.grid([side(j,t,s) for t in xs],H.resin,rev=s<0,s=False)
            b.tube([Vector(p)+Vector((0,-s*.005,0)) for p in side(j,x0,s)],.009,H.ash,7)
            for k in (1,2,3):
                b.tube([Vector(side(j,t,s)[k])+Vector((0,-s*.005,0)) for t in xs],.011 if k!=2 else .019,H.ash,7)
            for k in (.341,.635,1.52,2.36,2.71,3.6):
                m=int(k);f=k-m;t=x0+.031
                profile=side(j,t,s)
                p=Vector(profile[m])*(1-f)+Vector(profile[m+1])*f
                b.cylinder(p+Vector((0,s*.003,0)),p+Vector((0,-s*.005,0)),.007,P.trim,7)
            if i%2==0 and j!=3:
                q=Vector(side(j,x,s)[3]);q.y-=s*.057;q.z-=.121
                b.box(q,(.211,.064,.139),P.ink,.008,seg=1)
                label(b,('C' if j==1 else ('R' if s>0 else 'L'))+str(i//2),q+Vector((0,-s*.033,0)),.195,.122,(s,0,0))
            if s==-1:
                floor.grid([[(t,v*edge(j,t),floor_z(j,t)+h) for v,h in [(-1,0),(1,0),(1,-.045),(-1,-.045)]] for t in xs],H.ash,closed=True,cap=True,s=False)
                floor.beam((x0,-edge(j,x0),floor_z(j,x0)),(x0,edge(j,x0),floor_z(j,x0)),.006,.003,P.trim)
                r.grid([[(t,side(j,t,v)[-1][1],h) for v,h in [(-1,4.94),(1,4.94),(1,4.962),(-1,4.962)]] for t in xs],H.resin,closed=True,cap=True,s=False)
                r.box((x0,0,4.936),(.024,abs(side(j,x0,1)[-1][1])*2,.012),H.ash)
            if i%2==0:
                y=(.801 if j==1 else 1.06 if j==3 else 1.602)*s
                r.box((x,y,4.928),(.626,.187,.02),P.trim,.008,seg=1)
                r.box((x,y,4.91),(.554,.118,.023),H.lit,.01)
                for dx in (-.228,-.17,.17,.228):r.box((x+dx,y,4.898),(.009,.145,.013),H.ash)
                for yy in (-.071,.071):r.box((x,y+yy,4.902),(.544,.009,.014),H.ash)
                if s>0:
                    lamp(r,(x,0,4.941),(0,0,-1),.087,P.ink)
                    for dy in np.linspace(-.061,.061,7):r.box((x,dy,4.927),(.118,.006,.007),P.wall)
        wall=b.finish(name+(' • port impact panels' if s<0 else ' • starboard impact panels'),walls)
        if s>0 and j in (0,2):threshold(j,wall,walls)
        if s>0 and j==3:
            import hatch
            hatch.returns(wall,walls,H,side,floor_z,edge)
    for t,d in [(a,1),(c,-1)]:
        pts=cap(j,t)
        if t==41.4:
            if j==2:
                for s in (-1,1):bulk.poly(side(2,t,s)+side(1,t,s)[::-1],H.resin,rev=s<0)
            continue
        if t==49.60 and j==3:continue
        bulk.poly(pts,H.resin,rev=d<0)
        bulk.tube([Vector(p)+Vector((d*.009,0,0)) for p in pts],.018,P.trim,8,True)
        y=edge(j,t)
        for u in np.linspace(-y+.21,y-.21,4):
            bulk.box((t+d*.014,u,(4.932+floor_z(j,t))/2),(.023,.037,4.918-floor_z(j,t)),H.ash)
        label(bulk,'hold'+str(j),(t+.028*d,0,4.517),.591,.146,(0,d,0))
        for k in range(8):
            bulk.box((t+.015*d,0,4.021+k*.022),(.018,.541,.011),P.trim)
        label(bulk,'return',(t+.027*d,0,4.251),.285,None,(0,d,0))
    floor.finish(name+' • deck plates',col)
    bulk.finish(name+' • bulkhead & corner rails',walls)
    r.finish(name+' • overhead lighting trays & access panels',roof)
    if j!=1:internal_door(j,walls)
    if j!=3:tackle(j,col)
    for i,x in enumerate(([8.73,11.62,14.18],[33.5,36.16,39.89],[43.091,45.358,48.066],[50.437,51.555])[j]):
        area(name+' • deck wash '+str(i+1),(x,0,4.884),(x,0,3.25),1.22 if j!=3 else .65,[26,13,26,10][j],lights,(.898,.94,1),.47)
    return load

def baggage(col):
    cases=Batch();net=Batch()
    colors=[mat('LD • Suitcase '+str(i),c,.31,.16,coat=.18,noise=(208,.15,.0005,.12)) for i,c in enumerate(('354658','7d3b39','b3b0a7','29333e','51645e','35567a','946544','262328'))]
    def case(x,y,z,k):
        m=colors[(k*7+2)%8]
        b=Batch();b.box((0,0,.126),(.661,.423,.244),m,.061,seg=3)
        b.tube([(u,v,.113) for u,v in roundrect(.669,.432,.062)],.011,H.belt,6,True)
        b.tube([(u,v,.126) for u,v in roundrect(.668,.432,.062)],.004,P.trim,6,True)
        for t in range(5):b.box((0,.062*(t-2),.247),(.538,.026,.014),m,.006,seg=1)
        for s in (-1,1):
            b.cylinder((.295,.154*s,.049),(.344,.154*s,.049),.038,P.gasket,12)
            b.cylinder((.344,.154*s,.049),(.346,.154*s,.049),.019,H.ash,12)
        b.tube([(-.33,-.073,.143),(-.361,-.073,.143),(-.37,-.065,.143),(-.37,.065,.143),(-.361,.073,.143),(-.33,.073,.143)],.011,P.gasket,8)
        b.box((-.237,0,.257),(.049,.356,.004),P.liner)
        label(b,'bag'+str(k%12),(-.237,0,.26),.138,.046,right=(0,1,0),up=(-1,0,0))
        b.v=[(x+u,y+v,z+t+.172*u) for u,v,t in b.v]
        start=len(cases.v);cases.v.extend(b.v)
        for idx,(f,m_id,smooth) in enumerate(zip(b.f,b.i,b.s)):
            cases.face(tuple(start+i for i in f),b.mats[m_id],smooth,uv=b.uvs.get(idx))
    for j in range(4):
        for i in range(3):
            x=50.107+.782*i;y=(j-1.5)*.484
            for k in range(3 if i>0 or j!=3 else 2):
                case(x,y,floor_z(3,x)+.005+k*.274,i+3*j+12*k)
    # Continuous cargo net over the three stacks and down to perimeter eyes.
    for j in range(13):
        y=(j-6)*.162
        pts=[(49.681,.018),(49.748,.78),(49.786,.846),(51.983,.846),(52.034,.78),(52.232,.018)]
        net.grid([[(x,y+v,floor_z(3,x)+h) for v in (-.011,.011)] for x,h in pts],P.yellow if j%6==0 else H.belt)
        for x in (49.68,52.232):net.ring((x,y,floor_z(3,x)+.042),(1,0,0),.033,.006,H.copper,12,5)
    for x in np.linspace(49.779,51.989,15):
        pts=[(-1.057,.022),(-.98,.823),(-.933,.855),(.933,.855),(.98,.823),(1.057,.022)]
        net.grid([[(x+v,y,floor_z(3,x)+h) for v in (-.011,.011)] for y,h in pts],H.belt)
    for t in np.linspace(.134,.722,4):
        net.box((49.677+t*.083,0,floor_z(3,49.68)+t),(.009,1.956,.023),H.belt)
    cases.finish('BULK • tagged hard-sided baggage',col)
    net.finish('BULK • nylon webbing & perimeter eyes',col)

def supports(col,name,a,c,w,underside):
    # Lower bay joists and service runs, clear of the varying pressure liner.
    b=Batch()
    count=round((c-a)/.642);span=np.linspace(a+.083,c-.083,count+1)
    def plate(x,y):return underside(x)-.006
    def foot(x,y):return max(surface(x,y,False)+.271,plate(x,y)-.298)
    for x in span:
        y0=min(w,half(float(x),plate(x,0)-.311)-.077)
        if y0<.25:continue
        samples=np.linspace(-y0,y0,27)
        for t in (-1,1):
            b.grid([[(x+t*.006,y,z) for z in (foot(x,y),plate(x,y))] for y in samples],P.stringer,rev=t<0)
        b.grid([[(x+dx,y,foot(x,y)+dz) for dx,dz in [(-.037,.012),(-.037,0),(.037,0),(.037,.012)]] for y in samples],P.trim,s=False)
        b.box((x,0,plate(x,0)),(.079,2*y0,.012),P.stringer)
        for s in (-1,1):
            for t in (.23,.66,.89):
                y=s*t*y0;h=plate(x,y)-foot(x,y)
                b.box((x,y,plate(x,y)-h/2),(.05,.024,h),P.stringer)
                for z in (foot(x,y)+.026,plate(x,y)-.026):
                    b.cylinder((x+.025,y,z),(x+.029,y,z),.008,P.nickel,8)
    for s in (-1,1):
        for i in range(3):
            y=(.272+.053*i)*s
            pts=[(x,y,foot(x,y)-.036) for x in span]
            b.tube(pts,.017,(P.trim,H.copper,P.al)[i],9)
            for x,y,z in pts:
                b.cylinder((x-.018,y,z),(x+.018,y,z),.022,P.gasket,9)
                b.box((x,y,z+.029),(.021,.017,.024),P.al)
        for x0,x1 in zip(span,span[1:]):
            y=.806*s
            b.beam((x0,y,plate(x0,y)-.05),(x1,y,plate(x1,y)-.05),.042,.086,P.stringer)
    b.finish(name+' • floor trusses, keel pipes & clips',col)

def build():
    finishes();H.cache={}
    root=collection('09   Lower deck • freight & cabin crew rest')
    crew(root)
    framecol=collection('LD    Underfloor structure',root)
    supports(framecol,'CCRC',16.351,AFT,1.391,lambda x:FLOOR-.069)
    for j,(name,a,c,n,z) in enumerate(BAYS):
        col=liner(j,collection(name+'    '+['Forward hold','Aft hold • forward throat','Aft hold • loading bay','Bulk compartment'][j],root))
        supports(framecol,name,a,c,1.132 if j in (1,3) else 1.487,lambda x:floor_z(j,x)-.045)
        if j==0:
            for i in (0,1,4,5):
                for s in (-1,1):container(col,a+(i+.5)*(c-a)/n,.033*s,z,2+i*2+(s>0),s)
        elif j==1:
            for i in (0,1,2,3):container(col,a+(i+.5)*(c-a)/n,-.99,z,14+i,1)
        elif j==2:
            for k in range(2):pallet(col,42.704+2.418*k,z,k)
        else:baggage(col)
    H.cache.clear()
    return root
