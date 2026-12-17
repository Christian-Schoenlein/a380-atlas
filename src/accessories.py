"""Exhibition model of the exposed Trent 970 fan case. Local X runs aft.
Positions for the large units follow AC 5-4-8 and ATA 72/73. Individual
fittings, pipes and label artwork are visual interpretations. See qa/accessories.txt.
"""
from pathlib import Path
from math import sin, cos, pi, tau, radians, atan2
from types import SimpleNamespace
import bpy
from mathutils import Matrix, Vector as V
import machinery as m
import studio as st

X,Y,Z=m.X,m.Y,m.Z
B=-pi/2
P=m.circular
M=SimpleNamespace()
ART=Path(__file__).resolve().parents[1]/'assets'/'accessories'
def materials():
    for key,c,r,f in (
        ('cast','b9b8ae',.42,.51), ('cream','d3cfc0',.38,.49),
        ('dark','4d5053',.48,.61), ('case','968e82',.34,.83),
        ('skin','b4b1a9',.32,.81), ('steel','c4c6c5',.25,.84),
        ('hot','958775',.38,.74), ('foil','c7beb0',.42,.83),
        ('nickel','dddeda',.21,.88), ('zinc','b6a06b',.32,.64),
        ('rubber','212224',.62,.02), ('black','151712',.43,.30),
        ('red','bb3120',.30,.26), ('orange','bb4e24',.56,.04),
        ('white','ded6bd',.38,.15), ('blue','2b5883',.36,.62),
        ('yellow','edb322',.36,.12), ('green','40935f',.36,.15),
        ('amber','c17729',.19,.28), ('lens','a8c0be',.15,.42)):
        noise=(265,.24,.00053,.15) if key in ['cast','cream','case'] else (69,.18,.00065,.14) if key in ['foil','skin','hot'] else None
        setattr(M,key,st.mat('Trent • '+key,c,r,f,noise=noise))
    for key in ('control','fuel','drive','filter','oil','hot','vfg','level'):
        setattr(M,'tag_'+key,st.imgmat('Trent • plate '+key,ART/(key+'.png'),rough=.37,metal=.28))
    for key,c in [('loom','484a4b'),('braid','c8c0b1')]:
        existing=bpy.data.materials.get('Trent • '+key)
        if existing and any(n.type=='TEX_IMAGE' for n in existing.node_tree.nodes):
            setattr(M,key,existing)
            continue
        ma=st.mat('Trent • '+key,c,.47,.54)
        nt=ma.node_tree; link=nt.links.new
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(ART/'weave.png'),check_existing=True)
        tex.location=(-680,120)
        blend=nt.nodes.new('ShaderNodeMixRGB');blend.blend_type='MULTIPLY'
        blend.inputs[0].default_value=.88;blend.inputs[1].default_value=ma.diffuse_color
        blend.location=(-295,240)
        b=nt.nodes.new('ShaderNodeBump');b.location=(-295,-66)
        b.inputs['Strength'].default_value=.44;b.inputs['Distance'].default_value=.00055
        bs=nt.nodes['Principled BSDF']
        link(tex.outputs[0],blend.inputs[2]);link(blend.outputs[0],bs.inputs['Base Color'])
        link(tex.outputs[0],b.inputs['Height']);link(b.outputs[0],bs.inputs['Normal'])
        setattr(M,key,ma)

def N(a):return P(0,1,a)
def T(a):return N(a+pi/2)
def R(a):return Matrix.Rotation(a,3,'X')
def bolt(g,p,d,r=.007,metal=None,washer=True):
    if washer:g.cylinder(p-d*r*.13,p+d*r*.23,r*1.35,M.dark,10)
    g.cylinder(p+d*r*.11,p+d*r*.90,r,metal or M.nickel,6)
def flange(g,p,d,r,n=8,ma=None):
    g.cylinder(p-d*.008,p+d*.006,r,ma or M.cast,36)
    u,v,_=st.frame(d)
    for c,s in st.circle(n):
        pos=p+(u*c+v*s)*(r-.011)
        bolt(g,pos+d*.006,d,min(.007,r*.08),M.zinc,False)

def tag(g,key,p,w,h,u=X,v=Z):
    d=u.cross(v)
    g.poly([p+u*(x*w*.5)+v*(y*h*.5) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]],
           getattr(M,'tag_'+key),uv=[(0,0),(1,0),(1,1),(0,1)])
    for k in (-1,1):
        a=p+u*(w*.525*k)
        g.cylinder(a-d*.002,a+d*.001,.0025,M.dark,8)

def plug(g,p,d,r=.017,k=None):
    g.cylinder(p-d*.006,p+d*r*.46,r*1.4,M.dark,16)
    g.cylinder(p+d*r*.42,p+d*r*1.38,r*1.24,k or M.zinc,6)
    g.cylinder(p+d*r*1.37,p+d*r*1.78,r*.94,M.steel,16)
    g.cylinder(p+d*r*1.74,p+d*r*1.97,r*.78,k or M.dark,12)

def seat(g,p,r):
    """Raised cast port with a spigot seated into the shield."""
    a=atan2(p.z,p.y)
    d=N(a)
    h=max(1.548,min(1.624,1.56+(p.x-2.116)*.042))
    q=P(p.x,h,a)
    g.cylinder(q-d*.003,p+d*r*.42,r,M.cast,14)
    g.cylinder(q,q+d*.015,r*1.52,M.case,12)
    g.cylinder(p+d*r*.42,p+d*r*.72,r*.91,M.zinc,6)
    g.cylinder(p+d*r*.72,p+d*r*.82,r*.54,M.dark,10)

