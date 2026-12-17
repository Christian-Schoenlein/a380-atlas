"""Static body and wing main-gear recesses. All coordinates in airframe metres.

The full pressure shell, inboard flaps and wing root remain in place. Thus
there is a low foredeck at the BLG, and a shallow WLG wheel pocket separate
from the pivot housings out in the wing. See qa/wells.txt for drawing limits.
"""
from studio import *
from belly import keel
from section import surface, mix, trans
from foils import wing, chord
from wings import trailing
from ribs import spars
from types import SimpleNamespace

X,Y,Z=[Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1))]
M=SimpleNamespace()

def finishes():
    for k,name,color,r,m in [
        ('paint','Enamel','e0ded1',.39,.14),('shell','Sealed sandwich','bdc7be',.47,.12),
        ('web','Grey primer','879e9c',.41,.29),('rib','Chromate','b7c294',.42,.26),
        ('strap','Sealing compound','586866',.53,.1),('steel','Pintle steel','87959e',.31,.78),
        ('cast','Forged aluminium','b6c1bd',.38,.55),('rod','Polished piston','dee5eb',.19,.9),
        ('lock','Zinc plated','daba7e',.28,.6),('liner','Bronze bushing','a37a4d',.31,.65),
        ('hose','Flex sleeve','292e32',.67,.04),('wire','Bound loom','e3ccb1',.52,.04),
        ('union','Anodized collar','286286',.3,.55),('orange','Fire jacket','b65634',.58,.04),
        ('green','Green circuit','238167',.33,.16),('yellow','Yellow circuit','d2a338',.34,.2),
        ('lamp','Frosted lens','ffedd1',.21,.06)]:
        grain=(96,.19,.0005,.12) if k in ('shell','paint','web','rib','cast','hose') else None
        setattr(M,k,mat('Main wells • '+name,color,r,m,noise=grain,emit=.8 if k=='lamp' else 0))
    M.plate=imgmat('Main wells • ATA 32 tags',ASSET/'wells/plates.png',rough=.38,metal=.12)

def pair(b,cols,key,name):
    b.finish(key+'–R  '+name,cols[0])
    b.v=[(x,-y,z) for x,y,z in b.v]
    b.f=[f[::-1] for f in b.f]
    for i,coords in b.uvs.items():
        centre=sum(u for u,v in coords)/len(coords)
        b.uvs[i]=[(2*centre-u,v) for u,v in reversed(coords)]
    b.finish(key+'–L  '+name,cols[1])