def line(g,points,r,ma=None,clips=(),ends=True,sub=4,n=10):
    pts=m.catmull(points,sub) if sub else points
    ma=ma or M.steel
    start=len(g.f)
    g.tube(pts,r,ma,n)
    if ma in (M.loom,M.braid):
        # UV follows actual length and parallel transport around each bend.
        a=0
        for i,(p,q) in enumerate(zip(pts,pts[1:])):
            b=a+(p-q).length/(tau*r)
            for j in range(n):
                u=j/n;v=(j+1)/n
                g.uvs[start+i*n+j]=[(u,a),(v,a),(v,b),(u,b)]
            a=b
    if ends:
        for i,j in [(0,1),(-1,-2)]:
            p=pts[i];d=(pts[j]-p).normalized()
            g.cylinder(p-d*r*.3,p+d*r*.55,r*1.62,M.dark,14)
            g.cylinder(p+d*r*.52,p+d*r*1.64,r*1.53,M.zinc if ma!=M.loom else M.steel,6)
            g.cylinder(p+d*r*1.60,p+d*r*2.39,r*1.25,M.nickel,12)
    for u in clips:
        i=max(1,min(len(pts)-2,round(u*(len(pts)-1))))
        p=pts[i]; d=(pts[i+1]-pts[i-1]).normalized()
        g.cylinder(p-d*.014,p+d*.014,r+.003,M.rubber,10)
        g.cylinder(p-d*.009,p+d*.009,r+.0055,M.skin,12)
    return pts

def shell(g,profile,ma,n=128,arc=None):
    angles=m.circle(n) if arc is None else m.span(*arc,n)
    g.grid([[P(x,r,a) for a in angles] for x,r in profile],ma,arc is None)
def barrel(g,p,d,profile,ma,n=36):
    u,v,_=st.frame(d)
    g.grid([[p+d*x+(u*c+v*s)*r for c,s in st.circle(n)] for x,r in profile],ma,True,cap=True)
def box(g,a,x,r,dims,ma,h=.005):
    g.box(P(x,r,a),dims,ma,h,R(a),seg=1)

def drum():
    g=st.Batch()
    # Fan-cowl landing rails, front containment ribs and segmented heat blankets.
    for x,s,r in [(1.638,1,1.545),(3.768,-1,1.616)]:
        cut=(pi/2+.25,pi/2+tau-.25) if s<0 else None
        shell(g,[(x,r),(x,1.858),(x+.012*s,1.878),(x+.031*s,1.878),
                 (x+.038*s,1.85),(x+.055*s,r)],M.case,arc=cut)
        shell(g,[(x+.010*s,1.871),(x+.013*s,1.889),(x+.035*s,1.889),(x+.039*s,1.875)],M.rubber,arc=cut)
        for t in m.circle(68):
            if cut and abs(t-pi/2)<.25:continue
            bolt(g,P(x+.039*s,1.803,t),X*s,.008)
    for x,r in [(1.70,1.552),(1.803,1.554),(1.911,1.555),(2.064,1.576),(2.174,1.596),(2.654,1.609),(3.63,1.644)]:
        shell(g,[(x-.023,r-.022),(x-.012,r-.004),(x-.009,r),(x+.009,r),(x+.012,r-.004),(x+.023,r-.022)],M.steel,arc=(pi/2+.198,pi/2+tau-.198) if x>3 else None)
    for i,(x1,x2,r1,r2) in enumerate([(1.69,1.94,1.545,1.545),(2.174,2.646,1.57,1.59),(2.67,2.81,1.592,1.600),(2.86,3.49,1.602,1.626),(3.553,3.699,1.627,1.632)]):
        for j in range(12):
            a=tau*j/12;b=a+pi/6
            if x1>2.8 and j==2:b-=.195
            if x1>2.8 and j==3:a+=.195
            shell(g,[(x1,r1-.006),(x1+.005,r1),(x2-.006,r2),(x2,r2-.006)],
                  (M.foil if i==3 else M.skin) if (j+i)%3 else M.case,14,(a+.001,b-.001))
            g.cylinder(P(x1,r1,a),P(x2,r2,a),.0035,M.dark,6)
    for x,r in [(2.193,1.577),(3.615,1.637)]:
        for a in m.circle(96):
            if x>3 and abs(a-pi/2)<.198:continue
            bolt(g,P(x,r,a),N(a),.007,M.zinc,False)
    return g

def oil():
    g=st.Batch()
    # LH in the reference detail is aft, here +X. The filler sits forward
    # of the narrow sight plate. Both share the tank's outer tangent plane.
    for x in [2.529,2.958]:
        g.box((x,1.632,.116),(.075,.12,.554),M.dark,.013,seg=1)
        for z in (-.189,.416):
            g.box((x,1.694,z),(.070,.155,.066),M.cast,.012,seg=1)
            bolt(g,V((x,1.77,z)),Y,.012)
    g.box((2.745,1.724,.094),(.492,.211,.598),M.cream,.067,seg=4)
    g.box((2.748,1.724,.189),(.503,.219,.299),M.cream,.057,seg=3)
    g.box((2.745,1.725,.026),(.497,.215,.024),M.cast,.011)
    for x in (2.564,2.732,2.910):
        g.box((x,1.807,.35),(.014,.048,.095),M.cast,.006,seg=1)
    for x,r in [(2.734,.098),(2.882,.066)]:
        flange(g,V((x,1.712,.399)),Z,r,7)
        g.cylinder((x,1.712,.405),(x,1.712,.425),r*.68,M.cream,28)
    p=V((2.652,1.835,.191))
    barrel(g,p,Y,[(-.037,.123),(.000,.114),(.009,.10),(.015,.085)],M.cast)
    flange(g,p+Y*.018,Y,.085,4,M.steel)
    g.cylinder(p+Y*.024,p+Y*.029,.065,M.rubber,40)
    barrel(g,p,Y,[(.029,.056),(.038,.054),(.047,.048),(.049,.041)],M.nickel)
    g.box(p+Y*.059,(.069,.023,.023),M.red,.007,Matrix.Rotation(.69,3,'Y'))
    for i in range(14):
        t=i/13
        q=p+V((.029+.061*t,.056-.046*t,-.025-.10*t))
        g.ring(q,(X if i%2 else Y),.0062,.0014,M.nickel,10,5)
    g.cylinder(p+V((.091,.006,-.126)),p+V((.091,.027,-.126)),.008,M.steel,12)
    a=V((2.885,1.836,.131))
    for y,w,h,ma in [(.0,.075,.298,M.dark),(.006,.069,.29,M.steel)]:
        g.box(a+Y*y,(w,.014,h),ma,.006)
        for s in (-1,1):
            q=a+Z*h*.487*s
            g.cylinder(q+Y*(y-.007),q+Y*(y+.007),w*.5,ma,24)
    tag(g,'level',a+Y*.0136,.064,.276,-X)
    g.box(a+Y*.014,(.012,.003,.230),M.black,.001)
    g.box(a+Y*.015,(.008,.003,.222),M.lens,.001)
    g.box(a+Y*.016-Z*.020,(.007,.003,.182),M.amber,.001)
    for s in (-1,1):
        for t in m.span(-.143,.143,8):
            bolt(g,a+V((.031*s,.014,t)),Y,.0036,M.steel,False)
    tag(g,'oil',V((2.653,1.830,-.073)),.156,.065,-X)
    # Aft scavenge filter bowl & pressure switch.
    q=V((3.113,1.721,.187))
    g.box(q,(.203,.163,.131),M.cast,.025)
    flange(g,q-Z*.061,-Z,.10,8)
    barrel(g,q,-Z,[(.064,.084),(.084,.088),(.112,.084),(.276,.084),(.295,.079),(.313,.063),(.317,.039)],M.skin)
    plug(g,q-Z*.316,-Z,.018)
    plug(g,q+Y*.082,Y,.027,M.zinc)
    plug(g,q+Z*.064,Z,.021,M.blue)
    tag(g,'filter',q+V((0,.083,.045)),.10,.041,-X)
    for z in (.03,.227):
        g.cylinder((2.967,1.708,z),(3.066,1.708,z),.035,M.cast,20)
    line(g,[V(t) for t in [(2.734,1.712,.419),(2.734,1.715,.472),(2.809,1.735,.497),(2.971,1.744,.456),(3.078,1.731,.381),(3.111,1.721,.278)]],.016,M.braid,[.48])
    line(g,[V(t) for t in [(2.882,1.712,.425),(2.88,1.705,.495),(2.82,1.681,.555),(2.633,1.663,.598),(2.53,1.653,.624),(2.475,1.619,.745),(2.458,1.54,.881),(2.433,1.408,.99)]],.0145,M.steel,[.5,.84])
    seat(g,V((2.433,1.408,.99)),.024)
    line(g,[V(t) for t in [(2.582,1.82,.1),(2.582,1.865,.087),(2.578,1.865,.029),(2.503,1.853,-.061),(2.478,1.806,-.257),(2.514,1.731,-.368),(2.58,1.693,-.439)]],.009,M.hot,[.61])
    return g

def heat_exchangers():
    g=st.Batch()
    # RH combined fuel/oil unit and LP filter.
    a=-.298
    p=P(2.712,1.743,a)
    for x in (2.556,2.899,3.126):
        box(g,a,x,1.642,(.069,.106,.23),M.dark,.015)
    barrel(g,p,X,[(-.213,.065),(-.193,.089),(-.167,.098),(.139,.099),(.179,.091),(.191,.052)],M.cast)
    for x in (-.166,.021,.149):flange(g,p+X*x,X,.11,10)
    for i in range(10):
        q=p+N(a+tau*i/10)*.098
        g.cylinder(q-X*.157,q+X*.137,.005,M.skin,7)
    for dx in [-.191,.191]:plug(g,p+X*dx,X*(1 if dx>0 else -1),.027)
    t=T(a);d=N(a)
    for x in (2.642,2.808):
        pos=P(x,1.741,a)
        g.cylinder(pos+t*.08,pos+t*.364,.028,M.steel,16)
        g.cylinder(pos+t*.26,pos+t*.317,.037,M.zinc,6)
        g.cylinder(pos+t*.309,pos+t*.357,.041,M.cast,20)
        g.cylinder(pos+t*.104,pos+t*.141,.039,M.zinc,6)
    box(g,a,2.722,1.842,(.165,.019,.081),M.skin)
    tag(g,'fuel',P(2.722,1.852,a),.139,.058,-X,t)
    q=P(3.128,1.753,a)
    barrel(g,q,t,[(-.194,.058),(-.171,.082),(-.105,.09),(.098,.09)],M.cream)
    flange(g,q+t*.089,t,.107)
    g.box(q+t*.132,(.225,.17,.093),M.cast,.019,R(a))
    plug(g,q-t*.194,-t,.024)
    plug(g,q+t*.129+d*.085,d,.028,M.blue)
    line(g,[p+X*.19,p+X*.262,p+X*.311+t*.056,q+t*.127-X*.098],.024,M.steel)
    # LH VFG oil cooler box, return header and matrix.
    a=pi+.22
    n=N(a);t=T(a)
    box(g,a,3.034,1.68,(.466,.139,.338),M.case,.026)
    box(g,a,3.034,1.742,(.40,.029,.29),M.black)
    for i in range(28):
        box(g,a,2.845+.014*i,1.761,(.004,.012,.279),M.skin,0)
    for s in (-1,1):
        for x in (2.84,3.225):
            bolt(g,P(x,1.77,a)+t*.16*s,n,.008)
        g.cylinder(P(2.90,1.744,a)+t*.18*s,P(3.162,1.744,a)+t*.18*s,.039,M.cast,20)
        seat(g,P(3.245+s*.060,1.813,a+.998),.017)
        line(g,[P(2.913,1.744,a)+t*.18*s,P(2.75,1.75,a)+t*.18*s,
                P(2.716+s*.049,1.757,a+.153),P(2.713+s*.056,1.751,a+.329),
                P(2.735+s*.038,1.749,a+.581),P(2.788+s*.047,1.791,a+.750),
                P(2.886+s*.059,1.804,a+.828),P(3.167+s*.051,1.805,a+.897),
                P(3.245+s*.060,1.813,a+.998)],.0155,M.steel,[.45,.70,.85])
    for h in [-.078,.078]:
        g.cylinder(P(2.814,1.772,a)+t*h,P(3.25,1.772,a)+t*h,.006,M.dark,8)
    return g