def plate(b,q,u,v,w,i):
    q=Vector(q)
    corners=((-1,-1),(1,-1),(1,1),(-1,1))
    b.poly([q+u*x*w*.5+v*y*w*.25 for x,y in corners],M.plate,
           uv=[((i%3+.5+.492*x)/3,1-(i//3+.5-.492*y)/3) for x,y in corners])

def bolt(b,q,d,r=.009):
    q=Vector(q)
    b.cylinder(q-d*r*.13,q+d*r*.28,r*1.35,M.steel,9,cap=False)
    b.cylinder(q+d*r*.25,q+d*r*.87,r,M.lock,6,r*.92)

def joint(b,q,d,w,r):
    q=Vector(q)
    b.cylinder(q-d*w,q+d*w,r,M.steel,16)
    for n in (d,-d):
        p=q+n*w
        b.cylinder(p,p+n*.009,r*1.08,M.liner,18)
        b.cylinder(p+n*.009,p+n*.021,r*.86,M.cast,10)
        bolt(b,p+n*.021,n,r*.46)

def arc(b,q,d,u,r,t,w,start,end,ma):
    # Rolled arc (bearing saddle, hook or clamp) with a real central bore.
    q=Vector(q);v=d.cross(u)
    rows=[]
    for a in np.linspace(start,end,33):
        n=u*cos(a)+v*sin(a)
        rows.append([q+n*radius+d*e*w for radius,e in ((r,-1),(r+t,-1),(r+t,1),(r,1))])
    b.grid(rows,lambda i,j:ma,True,s=False,rev=True,cap=True)
    for i in range(len(b.s)-130,len(b.s)-2,2):b.s[i+1]=True

def bent(path,r=.072):
    pts=list(map(Vector,path));out=[pts[0]]
    for a,p,c in zip(pts,pts[1:],pts[2:]):
        h=min(r,.4*(p-a).length,.4*(c-p).length)
        s=p+(a-p).normalized()*h;e=p+(c-p).normalized()*h
        for t in (0,.25,.5,.75,1):out.append(s*(1-t)**2+2*t*(1-t)*p+t*t*e)
    return out+[pts[-1]]

def hose(b,path,r,ma):
    line=bent(path)
    b.tube(line,r,ma,9)
    for p,q in ((line[0],line[1]),(line[-1],line[-2])):
        d=(q-p).normalized()
        b.cylinder(p,p+d*r*3.4,r*1.44,M.steel,12)
        b.cylinder(p+d*r*.2,p+d*r*1.8,r*1.84,M.union,6)
        b.cylinder(p+d*r*2.7,p+d*r*3.18,r*1.51,M.lock,10)

def jack(b,a,c,axis,r,service):
    # Telescoping hydraulic ram, clevis ends, gland, return line and ports.
    a,c=Vector(a),Vector(c);v=c-a;d=v.normalized()
    u=(axis-d*axis.dot(d)).normalized();n=d.cross(u)
    if n.z>0:n=-n
    for p,delta in ((a,d),(c,-d)):
        joint(b,p,u,1.31*r,.54*r)
        for t in (-1,1):
            q=p+u*.58*r*t
            b.cylinder(q-u*.2*r,q+u*.2*r,r*.83,M.cast,18)
            b.beam(q,q+delta*r*1.44,r*.41,r*1.46,M.cast,hint=n)
    for lo,hi,r1,r2,ma in [
        (.073,.12,.76,1,M.cast),(.115,.636,1,.97,M.paint),(.624,.698,1,.79,M.steel),
        (.695,.914,.562,.562,M.rod),(.912,.954,.666,.81,M.cast)]:
        b.cylinder(a+v*lo,a+v*hi,r*r1,ma,24,r*r2)
    for t,h,rad,ma in ((.126,.31,1.06,M.steel),(.20,.29,1.03,service),(.52,.26,1.04,M.cast),
                       (.627,.48,1.11,M.cast),(.677,.18,.99,M.lock),(.696,.12,.71,M.hose),(.905,.23,.69,M.steel)):
        b.cylinder(a+v*t,a+v*t+d*r*h,r*rad,ma,22)
    for t in (.155,.586):
        p=a+v*t+u*r*.86
        b.cylinder(p,p+u*r*.65,r*.295,M.steel,8)
        b.cylinder(p+u*r*.48,p+u*r*.78,r*.28,M.union,6)
    b.tube(bent([a+v*.155+u*r*1.54,a+v*.155+u*r*1.92,a+v*.586+u*r*1.92,a+v*.586+u*r*1.54],r*.28),r*.12,M.rod,8)
    plate(b,a+v*.353+n*r,d,u,1.56*r,2)

def lock(b,q):
    # A forked uplock housing with a hooked pawl, roller, spring and switches.
    q=Vector(q)
    b.box(q,(.366,.197,.058),M.web,.011,seg=1)
    b.box(q-Z*.072,(.271,.133,.107),M.cast,.018,seg=1)
    for t in (-1,1):
        for a in (-1,1):bolt(b,q+X*a*.151+Y*t*.073-Z*.029,-Z)
        p=q+Y*t*.064-Z*.14
        b.box(p,(.17,.029,.16),M.steel,.011,seg=1)
        b.cylinder(p-Y*.016-Z*.071,p+Y*.016-Z*.071,.081,M.cast,20)
        b.cylinder(p+X*.108-Z*.032,p+X*.108-Z*.11,.025,M.hose,12)
    p=q-Z*.207
    joint(b,p,Y,.092,.032)
    b.beam(p,p+X*.061-Z*.104,.072,.054,M.liner)
    arc(b,p-Z*.091,Y,X,.04,.031,.036,-2.62,.35,M.lock)
    b.cylinder(p+X*.138-Y*.077,p+X*.138+Y*.077,.026,M.rod,16)
    b.tube([p-X*.121+Y*.096+X*t*.177+Y*.013*cos(24*pi*t)+Z*.013*sin(24*pi*t) for t in np.linspace(0,1,97)],.003,M.steel,6)
    plate(b,q-X*.07-Z*.126,X,-Y,.111,3)

def light(b,q):
    q=Vector(q)
    b.cylinder(q,q-Z*.041,.091,M.web,24)
    b.cylinder(q-Z*.04,q-Z*.056,.086,M.steel,24)
    b.ball(q-Z*.054,(.066,.066,.032),M.lamp,22,6)
    b.ring(q-Z*.061,Z,.065,.006,M.rod,24,5)
    for x in (-.034,0,.034):
        b.tube([q+X*x+Y*y-Z*z for y,z in ((-.072,.057),(-.052,.085),(0,.094),(.052,.085),(.072,.057))],.0024,M.steel,6)

def cheek(b,q,d,u,r,angle,depth):
    # Split bearing cups wrap over the existing axle without changing its mesh.
    q=Vector(q)
    arc(b,q,d,u,r,.013,depth+.005,-angle,angle,M.liner)
    arc(b,q,d,u,r+.013,.039,depth,-angle,angle,M.cast)
    arc(b,q,d,u,r+.046,.016,depth*.34,-angle,angle,M.steel)
    for a in np.linspace(-angle*.9,angle*.9,7):
        n=u*cos(a)+d.cross(u)*sin(a)
        for t in (-1,1):bolt(b,q+n*(r+.032)+d*t*depth,d*t,.011)

def manifold(b,q,service):
    q=Vector(q)
    b.box(q,(.47,.308,.042),M.web,.009,seg=1)
    b.box(q-Z*.059,(.367,.222,.098),M.steel,.013,seg=1)
    for j in range(4):
        p=q+Y*(j-1.5)*.056-Z*.06
        for d in (X,-X):
            for t,h,r,m,n in ((.18,.023,.024,M.lock,6),(.2,.026,.02,M.union,10),(.222,.018,.016,M.rod,9)):
                b.cylinder(p+d*t,p+d*(t+h),r,m,n)
        for d in (1,-1):
            k=p+X*.14*d-Z*.043
            b.cylinder(k,k-Z*.022,.022,M.cast,10)
            b.cylinder(k-Z*.02,k-Z*.036,.018,service if j==0 else M.liner,6)
    for t in (-1,1):
        for d in (-1,1):bolt(b,q+Y*t*.131+X*d*.201-Z*.021,-Z,.012)
        p=q+X*.077*t-Z*.114
        b.cylinder(p-Y*.089,p+Y*.089,.036,M.paint,14)
        b.cylinder(p-Y*.038,p-Y*.012,.038,M.hose,14)
    b.box(q-Z*.12,(.083,.174,.035),M.cast,.004,seg=1)
    plate(b,q-Z*.139,Y,X,.124,4)

def crown(y):
    # The low inboard edge of the arch follows the pressure barrel.
    return min(surface(38,y,False)-.102,3.717-.44*max(0,y-3.417))

AFT=(37.30,37.73,38.29,38.875,39.49,40.099,40.745)
IN,OUT=1.006,3.781

def body_shell(cols):
    b=Batch()
    ys=np.linspace(IN,OUT,36)
    def profile(x):
        return [(x,IN,keel(x,IN)+.078)]+[(x,y,crown(y)) for y in ys]+[(x,OUT,keel(x,OUT)+.083)]
    b.grid([profile(x) for x in np.linspace(AFT[0],AFT[-1],31)],
           lambda i,j:M.web if j in (0,len(ys)) else M.shell,s=False,rev=True)
    for x in (AFT[0],AFT[-1]):
        b.grid([[(x,y,max(2.31,keel(x,y)+.082) if x==AFT[0] else keel(x,y)+.084),(x,y,crown(y))] for y in ys],M.web,s=False,rev=x>AFT[0])
        for y in (1.32,1.958,2.489,3.113,3.523):
            z0=max(2.33,keel(x,y)+.096) if x==AFT[0] else keel(x,y)+.13
            b.beam((x,y,z0),(x,y,crown(y)-.027),.061,.072,M.paint)
    # A shallow saddle on either side of the deployed gear below the flap root.
    for y0,y1,z in ((IN,1.969,2.245),(3.31,OUT,2.365)):
        xx=np.linspace(35.745,AFT[0],10)
        b.grid([[(x,y0,keel(x,y0)+.089),(x,y0,z),(x,y1,z),(x,y1,keel(x,y1)+.09)] for x in xx],M.shell,rev=True,s=False)
        b.grid([[(xx[0],y,keel(xx[0],y)+.09),(xx[0],y,z)] for y in np.linspace(y0,y1,13)],M.web,s=False)
        for x in (35.784,36.332,36.851,37.261):
            b.box((x,(y0+y1)/2,z-.018),(.059,y1-y0,.052),M.paint)
            for y in np.linspace(y0+.064,y1-.064,6):bolt(b,(x,y,z-.044),-Z)
    # Bridge over the deployed pintle between both low shelves.
    for x0,x1,y0,y1,z in ((35.745,36.47,1.952,2.479,2.306),
                            (35.745,36.47,2.479,3.335,2.249),
                            (36.47,36.714,2.799,3.335,2.241),
                            (36.714,37.30,1.952,3.335,2.251)):
        b.grid([[(x,y,z) for y in (y0,y1)] for x in (x0,x1)],M.web,rev=True)
    # Form a recessed panel beneath the termination of the overwing saddle.
    b.box((36.557,2.382,2.211),(.183,.859,.015),M.web,.005,seg=1)
    for x in (36.478,36.639,36.724):
        b.box((x,2.382,2.228),(.011,.854,.041),M.strap)
        for y in (2.021,2.218,2.472,2.734):bolt(b,(x,y,2.208),-Z)
    b.box((35.751,2.647,2.258),(.045,1.441,.061),M.rib)
    for y in (2.546,3.068):
        for x0,x1 in (((35.757,36.473),(36.715,37.309)) if y<2.8 else ((35.757,37.309),)):
            b.box(((x0+x1)/2,y,2.239),(x1-x0,.037,.018),M.paint)
        for x in (35.818,36.16,36.46,36.733,37.15):
            bolt(b,(x,y,2.231),-Z)
    pair(b,cols,'BLG','01  Pressure arch, end webs and foredeck')
    b=Batch()
    for x in AFT:
        # Continuous flanged arches and a returned foot at each door sill.
        for r,t,w,ma in [(.008,.01,.062,M.rib),(.039,.057,.015,M.web),(.07,.012,.075,M.paint)]:
            b.grid([[(x+h,y,crown(y)-r+dz) for h,dz in ((-w/2,-t/2),(w/2,-t/2),(w/2,t/2),(-w/2,t/2))] for y in ys],ma,True,rev=True,s=False,cap=True)
        for y in ys[1:-1:2]:bolt(b,(x,y,crown(y)-.076),-Z,.008)
        for y,d in ((IN,1),(OUT,-1)):
            lo=keel(x,y)+.122;z=crown(y)-.042
            b.box((x,y+d*.031,(lo+z)/2),(.017,.056,z-lo),M.rib)
            b.box((x,y+d*.062,(lo+z)/2),(.063,.015,z-lo),M.paint)
            for h in np.linspace(lo+.018,z-.024,5):bolt(b,(x,y+d*.07,h),Y*d,.008)
            b.beam((x,y+d*.038,z-.208),(x,y+d*.208,crown(y+d*.208)-.052),.049,.057,M.web)
    for y in (1.285,1.673,2.113,2.434,2.816,3.134,3.568):
        b.box(((AFT[0]+AFT[-1])/2,y,crown(y)-.014),(AFT[-1]-AFT[0],.035,.035),M.strap)
    for y in (IN,OUT):
        xx=np.linspace(35.747,40.763,62)
        b.grid([[(x,y+a,keel(x,y)+d) for a,d in ((-.034,.055),(.034,.055),(.034,.127),(-.034,.127))] for x in xx],M.cast,True,s=False,cap=True)
        b.tube([(x,y,keel(x,y)+.052) for x in xx],.018,M.hose,8)
        for x in xx[::2]:bolt(b,(x,y-.024,keel(x,y)+.054),-Z,.008)
    for x in (37.98,39.786):light(b,(x,3.222,3.705))
    pair(b,cols,'BLG','02  Return flanges, sill seals and dome lamps')

def body_mount(cols):
    b=Batch()
    for d in (-1,1):
        p=Vector((36.854,2.632+d*.43,2.08))
        cheek(b,p,Y,Z,.15,1.97,.047)
        c=p+Y*d*.198
        b.box(c+Z*.057,(.472,.119,.216),M.web,.041,seg=2)
        b.box(c+Z*.158,(.645,.135,.039),M.cast,.012,seg=1)
        for t in (-1,1):
            b.beam(c+X*t*.18+Z*.12,p+X*t*.159+Z*.14,.065,.074,M.cast,.009)
            b.beam(c+X*t*.227+Z*.13,c+X*t*.137-Z*.037,.047,.044,M.rib)
            for z in (-.011,.126):
                bolt(b,c+X*t*.139+Z*z-Y*d*.061,-Y*d,.014)
        plate(b,c-Y*d*.061+Z*.058,X*d,Z,.179,0)
    # The two forward diagonal braces terminate at the pintle frame.
    for t in (-1,1):
        p=Vector((36.272,2.632+t*.353,2.015))
        b.beam(p+Z*.118,p+Z*.187-Y*.019*t,.117,.152,M.cast)
        b.beam(p+Z*.182,Vector((36.82,2.632+t*.609,2.195)),.087,.097,M.web)
    pair(b,cols,'BLG','03  Pintle frame, split bearings and diagonal feet')
    b=Batch()
    # Fork terminating at the aft end of machinery.stays' lower drag brace.
    q=Vector((38.781,2.632,2.37))
    for k in (-1,1):
        p=q+Y*k*.16
        b.cylinder(p-Y*.034,p+Y*.034,.141,M.cast,28)
        a=p+Y*k*(.31 if k>0 else .058)+Z*(.699 if k>0 else .493)
        c=a+X*.192+Y*k*.027+Z*(.485 if k>0 else .122)
        b.beam(p,a,.077,.139,M.cast,.013,hint=X)
        b.beam(a,c,.185,.136,M.web,.013,hint=X)
        for t in (-1,1):
            b.beam(p+X*t*.061,a+X*t*.063,.087,.025,M.paint,hint=X)
            b.beam(a+X*t*.056,c+X*t*.056,.212,.026,M.rib,hint=X)
        b.box(c,(.319,.276,.149),M.cast,.016,seg=1)
        joint(b,c,Y,.194,.079)
        for s in (-1,1):bolt(b,c+X*s*.131-Z*.075,-Z,.018)
        b.cylinder(p+Y*k*.034,p+Y*k*.065,.075,M.steel,24)
        bolt(b,p+Y*k*.065,Y*k,.048)
    a=q+Z*.564
    joint(b,a+Y*.099,Y,.429,.073)
    for k in (-1,1):
        p=a+Y*k*.223
        b.beam(p,q+Y*k*.168+X*.167+Z*.298,.047,.073,M.steel,hint=X)
        b.beam(q+Y*k*.168+X*.167+Z*.298,q+Y*k*.155,.047,.065,M.steel,hint=X)
        joint(b,q+Y*k*.168+X*.167+Z*.298,Y,.062,.047)
        b.tube([p+X*(.125+.032*cos(t*tau*17))+Y*.032*sin(t*tau*17)-Z*(.035+t*.32) for t in np.linspace(0,1,128)],.0061,M.rod,6)
        b.beam(p,p+X*.145-Z*.036,.034,.033,M.cast)
        b.beam(p+X*.125-Z*.353,q+Y*k*.168+X*.167+Z*.298,.033,.026,M.cast)
    jack(b,(39.573,2.865,3.573),(38.943,2.805,2.696),Y,.075,M.yellow)
    b.box((39.573,2.865,3.636),(.246,.219,.122),M.web,.026,seg=1)
    pair(b,cols,'BLG','04  Drag brace, upper yoke and downlock springs')

def backing(b,x0,x1,y0,y1):
    # A thin conformal inner sheet with a sealing bead. The outer door
    # surface is still the canoe. Separate leaves stop short of the strut.
    xx=np.linspace(x0,x1,max(3,round((x1-x0)/.084)))
    yy=np.linspace(y0,y1,max(3,round((y1-y0)/.05)))
    def p(x,y):return (x,y,keel(x,y)+.062)
    b.grid([[p(x,y) for y in yy] for x in xx],M.shell)
    loop=([p(x,y0) for x in xx[:-1]]+[p(x1,y) for y in yy[:-1]]+
          [p(x,y1) for x in xx[:0:-1]]+[p(x0,y) for y in yy[:0:-1]])
    b.tube(loop,.012,M.strap,7,True)
    for y in (y0+.032,y1-.032):
        b.tube([(x,y,keel(x,y)+.077) for x in xx],.016,M.paint,8)
        for x in xx[1:-1:2]:bolt(b,(x,y,keel(x,y)+.092),Z,.006)

def door_rib(b,x,y0,y1,depth):
    # Pierced inner-door diaphragms with rolled lightening-hole returns.
    n=max(1,round((y1-y0)/.32));w=(y1-y0)/n
    for j in range(n):
        y=y0+w*(j+.5)
        def band(scale):
            row=[]
            for c,s in circle(16):
                f=.65*scale if scale else 1/max(abs(c),abs(s))
                yy=y+.5*w*f*c
                row.append((x,yy,keel(x,yy)+.071+depth*(.5+.5*s*f)))
            return row
        b.grid([band(0),band(1)],M.web,True,s=False)
        b.tube(band(1.02),.007,M.cast,6,True)
    yy=np.linspace(y0,y1,21)
    for h in (.071,.071+depth):
        b.grid([[(x+a,y,keel(x,y)+h+d) for a,d in ((-.025,-.006),(.025,-.006),(.025,.006),(-.025,.006))] for y in yy],M.paint,True,s=False,rev=True,cap=True)
    for y in yy[1::4]:bolt(b,(x,y,keel(x,y)+.077+depth),Z,.007)

def hinge(b,q,t):
    q=Vector(q)
    joint(b,q,X,.114,.036)
    for d in (-1,1):
        p=q+X*.079*d
        b.cylinder(p-X*.019,p+X*.019,.055,M.web,16)
        b.beam(p,p+Y*t*.147+Z*.069,.042,.054,M.cast)
        bolt(b,p+Y*t*.147+Z*.042,-Z,.01)

def body_doors(cols):
    b=Batch()
    for a,c in ((1.071,1.966),(3.321,3.706)):backing(b,35.807,37.412,a,c)
    backing(b,37.423,40.695,1.071,2.231)
    backing(b,37.423,40.695,2.899,3.706)
    backing(b,39.088,40.695,2.275,2.887)
    for x in (35.98,36.73,37.54,38.267,39.526,40.453):
        for y,s in ((1.084,1),(3.709,-1)):hinge(b,(x,y,keel(x,y)+.138),s)
    for x in (36.13,36.657,37.373,37.878,38.411,39.306,39.997,40.542):
        door_rib(b,x,1.123,1.906 if x<37.4 else 2.226,.114)
        door_rib(b,x,3.376 if x<37.4 else 2.917 if x==38.411 else 2.287,3.688,.143)
    for y in (1.214,1.81,2.214,2.292,3.045,3.597):
        x0=35.822 if y<1.94 or y>3.32 else 37.47
        if y in (2.292,3.045):
            spans=[(x0,38.175),(39.073,40.68)]
        else:spans=[(x0,40.68)]
        for a,c in spans:
            b.tube([(x,y,keel(x,y)+.081) for x in np.linspace(a,c,32)],.019,M.rib,7)
    pair(b,cols,'BLG','05  Door backs • inner and outer ribwork')
    b=Batch()
    for x,y,z,t,h in [(37.73,1.17,2.342,1,.46),(38.245,3.63,3.385,-1,.37),(40.097,3.596,3.334,-1,.485)]:
        a=Vector((x,y,z));c=Vector((x,y+t*h,keel(x,y+t*h)+.191))
        b.box(a-Y*t*.055,(.202,.185,.154),M.web,.018,seg=1)
        b.box(c-Z*.058,(.155,.178,.105),M.cast,.018,seg=1)
        jack(b,a,c,X,.048 if t>0 else .071,M.yellow)
        hose(b,[a+X*.134-Y*t*.098,a+X*.134+Y*t*.091,a+X*.067+Y*t*.091-Z*.069],.013,M.hose)
    lock(b,(40.391,3.032,3.488))
    b.box((40.389,3.032,3.604),(.325,.265,.194),M.web,.035,seg=1)
    pair(b,cols,'BLG','06  Inner, centre and outer jacks • hook lock')

def body_services(cols):
    b=Batch()
    manifold(b,(39.704,1.708,2.535),M.yellow)
    # Tubing routed on the low arch, detouring up over the return manifold.
    for j,m in enumerate((M.rod,M.cast,M.steel,M.rod)):
        y=1.708+(j-1.5)*.056
        for sign,end in ((-1,37.331),(1,40.713)):
            hose(b,[(39.704+sign*.238,y,2.475),(39.704+sign*.377,y,2.475),
                    (39.704+sign*.473,y,2.424),(end,y,2.424)],.013,m)
        for x in (37.71,38.29,38.862,40.486):
            p=Vector((x,y,2.424))
            b.cylinder(p-X*.026,p+X*.026,.017,M.hose,9)
            b.cylinder(p-X*.017,p+X*.017,.02,M.cast,9)
        for x in (37.95,39.036,40.328):
            b.cylinder((x,y,2.424),(x+.042,y,2.424),.016,M.yellow if j<2 else M.union,10)
    for x in (37.71,38.29,38.862,40.486):
        b.box((x,1.708,2.401),(.033,.312,.013),M.cast)
        for y in (1.573,1.843):
            h=crown(y)-2.4
            b.box((x,y,2.4+h/2),(.031,.017,h),M.rib)
            bolt(b,(x,y,2.396),-Z)
    for j,ma in enumerate((M.wire,M.orange,M.hose,M.wire,M.steel)):
        z=2.79+.045*j
        hose(b,[(37.305,3.642,z),(37.573,3.642,z),(37.832,3.566,z+.15),
                (38.957,3.566,z+.15),(39.277,3.566,z),(40.335,3.566,z),(40.551,3.566,z+.132),
                (40.753,3.566,z+.132)],.016 if j==2 else .012,ma)
        for x in (37.491,38.29,38.862,39.49,40.099):
            y=3.642 if x<37.5 else 3.566;h=z+(.15 if 37.83<x<39.05 else 0)
            b.cylinder((x-.013,y,h),(x+.013,y,h),.022,M.steel,10)
            if j==2:
                b.box((x,y-.025,h),(.039,.017,.26),M.cast)
                for t in (-1,1):
                    b.box((x,(y+OUT)/2-.011,h+t*.119),(.029,OUT-y+.021,.019),M.cast)
                    bolt(b,(x,y-.034,h+t*.119),-Y)
    for j in range(3):
        x=37.91+j*.056
        hose(b,[(x,3.556,3.014+j*.039),(x,3.397,3.036+j*.063),(x,3.277,3.552),
                (x,2.818,3.552),(x,2.51,3.252),(x,2.042,2.785),(x,1.815,2.426)],.012,M.steel if j!=2 else M.orange)
    for x in (37.499,40.512):
        b.box((x,3.745,2.644),(.257,.058,.222),M.cast,.009,seg=1)
        plate(b,(x,3.714,2.644),X,Z,.184,6)
    pair(b,cols,'BLG','07  Manifold, tube combs, crossing lines and loom')

def aft(y):
    a,c=chord(y)
    return a+c*trailing(y)

def front(y):return spars(y)[2]+.237
def top(x,y):return wing(x,y,True)-.135
def base(x,y):return wing(x,y,False)+.072

def wing_box(cols):
    b=Batch()
    # Separate crowns over the fixed panel and under the inboard flap.
    # The return between the two panels in wings.part is intentionally clear.
    for k in (0,1):
        y0,y1=4.374,6.591
        def start(y):return aft(y)+.06 if k else front(y)
        def end(y):return aft(y)+.913 if k else aft(y)-.063
        def bottom(x,y):
            # Leave a clear channel under the internal returns, around the
            # top of the extended leg and the parked side stay.
            z=base(x,y)
            if abs(x-aft(y))<.09:
                z=max(z,3.846-.85*max(0,5.855-y))
            if k and y<4.71:z=max(z,3.094-.39*(y-4.374))
            return z
        def row(y):return [(x,y,top(x,y)) for x in np.linspace(start(y),end(y),9)]
        ys=np.linspace(y0,y1,39)
        b.grid([row(y) for y in ys],M.shell)
        for f in (start,end):
            b.grid([[(f(y),y,h(f(y),y)) for h in (bottom,top)] for y in ys],M.web,s=False,rev=f==end)
            b.tube([(f(y),y,bottom(f(y),y)+.009) for y in ys],.017,M.strap)
        for y in (y0,4.811,5.305,5.78,6.16,y1):
            xs=np.linspace(start(y),end(y),14)
            if y in (y0,y1):
                b.grid([[(x,y,h(x,y)) for h in (bottom,top)] for x in xs],M.web,s=False,rev=y==y0)
            for x1,x2 in zip(xs[::1],xs[1:]):
                b.beam((x1,y,top(x1,y)-.026),(x2,y,top(x2,y)-.026),.019,.051,M.rib)
                b.beam((x1,y,top(x1,y)-.053),(x2,y,top(x2,y)-.053),.069,.012,M.paint)
            for x in xs[1:-1:2]:bolt(b,(x,y,top(x,y)-.058),-Z)
            for x in (start(y),end(y)):
                lo=bottom(x,y);hi=top(x,y)
                b.box((x,y,(lo+hi)/2),(.036,.054,hi-lo),M.cast)
                for z in np.linspace(lo+.039,hi-.039,4):bolt(b,(x+.019,y,z),X)
        for u in (.29,.66):
            b.tube([(x,y,top(x,y)-.021) for y in ys for x in (mix(start(y),end(y),u),)],.018,M.web,7)
    pair(b,cols,'WLG','01  Trunnion boxes • front and rear webs')

def wing_mount(cols):
    b=Batch()
    for t in (-1,1):
        q=Vector((33.578+t*.493,6.228,3.59))
        cheek(b,q,X,Z,.156,1.472 if t>0 else 1.87,.054)
        p=q+X*t*.177
        h=top(p.x,p.y)-.078
        a=Vector((p.x,p.y,h))
        b.box(a,(.313,.656,.077),M.web,.019,seg=1)
        for d in (-1,1):
            b.beam(q+Y*d*.184+Z*.126,a+Y*d*.211,.116,.085,M.cast,.009,hint=Y)
            b.beam(q+Y*d*.139+Z*.167,a+Y*d*.06,.047,.048,M.rib)
            b.box(a+Y*d*.207-Z*.039,(.273,.124,.021),M.paint)
            for i in (-1,1):bolt(b,a+Y*d*.207+X*i*.108-Z*.05,-Z,.011)
        b.beam(q+Z*.186,a,.078,.073,M.steel)
        plate(b,a-Z*.039,X,-Y,.159,1)
    # Sidestay inboard attachment at the fairing seam, aft of the rear spar.
    p=Vector((33.248,4.162,2.919))
    for t in (-1,1):
        q=p+X*(.253*t)
        b.beam(q+Y*.193+Z*.174,q+Y*.347+Z*.393,.097,.083,M.web,.012)
        b.beam(q+Y*.347+Z*.393,q+Y*.668+Z*.504,.096,.073,M.cast)
        joint(b,q+Y*.347+Z*.393,X,.081,.048)
    # Socket above the free end of the external sidestay actuator.
    p=Vector((33.153,5.716,3.535))
    joint(b,p,X,.091,.044)
    for t in (-1,1):
        a=p+X*t*.064
        b.cylinder(a-X*.02,a+X*.02,.074,M.cast,20)
        c=a-X*.131+Z*.401
        b.beam(a,c,.046,.078,M.web,.007,hint=Y)
        b.box(c,(.134,.232,.057),M.rib,.011,seg=1)
        for d in (-1,1):bolt(b,c+Y*.081*d-Z*.029,-Z)
    pair(b,cols,'WLG','02  Trunnion bearing saddles and sidestay feet')

def wing_pocket(cols):
    b=Batch()
    # Full span of the wheel door is wider. Respect the cooling trunks
    # already running inboard of the pocket and the continuous wing cover.
    y0,y1=2.492,3.719
    xs=(31.019,31.525,32.161,32.795,33.431,34.066,34.703)
    def roof(x,y):return wing(x,y,False)-.078
    def low(x,y):return keel(x,y)+.079
    ys=np.linspace(y0,y1,18)
    def row(x):return [(x,y0,low(x,y0))]+[(x,y,roof(x,y)) for y in ys]+[(x,y1,low(x,y1))]
    b.grid([row(x) for x in np.linspace(xs[0],xs[-1],31)],M.shell,s=False,rev=True)
    for x in (xs[0],xs[-1]):
        b.grid([[(x,y,low(x,y)),(x,y,roof(x,y))] for y in ys],M.web,s=False,rev=x==xs[-1])
    for y in (y0,y1):
        b.tube([(x,y,low(x,y)) for x in np.linspace(xs[0],xs[-1],31)],.024,M.strap)
    for x in xs:
        for i,j in zip(ys[::4],list(ys[4::4])+[y1]):
            b.beam((x,i,roof(x,i)-.032),(x,j,roof(x,j)-.032),.016,.053,M.web)
            b.beam((x,i,roof(x,i)-.058),(x,j,roof(x,j)-.058),.067,.012,M.paint)
        for y in ys[1::2]:bolt(b,(x,y,roof(x,y)-.063),-Z)
        for y in (y0,y1):
            lo=low(x,y);hi=roof(x,y)
            b.box((x,y,(lo+hi)/2),(.052,.031,hi-lo),M.cast)
    for x in (32.4,34.311):light(b,(x,3.402,roof(x,3.402)))
    pair(b,cols,'WLG','03  Wheel pocket • closed root contour')
    b=Batch()
    backing(b,31.076,34.652,2.557,3.661)
    for x in (31.49,32.741,34.46):
        b.box((x,2.72,keel(x,2.72)+.125),(.222,.15,.125),M.web,.019,seg=1)
        b.box((x,2.72,keel(x,2.72)+.173),(.224,.164,.033),M.cast,.008,seg=1)
        for d in (-1,1):bolt(b,(x+d*.082,2.714,keel(x,2.72)+.19),Z,.013)
    for x in (31.46,32.742,34.481):
        hinge(b,(x,2.597,keel(x,2.597)+.127),1)
    for x in (31.264,31.936,32.49,33.226,33.845,34.458):door_rib(b,x,2.576,3.642,.104)
    pair(b,cols,'WLG','04  Door backs • main leaf stiffeners')
    b=Batch()
    a=Vector((32.844,2.586,2.244));q=Vector((32.844,3.394,2.029))
    b.box(a,(.225,.17,.128),M.web,.019,seg=1)
    b.box(q-Z*.068,(.163,.135,.117),M.cast,.018,seg=1)
    jack(b,a,q,X,.067,M.green)
    for t in (-1,1):
        b.beam(q+X*t*.077,(q.x+t*.432,3.553,2.008),.053,.052,M.cast)
    lock(b,(33.746,2.944,2.39))
    for j in range(4):
        y=2.567+.046*j
        hose(b,[(31.027,y,2.081),(31.841,y,2.081),(32.061,y,2.138),(32.571,y,2.138),
                (32.571,y,1.996),(33.089,y,1.996),(33.089,y,2.235),(34.698,y,2.235)],.012,M.steel if j%2 else M.cast)
        for x in (31.539,32.189,33.446,34.092):
            z=2.081 if x<32 else 2.138 if x<32.8 else 2.235
            b.cylinder((x-.017,y,z),(x+.017,y,z),.018,M.green,9)
            if j==0:
                b.box((x,2.612,z-.024),(.031,.271,.015),M.cast)
                b.box((x,2.518,z+.015),(.031,.057,.091),M.web)
    pair(b,cols,'WLG','05  Main door jack, latches and hydraulic feed')

def wing_services(cols):
    b=Batch()
    jack(b,(31.738,4.677,3.413),(32.909,5.984,3.799),X,.072,M.green)
    for p in ((31.738,4.677,3.413),(32.909,5.984,3.799)):
        x,y,z=p
        b.box((x,y,(z+top(x,y))/2),(.163,.134,top(x,y)-z),M.web,.018,seg=1)
    for i,ma in enumerate((M.rod,M.steel,M.orange,M.hose,M.wire)):
        def point(y):
            x=front(y)+.118
            return Vector((x,y,base(x,y)+.198+i*.054))
        b.tube([point(y) for y in np.linspace(4.327,6.703,32)],.012,ma,9)
        for y in (4.511,5.013,5.565,6.081,6.551):
            q=point(y)
            d=(point(y+.02)-point(y-.02)).normalized()
            b.cylinder(q-d*.021,q+d*.021,.017,M.green if i<2 else M.steel,10)
            if i==2:
                b.box(q+X*.023,(.014,.042,.298),M.cast)
                for t in (-1,1):
                    b.box(q-X*.051+Z*.141*t,(.149,.021,.023),M.cast)
                    bolt(b,q+Z*.141*t+X*.031,X)
    for j in range(2):
        hose(b,[point(6.228+j*.055), (32.631,6.309+j*.053,3.99),(32.699,6.379+j*.053,3.897),
                (32.913,6.379+j*.053,3.897),(33.016,6.369+j*.053,3.786)],.016,M.hose)
    pair(b,cols,'WLG','06  Retraction cylinder and spar lines')

def body_runs(cols):
    b=Batch()
    # Longitudinal pressure tubes in standoffs along the curved shoulder.
    # Bends climb outside the pivot feet and end at a pair of aft sockets.
    for j in range(4):
        y=2.06+j*.056;z=crown(y)-.161
        ma=(M.steel,M.rod,M.cast,M.steel)[j]
        hose(b,[(37.321,y,z),(37.617,y,z),(37.818,y,z-.069),(38.312,y,z-.069),
                (38.565,y-.153,z-.235),(39.201,y-.153,z-.235),(39.533,y,z),
                (40.461,y,z),(40.563,y,z-.09),(40.73,y,z-.09)],.014,ma)
        for x,dy,dz in ((37.51,0,0),(38.29,0,-.069),(38.875,-.153,-.235),(39.684,0,0),(40.278,0,0)):
            p=Vector((x,y+dy,z+dz))
            b.cylinder(p-X*.019,p+X*.019,.02,M.hose,9)
            b.cylinder(p-X*.012,p+X*.012,.023,M.cast,10)
            if j in (0,3):
                u=1 if j==3 else -1
                c=p+Y*u*.033-Z*.023
                h=crown(c.y)-c.z
                b.box(c+Z*h/2,(.023,.014,h),M.rib)
                bolt(b,c,-Z)
                if j==0:
                    t=Vector((0,.234,crown(2.228)-crown(2.06)))
                    b.beam(c,c+t,.032,.016,M.cast)
        for x in (37.942,39.997):
            p=Vector((x,y,z-(.069 if x<39 else 0)))
            b.cylinder(p,p+X*.071,.019,M.yellow if j%2 else M.union,10)
            b.cylinder(p+X*.013,p+X*.032,.022,M.steel,6)
    # Aft end terminal banks. Two curved feeder branches and plug collars.
    for x in (37.482,40.392):
        p=Vector((x,3.719,3.333))
        b.box(p,(.24,.099,.302),M.web,.015,seg=1)
        b.box(p-Y*.058,(.222,.03,.256),M.steel,.009,seg=1)
        plate(b,p-Y*.075+Z*.069,X,Z,.129,4)
        for j in range(3):
            q=p+X*(j-1)*.067-Y*.075-Z*.045
            b.cylinder(q,q-Y*.061,.026,M.lock,6)
            b.cylinder(q-Y*.041,q-Y*.078,.023,M.union,12)
            hose(b,[q-Y*.073,q-Y*(.237+j*.029),q-Y*(.237+j*.029)-Z*.134,
                    (q.x,3.567,2.973-.045*j)],.012,M.hose if j!=1 else M.orange)
    # Braided cable tray along the outer wall, formed guides & drain clips.
    for i,ma in enumerate((M.wire,M.hose,M.hose,M.rod,M.hose,M.orange,M.wire)):
        u,v=circle(7)[i]
        def cable(x):return Vector((x,3.648+.018*u,2.525+.017*v+.182*trans(39.298,40.479,x)))
        b.tube([cable(x) for x in np.linspace(37.317,40.738,41)],.008,ma,7)
        if i==0:
            for x in np.linspace(37.359,40.7,22):
                q=cable(x)-Y*.018
                b.cylinder(q-X*.007,q+X*.007,.03,M.hose,10)
            for x in AFT[1:-1]:
                q=cable(x)-Y*.018
                b.cylinder(q-X*.021,q+X*.021,.032,M.steel,12)
                b.beam(q+Y*.018,q+Y*.121,.031,.048,M.web)
    pair(b,cols,'BLG','08  Shoulder lines, terminal banks and drain clips')

def wing_detail(cols):
    b=Batch()
    # Rear pivot wall, bonded access covers and individually secured lids.
    for y in (4.623,5.057,5.533,6.018,6.357):
        x=aft(y)+.913
        z=mix(base(x,y),top(x,y),.51)
        q=Vector((x-.017,y,z));u=Vector((.47,1,0)).normalized();v=Z
        n=v.cross(u)
        r=min(.112,(top(x,y)-base(x,y))*.33)
        b.cylinder(q,q+n*.025,r*1.22,M.strap,26)
        b.cylinder(q+n*.024,q+n*.037,r*1.17,M.cast,26)
        b.cylinder(q+n*.036,q+n*.041,r*.764,M.web,26)
        for i,j in circle(8):bolt(b,q+n*.037+(u*i+v*j)*r*.987,n,.006)
        b.box(q+n*.041,(.032,.04,.04),M.steel,.007,seg=1)
    for t in (0,1,2):
        def p(y):
            x=aft(y)+.771
            return Vector((x,y,base(x,y)+.082+t*.047))
        b.tube([p(y) for y in np.linspace(4.427,6.537,32)],.012,(M.cast,M.rod,M.hose)[t],9)
        for y in (4.694,5.153,5.697,6.133,6.491):
            q=p(y);d=(p(y+.02)-p(y-.02)).normalized()
            b.cylinder(q-d*.022,q+d*.022,.018,M.green if t==0 else M.steel,10)
            if t==1:
                b.box(q-X*.026,(.017,.039,.159),M.cast)
                for k in (-1,1):
                    b.box(q+X*.054+Z*.068*k,(.174,.03,.016),M.rib)
                    bolt(b,q-X*.034+Z*.068*k,-X)
    # Extended lock indication cable and paired flex pipes to the ram.
    for j in range(2):
        y=4.573+.136*j
        x=front(y)+.115
        hose(b,[(x,y,base(x,y)+.201+.054*j),(x+.093,y,3.265+.075*j),
                (x+.089,y,3.486+.075*j),(31.844,y,3.59+.053*j),
                (31.991,4.718+.054*j,3.496)],.013,M.hose)
    for t in (-1,1):
        p=Vector((33.248+t*.251,4.416,3.098))
        b.box(p,(.139,.083,.15),M.web,.017,seg=1)
        b.cylinder(p-Y*.039,p-Y*.073,.054,M.cast,20)
        bolt(b,p-Y*.074,-Y,.031)
    pair(b,cols,'WLG','07  Inspection covers, return tubes and stay fittings')


def build():
    finishes()
    root=collection('Main gear bays')
    for key,kind,makers in (('BLG','body',(body_shell,body_mount,body_doors,body_services,body_runs)),
                            ('WLG','wing',(wing_box,wing_mount,wing_pocket,wing_services,wing_detail))):
        cols=[collection(key+'–'+s+'  •  '+kind+' gear bay',root) for s in ('R','L')]
        for maker in makers:maker(cols)
    return root