def control():
    g=st.Batch()
    a=pi-.532
    d=N(a);t=T(a)
    for x in (2.572,3.233):
        for s in (-1,1):
            p=P(x,1.618,a)+t*.251*s
            g.cylinder(p-d*.045,p+d*.078,.045,M.cast,16)
            g.cylinder(p+d*.072,p+d*.12,.036,M.rubber,14)
            bolt(g,p+d*.119,d,.016)
    box(g,a,2.900,1.706,(.665,.036,.545),M.skin,.016)
    for i,x in enumerate((2.748,3.052)):
        p=P(x,1.766,a)
        box(g,a,x,1.772,(.297,.111,.56),M.cast,.018)
        box(g,a,x,1.829,(.295,.009,.547),M.dark,.004)
        box(g,a,x,1.84,(.291,.017,.544),M.cream,.007)
        for s in (-1,1):
            for h in m.span(-.244,.244,5):
                bolt(g,p+X*s*.13+t*h+d*.083,d,.006)
        for j in range(13):
            box(g,a,x-.097+.016*j,1.859,(.006,.026,.29),M.cast,.002)
        tag(g,'control',p+d*.083-t*.217,.166,.069,X,-t)
        for s in (-1,1):
            g.box(p+X*s*.061+t*.211+d*.086,(.088,.016,.047),M.dark,.005,R(a),seg=1)
            for k in range(7):
                g.cylinder(p+X*(s*.061+.01*(k-3))+t*.197+d*.095,p+X*(s*.061+.01*(k-3))+t*.225+d*.095,.003,M.nickel,7)
        for s in (-1,1):
            xx=2.422 if not i else 3.424
            box(g,a+s*.502,xx,1.642,(.134,.099,.085),M.dark,.013)
            for j in range(3):
                x0=x+(j-1)*.091
                q=P(x0,1.766,a)+s*t*.275
                g.cylinder(q,q+t*s*.051,.032,M.dark,14)
                g.cylinder(q+t*s*.015,q+t*s*.041,.034,M.zinc,12)
                g.cylinder(q+t*s*.049,q+t*s*.074,.024,M.black,14)
                endx=(2.391 if not i else 3.393)+.031*j
                line(g,[q+t*s*.067,q+t*s*(.111+j*.028),
                        P(x0+(i-.5)*.136,1.786,a+.252*s),
                        P(endx,1.756,a+(.293+.022*j)*s),
                        P(endx,1.70,a+s*.379),P(endx,1.663,a+s*.51)],.011+j*.0015,M.loom,[.22,.69])
    # Cast junction box with latched cover and pressure connections.
    a=pi-.010
    box(g,a,2.792,1.692,(.316,.15,.198),M.cast,.025)
    box(g,a,2.792,1.775,(.299,.022,.184),M.dark,.006)
    box(g,a,2.792,1.789,(.29,.012,.175),M.cast,.005)
    for k in range(3):
        q=P(2.706+k*.086,1.79,a)
        plug(g,q,N(a),.024,M.blue if k==1 else M.zinc)
    for s in (-1,1):
        for k in (-1,1):
            bolt(g,P(2.792+.12*k,1.794,a)+T(a)*s*.070,N(a),.006)
    return g

def gearbox():
    g=st.Batch()
    # One curved casting across the underside, with scalloped lips, radial
    # stiffeners and relieved webs around the circular drive pads.
    def profile(x,offset):
        angles=m.span(-.434,.434,84)
        def limits(t,side):
            v=cos((t+.33)*tau/.165)
            return P(x,1.765+side*(.110+.011*v+offset),B+t)
        return [limits(t,-1) for t in angles]+[limits(t,1) for t in reversed(angles)]
    g.grid([profile(x,t) for x,t in [(2.679,-.006),(2.692,.009),(2.73,.009),(2.744,0),(2.932,0),(2.945,.013),(2.963,.013),(2.977,0)]],M.cast,True,cap=True)
    for a in m.span(-.414,.414,19):
        for x,s in [(2.683,-1),(2.975,1)]:
            p=P(x,1.853,B+a)
            bolt(g,p,s*X,.008,M.zinc)
        box(g,B+a,2.829,1.874,(.211,.035,.012),M.cast)
    for a in [-.38,-.146,.163,.376]:
        box(g,B+a,2.832,1.646,(.178,.128,.071),M.skin,.018)
        p=P(2.859,1.893,B+a)
        plug(g,p,N(B+a),.014)
    box(g,B,2.838,1.895,(.191,.014,.091),M.skin,.005)
    tag(g,'drive',P(2.838,1.903,B),.157,.065,-X,Y)
    for s in (-1,1):
        a=B+s*.418
        box(g,a,2.816,1.785,(.316,.195,.11),M.cast,.032)
        for z in (-.062,.062):
            for x in (2.70,2.93):
                bolt(g,P(x,1.788+z,a)+T(a)*s*.055,T(a)*s,.01)
    return g

def units():
    g=st.Batch()
    # Front face. Two hydraulic pumps, alternator and the pneumatic starter.
    for a,l,r in [(.313,.326,.079),(.166,.326,.079),(-.013,.231,.074),(-.244,.412,.115)]:
        a+=B
        p=P(2.677,1.755,a)
        d=N(a);t=T(a)
        flange(g,p,-X,r+.016,10)
        starter=a<B-.1
        barrel(g,p,-X,[(.006,r*.81),(.065,r*.81),(.086,r),(.67*l,r),(.72*l,r*.93),
                       (.78*l,r*.77),(.89*l,r*.66),(l,r*.60)],M.case if starter else M.cast)
        for h in (.09,l*.675):
            g.ring(p-X*h,X,r,.006,M.steel,28,6)
        for j,(c,s) in enumerate(st.circle(16 if starter else 8)):
            q=p+(d*c+t*s)*r
            g.cylinder(q-X*.081,q-X*l*.68,.005,M.cream,7)
            if j%2==0:bolt(g,q-X*.085,X,.005,M.zinc,False)
        if starter:
            g.ring(p-X*.19,X,r,.005,M.cast)
            g.cylinder(p-X*.293,p-X*.313,.104,M.steel,28)
            g.cylinder(p-X*.386,p-X*.517,.067,M.hot,28)
            g.cylinder(p-X*.401,p-X*.421,.077,M.nickel,28)
            q=p-X*.141+d*.114
            g.box(q,(.067,.032,.102),M.cast,.006,R(a))
            g.box(q+d*.017,(.014,.005,.078),M.black,.002,R(a))
            g.box(q+d*.020,(.009,.004,.046),M.amber,.001,R(a))
            for s in (-1,1):
                for k in (-1,1):bolt(g,q+X*.025*s+t*.042*k+d*.016,d,.004)
            plug(g,q+X*.06+d*.005,d,.016)
        else:
            plug(g,p-X*l,-X,.032)
            for h in [.135,.196]:
                q=p-X*h+d*(r-.004)
                plug(g,q,d,.018,M.zinc if h>.15 else M.steel)
    # Aft face. VFG, bevel box, oil pump stack, centrifugal breather and HMU.
    for offset,l,r in [(-.303,.503,.115),(-.132,.20,.076),(.005,.404,.098),(.147,.215,.071),(.313,.409,.103)]:
        a=B+offset
        p=P(2.979,1.765,a)
        d=N(a);t=T(a)
        flange(g,p,X,r+.013,10)
        barrel(g,p,X,[(.01,r*.79),(.067,r*.76),(.078,r),(.78*l,r),
                      (.86*l,r*.91),(.935*l,r*.89),(l,r*.66)],M.cast if offset>=0 else M.case)
        for h in (.089,.739*l):
            g.ring(p+X*h,X,r,.005,M.nickel,28,6)
        for j,(c,s) in enumerate(st.circle(10)):
            q=p+(d*c+t*s)*r
            g.cylinder(q+X*.08,q+X*.757*l,.004,M.skin,6)
            bolt(g,q+X*.757*l,X,.006,M.zinc,False)
        if offset<-.26:
            q=p+X*.265+d*.072
            g.box(q,(.353,.103,.188),M.cast,.028,R(a))
            tag(g,'vfg',q+d*.052,.13,.054,-X,t)
            flange(g,p+X*.469,X,.108,10)
            plug(g,p+X*.51,X,.026)
            q+=d*.055+X*.119
            g.box(q,(.04,.008,.089),M.red,.003,R(a))
            g.box(q+d*.005,(.04,.003,.05),M.green,0,R(a))
            g.box(q+d*.009,(.014,.006,.076),M.amber,.003,R(a))
            for k in (-1,1):plug(g,p+X*.291+t*.102*k,t*k,.021)
        elif offset>.25:
            g.box(p+X*.425,(.201,.20,.223),M.case,.027,R(a))
            for h in (-.058,.058):
                for k in (-1,1):plug(g,p+X*(.43+h)+d*.102+t*.061*k,d,.019)
        elif offset==.005:
            for i in range(6):
                q=p+X*(.107+.036*i)
                g.ring(q,X,.099,.005,M.steel,24,5)
                plug(g,q+d*.096,d,.013)
        else:plug(g,p+X*l,X,.026)
    return g

def looms():
    g=st.Batch()
    # Fan-case loom combs. The two sides have different break-outs.
    for side in (-1,1):
        angle=lambda h:h if side==1 else pi-h
        for aft in (False,True):
            x0=3.377 if aft else 2.227
            count=5 if aft else 7
            hs=m.span(-1.06,1.255,37)
            def route(h,j):
                ramp=.5+.5*sin(max(-pi/2,min(pi/2,(h-.105)*11)))
                x=x0+j*.029+(-.042 if aft else -.058)*ramp
                r=(1.68 if aft else 1.636)+.027*cos(2*h)
                if h<-.80:x+=(h+.80)*(-.58 if aft else .71)
                return P(x,r,angle(h))
            for j in range(count):
                pts=[route(h,j) for h in hs]
                for end,h,sgn in [(0,hs[0],-1),(-1,hs[-1],1)]:
                    p=pts[end]
                    pts.insert(0 if end==0 else len(pts),P(p.x,1.64 if aft else 1.607,angle(h+sgn*.055)))
                line(g,pts,.0095 if j%3 else .011,M.loom if j%4 else M.braid,sub=1,n=8)
                for k in (3,10,19,26,34):
                    q=pts[k];d=(pts[k+1]-pts[k-1]).normalized()
                    g.cylinder(q-d*.013,q+d*.013,.012,M.white if (j+k)%5 else M.yellow,8)
            for i,h in enumerate(m.span(-1.03,1.236,14)):
                a=angle(h)
                d=N(a)
                q=route(h,(count-1)*.5)
                r=q.dot(d)
                w=count*.029
                box(g,a,q.x,r-.019,(w+.054,.013,.043),M.case,.003)
                box(g,a,q.x,r+.016,(w+.051,.008,.024),M.skin,.002)
                for s in (-1,1):
                    p=q+X*s*(w+.025)*.5
                    g.cylinder(p-d*.073,p+d*.020,.009,M.cast,10)
                    bolt(g,p+d*.019,d,.007)
            for h in (-1.112,1.307):
                box(g,angle(h),route(1.255 if h>0 else -1.06,(count-1)/2).x,1.622 if aft else 1.591,(count*.029+.046,.098,.088),M.dark,.011)
        for k in range(3):
            a=angle(.87+k*.059)
            q=P(2.813,1.68,a)
            box(g,a,q.x,1.646,(.243,.084,.085),M.cast,.012)
            plug(g,q,N(a),.019)
            for s in (-1,1):
                line(g,[q+X*.119*s,q+X*.19*s,P(2.813+.284*s,1.737,a),P(2.813+.405*s,1.725,a+.065*s),P(2.813+.55*s,1.672,a+.11*s)],.011,M.loom,[.41])
    return g

def fluids():
    g=st.Batch()
    # Starter duct, broad articulated elbows and band joints, left side.
    path=[(2.183,1.755,-1.327),(2.064,1.763,-1.327),(1.96,1.775,-1.259),(1.928,1.78,-1.129),
          (1.927,1.78,-.794),(1.915,1.778,-.702),(1.851,1.766,-.593),(1.847,1.764,-.471),
          (1.846,1.764,-.04),(1.851,1.764,.078),(1.888,1.77,.16),(1.895,1.774,.284),
          (1.89,1.773,.64),(1.884,1.767,.993),(1.903,1.747,1.139),(1.976,1.72,1.209),
          (2.169,1.716,1.235),(2.534,1.711,1.242),(2.724,1.705,1.257),(2.831,1.682,1.293)]
    duct=line(g,[P(x,r,pi-h) for x,r,h in path],.059,M.hot,[],False,5,20)
    for k in [4,17,28,40,52,61,73,81,91]:
        q=duct[k];d=(duct[k+1]-duct[k-1]).normalized()
        g.cylinder(q-d*.021,q+d*.021,.065,M.case,24)
        for s in (-1,1):g.ring(q+d*s*.019,d,.065,.004,M.nickel,24,5)
        v=V((0,q.y,q.z)).normalized()
        g.cylinder(q-v*.06,X*q.x+v*(1.553 if q.x<2 else 1.597),.028,M.cast,10)
        g.cylinder(q+v*.063-d*.029,q+v*.063+d*.025,.011,M.steel,10)
    tag(g,'hot',P(1.85,1.825,pi),.096,.04)
    seat(g,duct[-1],.067)
    for s in (-1,1):
        a=B-.31+s*.09
        # Starter valve controls lead back to the terminal strip.
        seat(g,P(2.353,1.644,a-1.133),.016)
        seat(g,P(2.292,1.766,a),.016)
        line(g,[P(2.292,1.766,a),P(2.15,1.716,a),P(2.127,1.709,a-.184),P(2.061,1.714,a-.539),P(2.0,1.691,a-.798),P(2.117,1.687,a-1.071),P(2.353,1.644,a-1.133)],.011,M.steel,[.33,.74])
    # Larger feed and return tubes on the right, with orange fire sleeves.
    for k in range(4):
        x=1.779+k*.074
        a=B+.166 if k<2 else B+.313
        xp=2.677-(.135 if k%2 else .196)
        h=.026*k
        path=[(xp,1.865,a),(xp,1.882,a+.031),(xp-.055,1.883,a+.087),(x+.136,1.829,a+.136),
              (x,1.781,a+.231),(x,1.753,-.718+h),(x+.017,1.745,-.497+h),
              (x+.167,1.742,-.373+h),(x+.251,1.735,-.243+h),(x+.254,1.728,.097+h),
              (x+.235,1.732,.211+h),(x+.078,1.737,.342+h),(x+.056,1.741,.647+h),
              (x+.065,1.739,.89+h),(x+.118,1.735,.997+h),(x+.248,1.739,1.071+h),
              (2.359,1.752,1.104+h),(2.536,1.746,1.10+h),(2.682,1.724,1.153+h),
              (2.747,1.682,1.235+h)]
        pts=line(g,[P(*q) for q in path],.017 if k<2 else .021,M.steel,[.18,.32,.49,.63,.74,.91],n=12)
        seat(g,pts[-1],.024)
        for j in [13,26,47,63]:
            q=pts[j];d=(pts[j+1]-pts[j-1]).normalized()
            g.cylinder(q-d*.014,q+d*.014,.024,M.orange if k>1 else M.zinc,12)
        if k in (0,2):
            line(g,pts[57:70],.024,M.orange,[.09,.90],False,0)
    # Right-hand lower loom and U-shaped fuel / oil returns.
    for k in range(5):
        h=.034*k
        pts=[(3.393,1.844,B+.337+h),(3.455+.018*k,1.841,B+.369+h),(3.479+.025*k,1.80,-1.058+h),
             (3.446+.027*k,1.78,-.958+h),(3.34+.028*k,1.763,-.911+h),(3.167+.051*k,1.753,-.874+h),
             (3.063+.068*k,1.743,-.783+h),(3.028+.059*k,1.742,-.631+h),(2.977+.057*k,1.737,-.558+h),
             (2.886+.062*k,1.739,-.470+h)]
        seat(g,P(*pts[-1]),.02)
        seat(g,P(*pts[0]),.019)
        line(g,[P(*q) for q in pts],.013 if k%2 else .017,M.braid if k==1 else M.steel,[.23,.57,.84])
    for s in (-1,1):
        for k in range(3):
            h=k*.039
            def pos(x,r,a):return P(x,r,a if s==1 else pi-a)
            pts=[(2.28+.027*k,1.668,-.964),(2.311+.036*k,1.726,-.864),(2.466+.032*k,1.741,-.789+h),
                 (2.728,1.724,-.799+h),(2.87,1.727,-.861+h),(2.942,1.764,-.962+h),(3.03+.032*k,1.752,-1.177+h),
                 (3.108+.037*k,1.743,-1.224+h)]
            seat(g,pos(*pts[-1]),.016)
            seat(g,pos(*pts[0]),.016)
            line(g,[pos(*q) for q in pts],.0125,M.loom if k!=1 else M.braid,[.31,.53,.77])
    return g

def branches():
    g=st.Batch()
    # Hard lines terminating on the aft oil pump stack and underneath the RH
    # fuel assembly. Compression nuts, blanking covers and colour rings.
    for i in range(6):
        x=3.086+.036*i
        path=[(x,1.882,B+.006),(x+.012,1.894,B+.054),(x+.083,1.884,B+.085),
              (3.485+.029*i,1.858,B+.104),(3.487+.029*i,1.829,B+.156),
              (3.484+.029*i,1.824,B+.313),(3.463+.029*i,1.825,B+.483),
              (3.347+.032*i,1.81,B+.594),(3.31+.025*i,1.759,B+.663)]
        pts=line(g,[P(*q) for q in path],.009+.0008*(i%3),M.braid if i==0 else M.steel,[.28,.6,.81])
        seat(g,pts[-1],.015)
        p=pts[12];d=(pts[13]-pts[11]).normalized()
        g.cylinder(p-d*.012,p+d*.012,.013,M.blue if i==2 else M.white,10)
    # Generator oil tubes and power bundle. The return bundle hugs the casing
    # before separating at the cooler.
    for i in range(4):
        x=3.109+i*.068
        a=B-.331
        points=[(x,1.84,a-.033),(x,1.81,a-.12),(x+.047,1.79,a-.20),
                (x+.076,1.775,a-.325),(x+.066,1.758,a-.487),
                (3.361+.038*i,1.753,a-.679),(3.338+.038*i,1.727,a-.819),
                (3.297+.035*i,1.721,a-.981)]
        pts=line(g,[P(*q) for q in points],.011 if i else .015,M.loom if i else M.steel,[.3,.57,.79])
        seat(g,pts[-1],.017)
        seat(g,pts[0],.016)
    # Manifold control tubes with individual compression fittings.
    for h in [-1,1]:
        a=pi-.01
        for i in (-1,0,1):
            p=P(2.792+.086*i,1.71,a)-T(a)*h*.092
            d=-T(a)*h
            plug(g,p,d,.015)
            q=P(2.491+.032*i,1.672,a-.276*h)
            line(g,[p+d*.028,p+d*(.066+.023*i),
                    P(2.729+.086*i,1.724,a-(.131+.02*i)*h),
                    P(2.612+.055*i,1.714,a-(.16+.017*i)*h),
                    P(2.512+.036*i,1.708,a-(.2+.013*i)*h),q],.0075,M.steel,[.50])
            seat(g,q,.012)
    # Pair of red-sleeved cables crossing the generator side. Short exposed
    # braided ends run into the pin housings at each end of the break.
    for i in (-1,1):
        a=pi
        pts=[(2.554+.032*i,1.723,a+.962),(2.444+.03*i,1.73,a+.862),
             (2.425+.027*i,1.735,a+.583),(2.523+.027*i,1.738,a+.379),
             (2.512+.027*i,1.756,a+.127),(2.466+.027*i,1.754,a+.052),
             (2.458+.027*i,1.746,a-.234),(2.438+.027*i,1.732,a-.439),
             (2.469+.027*i,1.724,a-.606),(2.596+.032*i,1.757,a-.714),
             (2.692+.032*i,1.703,a-.829),(2.69+.031*i,1.705,a-.954)]
        q=line(g,[P(*z) for z in pts],.0125,M.loom,[.16,.33,.51,.70,.9])
        line(g,q[28:34],.016,M.orange,[.09,.92],False,0)
        seat(g,q[0],.022);seat(g,q[-1],.018)
    # Raised stainless saddle clamps spanning the four hydraulic tubes.
    for h,base in [(-.572,1.863),(-.148,2.035),(.154,2.029),(.43,1.85),(.802,1.86)]:
        a=h+.035
        r=1.789 if h<-.44 else 1.776
        x=base+.056
        box(g,a,x,r,(.381,.011,.033),M.case,.004)
        for k in (-1,1):
            q=P(x+k*.176,r,a)
            bottom=P(q.x,1.546 if q.x<2 else 1.565,a)
            g.cylinder(q,bottom,.010,M.skin,10)
            g.cylinder(bottom,bottom+N(a)*.039,.021,M.case,12)
            bolt(g,q+N(a)*.004,N(a),.009,M.zinc)
    # Tank sender and small drain lines. The two sensors are independently
    # wired to their respective fore and aft bundles.
    for j in [0,1]:
        x=2.519+j*.463
        q=V((x,1.746,.34))
        plug(g,q,Z,.014)
        pts=[q+Z*.02,q+Z*.083,V((x+.056*(2*j-1),1.767,.519)),
             V((x+.142*(2*j-1),1.722,.534)),V((x+.214*(2*j-1),1.675,.561)),
             V((x+.233*(2*j-1),1.585,.646)),V((x+.249*(2*j-1),1.525,.735))]
        line(g,pts,.0075,M.loom,[.22,.58,.82])
        seat(g,pts[-1],.016)
    for i in range(2):
        pts=[(3.12+i*.045,1.78,.106),(3.156+i*.046,1.79,.187),
             (3.196+i*.046,1.746,.313),(3.173+i*.058,1.742,.55),
             (3.093+i*.068,1.733,.621),(2.967+i*.057,1.716,.653),
             (2.839+i*.057,1.689,.702),(2.799+i*.063,1.672,.792)]
        q=line(g,[P(*z) for z in pts],.009,M.braid if i else M.skin,[.25,.47,.71])
        seat(g,q[-1],.014)
        seat(g,q[0],.014)
    return g


def shields():
    g=st.Batch()
    # Insulation pads between oil pipes and lower fan case, with rolled edges,
    # quilt impressions and face fasteners. All sit behind the pipes.
    for s in (-1,1):
        for j in range(2):
            a=B+s*(.674+.251*j)
            x1=2.428 if s>0 else 2.507
            x2=3.315
            u0=a-.12; u1=a+.12
            def pos(x,u):
                b=(u-u0)/.24
                w=(x-x1)/(x2-x1)
                r=1.622+(x-2.428)*.035+.013*(sin(pi*b*3)*sin(pi*w*6))**2
                return P(x,r,u)
            g.grid([[pos(x,u) for u in m.span(u0,u1,30)] for x in m.span(x1,x2,50)],M.foil)
            for x in (x1,x2):
                g.tube([pos(x,u) for u in m.span(u0,u1,12)],.006,M.case,7)
            for u in (u0,u1):
                g.cylinder(pos(x1,u),pos(x2,u),.005,M.case,7)
            for x in m.span(x1+.02,x2-.02,6):
                for u in [u0+.012,u1-.012]:
                    bolt(g,pos(x,u),N(u),.007,M.skin)
    return g


def build():
    materials()
    root=st.collection('Engine accessories')
    groups=[]
    for number,x,y,z,pitch,yaw in m.ENGINES:
        prefix=f'E{number}  '
        anchor=bpy.data.objects.get(prefix+'19  Fan containment • core casings, flanges and manifolds')
        if anchor:
            rot=anchor.rotation_euler.copy()
            pos=anchor.location.copy()
        else:
            rot=(Matrix.Rotation(radians(yaw),3,'Z')@Matrix.Rotation(radians(pitch),3,'Y')).to_euler()
            pos=V((x,y,z))+rot.to_matrix()@(Z*-.038)
        groups.append((prefix,st.collection(prefix+'17  Fan case • accessories',root),pos,rot))
    for name,make in [
        ('17a  Cowl rails • containment bands and shields',drum),
        ('17b  Oil tank • cap, level and scavenge filter',oil),
        ('17c  Heat exchangers • LP filter and VFG cooler',heat_exchangers),
        ('17d  Electronic engine control • channels A and B',control),
        ('17e  Module 06 • external gearcase and hangers',gearbox),
        ('17f  Starter • alternator, pumps, HMU and generator',units),
        ('17g  Braided harness • saddles and breakouts',looms),
        ('17h  Starter duct • fuel, hydraulic and oil lines',fluids),
        ('17i  External pipework • senders and manifold',branches),
        ('17j  Lower heat shields • quilted panels',shields)]:
        g=make()
        for i,(prefix,coll,pos,rot) in enumerate(groups):
            if i==0:
                ob=g.finish(prefix+name,coll,pos)
                ob.rotation_euler=rot
                ob.data.name='Trent 970 • '+name
            else:
                st.copy(ob,prefix+name,coll,pos,rot)
    # Supersede only machinery.py's stand-in after all four installations exist.
    for prefix,*_ in groups:
        name='17  Accessory drive • fan case equipment and harnesses'
        old=bpy.data.objects.get(prefix+name)
        if old and old.type=='MESH' and old.data.name=='Trent 970 • '+name:
            data=old.data
            bpy.data.objects.remove(old,do_unlink=True)
            if data.users==0:bpy.data.meshes.remove(data)
    return root
