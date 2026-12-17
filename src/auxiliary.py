"""Section 19 and 19.1. Coordinates are distances aft of the nose, metres.
AC 2-12, 5-4-8 and 10-0-0. The internal installation is a visual study.
"""
from studio import *
from section import point, section, surface, angle, mix, half, clamp
from types import SimpleNamespace

A=SimpleNamespace()
X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
V=Vector
# Airbus MFPM 1-5, Section 19. AC 2-12 FR112/117 govern at the cone.
STA=(64770,65405,66040,66675,67310,67945,68580,69260,69940,70620,71300,71810,72320)
RIBS=tuple((s-7330)/1000 for s in STA)
F,B=65.592,68.292
APU=8.22
def palette():
    for k,t,c,r,m in [
        ('mg','Magnesium casting','a19979',.44,.52),('br','Conversion coat','b79a5f',.36,.71),
        ('sl','Duct graphite','54594c',.41,.4),('an','Anthracite','343939',.32,.56),
        ('ca','Load compressor','b1aa98',.32,.77),('sh','Steel jacket','a59f91',.335,.83),
        ('hot','Heat tint','80634c',.413,.73),('rein','Longerons','adb398',.42,.34),
        ('rib','Frame caps','819077',.46,.32),('web','Chromate primer','647460',.432,.33),
        ('blanket','Thermal barrier','b5b4ac',.52,.47),('seal','Silicone','bf5d3b',.48,.13),
        ('grom','Clamp liners','272623',.61,.12),('blue','Hose unions','286890',.28,.55),
        ('gold','Cadmium plate','d4b171',.32,.73),('loom','PTFE','e0dbca',.52,.14),
        ('strap','Conduit bands','793d2a',.51,.27),('h','Hydraulic green','247c67',.4,.15),
        ('yl','Safety ochre','ebae23',.41,.16),('wine','Bottle enamel','952e28',.29,.34)]:
        texture=(142,.28,.0015,.33) if k in ('sh','blanket') else (334,.15,.0005,.13) if k in ('mg','ca','sl') else None
        setattr(A,k,mat('Section 19 • '+t,c,r,m,noise=texture))
    A.labels=imgmat('Section 19 • ID plates',ASSET/'auxiliary/plates.png',rough=.38,metal=.17)

def plate(b,i,p,u,v):
    """Two edge vectors of a face, its front determined by u cross v."""
    x,y=i%3/3,1-i//3/6
    uv=[(x+.001,y-1/6+.001),(x+1/3-.001,y-1/6+.001),(x+1/3-.001,y-.001),(x+.001,y-.001)]
    b.poly([tuple(V(p)+V(u)*a+V(v)*c) for a,c in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],A.labels,uv=uv)
def turn(b,p,axis,pr,m,n=28,cap=True):
    """Axial station, radius, optional material for the interval behind it."""
    u,v,w=frame(axis)
    rr=[u*i+v*j for i,j in circle(n)]
    b.grid([[tuple(V(p)+a*w+r*q) for q in rr] for a,r,*_ in pr],
           lambda i,j:pr[i][2] if len(pr[i])>2 else m,True,cap=cap)
def bolt(b,p,axis,r=.008,m=None):
    a=V(p);w=V(axis)*r
    b.cylinder(a-w*.16,a+w*.18,r*1.35,P.trim,9)
    b.cylinder(a+w*.17,a+w*.99,r,m or P.nickel,6)
def flange(b,p,axis,r,n=16,s=.007):
    u,v,w=frame(axis)
    for i,j in circle(n):bolt(b,V(p)+r*(u*i+v*j),w,s)
def bends(arr,r,steps=4):
    pts=list(map(V,arr));out=[pts[0]]
    for a,c,d in zip(pts,pts[1:],pts[2:]):
        h=min(r,(a-c).length*.45,(d-c).length*.45)
        u=c+unit(a-c)*h;v=c+unit(d-c)*h
        for j in range(steps+1):
            t=j/steps
            out.append(u*(1-t)**2+c*(2*t*(1-t))+v*t*t)
    return out+[pts[-1]]
def union(b,p,w,r,colour):
    w=unit(w)*r
    b.cylinder(p,p+w*1.2,r*1.49,colour,6)
    b.cylinder(p+w*1.2,p+w*2.15,r*1.24,P.nickel,10)
    b.cylinder(p+w*2.15,p+w*2.42,r*1.28,P.trim,10,r)
def hose(b,path,r,m=None,bend=.055,n=9,ends=True,ties=False):
    arr=bends(path,bend,5 if r>.03 else 3)
    b.tube(arr,r,m or P.nickel,n)
    if ends:
        for i,j in [(0,1),(-1,-2)]:union(b,arr[i],arr[j]-arr[i],r,A.blue if r<.019 else A.ca)
    if ties:
        for a,c in zip(arr,arr[1:]):
            if (a-c).length<.115:continue
            u=unit(c-a);p=(c+a)*.5
            b.cylinder(p-u*.008,p+u*.008,r+.0025,A.strap,9)

def rr(x,y,w,h,r,n=5):
    return [(x+sx*(w*.5-r)+r*cos((j+i/n)*pi/2),y+sy*(h*.5-r)+r*sin((j+i/n)*pi/2))
            for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]

def engine(c):
    # Split casting, oil reservoir and the pair of forward generator pads.
    b=Batch()
    profiles=[]
    for x,k in [(66.026,.93),(66.035,.984),(66.05,1),(66.247,1),(66.315,.88),(66.372,.75)]:
        profiles.append([(x,y*k*(1+.2*(z-7.9)),7.91+(z-7.91)*k) for y,z in rr(0,7.91,.854,.598,.132,9)])
    b.grid(profiles,A.mg,True,cap=True)
    b.tube(profiles[2],.009,A.br,8,True)
    b.box((66.183,0,7.698),(.32,.517,.246),A.mg,.079,seg=4)
    turn(b,(66.115,0,7.625),-Z,[(0,.079),(.05,.074),(.073,.051),(.097,.05),(.111,.032),(.185,.032)],A.mg)
    b.cylinder((66.115,0,7.44),(66.115,0,7.413),.025,A.gold,6)
    plate(b,0,(66.025,-.155,7.756),-Y*.158,Z*.079)
    for s in (-1,1):
        p=V((66.14,.197*s,8.052))
        turn(b,p,-X,[(0,.192),(.085,.197),(.134,.19),(.144,.18,A.br),(.16,.18),(.167,.144),(.18,.146)],A.mg,40)
        flange(b,p-X*.161,-X,.166,16,.0084)
        b.ring(p-X*.158,-X,.151,.005,A.gold)
    turn(b,(66.194,0,8.03),-X,[(0,.098),(.174,.096),(.196,.081),(.206,.059,A.br),(.222,.058),(.239,.041)],A.mg)
    flange(b,(65.997,0,8.03),-X,.071,7)
    b.finish('PW980 • Gearbox, drive pads & oil sump',c)
    for s,side in [(-1,'LH'),(1,'RH')]:
        b=Batch();p=V((65.997,.197*s,8.052))
        turn(b,p,-X,[(0,.138),(.021,.148),(.032,.148,A.an),(.037,.135),(.182,.131),(.201,.129,A.an),(.216,.128),
              (.239,.121),(.269,.09),(.306,.057),(.321,.054),(.331,.036)],A.ca,36)
        for d in (.068,.18,.229):b.ring(p-d*X,X,.133 if d<.2 else .122,.004,A.br,30)
        for a,q in circle(12):
            b.cylinder(p-X*.043+(Y*a+Z*q)*.132,p-X*.182+(Y*a+Z*q)*.13,.0045,P.trim,7)
        b.box(p-X*.105+s*Y*.138,(.114,.061,.132),A.an,.014)
        plate(b,1,p-X*.11+s*Y*.169,-X*s*.096,Z*.05)
        for j in range(3):
            y=(.314+.024*j)*s
            hose(b,[(65.899,y,7.991),(65.899,y,7.872-.021*j),(65.947,y,7.602-.021*j),(66.13,y,7.501-.018*j),(66.45,s*.226,7.29-.02*j)],.009,A.loom,.061,ties=True)
        b.finish('PW980 • '+side+' generator & feeders',c)
    b=Batch()
    # Corrosion-resistant toroidal inlet and bolted compressor casing.
    turn(b,(0,0,APU),X,[(66.23,.181),(66.25,.25),(66.304,.291),(66.31,.326),(66.348,.328),
         (66.363,.305),(66.454,.31),(66.49,.409),(66.559,.419)],A.ca,56)
    b.ring((66.416,0,APU),X,.349,.075,A.ca,64,16)
    flange(b,(66.31,0,APU),-X,.315,32,.008)
    for a,q in circle(16):
        d=Y*a+Z*q
        b.beam(V((66.245,0,APU))+d*.17,V((66.329,0,APU))+d*.306,.015,.022,A.mg)
    # Plenum castings curve into the compressor at their lower edge.
    profiles=[]
    for x,z0,w,h,r in [(66.467,8.259,.81,.929,.181),(66.491,8.258,.87,.94,.18),(66.532,8.257,.898,.949,.18),
                         (67.106,8.26,.889,.94,.19),(67.171,8.26,.871,.92,.21),(67.207,8.245,.804,.884,.284)]:
        row=rr(0,z0,w,h,r,9)
        profiles.append([(x,-w*.5,8.739)]+[(x,y,z) for y,z in row[19:31]]+[(x,w*.5,8.739)])
    b.grid(profiles,A.sl)
    b.poly(profiles[0],A.sl,rev=True);b.poly(profiles[-1],A.sl)
    b.grid([[(x,y,z) for x,y in rr(66.837,0,w,h,.064,8)] for z,w,h in
            [(8.218,.586,.703),(8.569,.631,.763),(8.727,.676,.825),(8.749,.704,.851)]],A.an,True,rev=True)
    b.box((66.842,0,8.261),(.66,.799,.12),P.dark,.039)
    turn(b,(66.832,0,8.266),Z,[(0,.307),(.065,.296),(.087,.25),(.101,.133),(.129,.066)],P.trim,36)
    for u,v in circle(27):
        p=V((66.832,0,8.36))
        b.beam(p+(X*u+Y*v)*.095,p+(X*u+Y*v)*.277+(X*v-Y*u)*.103,.011,.036,A.ca,.004)
    for z,r,m in [(8.733,.024,A.an),(8.766,.026,A.seal),(8.79,.011,A.an)]:
        b.tube([(x,y,z) for x,y in rr(66.837,0,.733,.89,.075,8)],r,m,10,True)
    for s in (-1,1):
        for x in (66.535,67.1):
            b.box((x,s*.446,8.275),(.022,.016,.69),A.an,.004,seg=1)
            for z in np.linspace(7.997,8.589,9):bolt(b,(x,s*.454,z),s*Y,.005)
        b.box((66.937,s*.45,8.038),(.219,.025,.115),A.br,.009)
        plate(b,3,(66.937,s*.463,8.038),-X*s*.189,Z*.094)
    b.finish('PW980 • Inlet plenum & centrifugal compressor',c)
    detail(c)
    oil(c)
    jacket(c)
    accessories(c)

def oil(c):
    b=Batch()
    b.box((66.142,-.407,7.838),(.23,.18,.263),A.mg,.034,seg=4)
    for z,r,w,h,m in [(7.966,.018,.207,.142,A.br),(7.98,.016,.185,.126,A.grom),(7.995,.019,.182,.123,P.al)]:
        b.box((66.135,-.413,z),(w,h,r),m,.007)
    b.cylinder((66.212,-.472,7.998),(66.212,-.356,7.998),.011,P.trim,12)
    b.box((66.12,-.414,8.012),(.181,.032,.016),A.yl,.004)
    b.box((66.036,-.414,7.994),(.014,.032,.042),A.yl,.004)
    b.box((66.116,-.494,7.832),(.097,.024,.195),A.an,.011)
    plate(b,17,(66.116,-.507,7.832),-Z*.162,X*.081)
    for dx in [-.043,.043]:
        for z in np.linspace(7.757,7.908,6):bolt(b,(66.116+dx,-.507,z),-Y,.0041)
    turn(b,(66.208,-.427,7.727),-Z,[(0,.04),(.042,.039),(.051,.036),(.157,.036),(.164,.03),(.179,.027)],A.mg)
    b.cylinder((66.208,-.427,7.548),(66.208,-.427,7.529),.021,A.br,6)
    turn(b,(66.044,-.457,7.878),-X,[(0,.022),(.028,.022),(.041,.016)],A.br,12)
    plate(b,11,(66.139,-.413,8.0202),X*.054,Y*.027)
    b.finish('PW980 • Oil fill cap, filter & graduated sight glass',c)

def jacket(c):
    # Gathered seams in the metal fabric, with a folded welt around each bay.
    b=Batch()
    turn(b,(0,0,APU),X,[(67.143,.35),(67.313,.33),(67.398,.316),(67.51,.302),(67.713,.332),
                         (67.865,.33),(67.995,.276),(68.082,.255)],A.hot,44)
    for x,r in [(67.243,.385),(67.312,.391),(67.569,.405),(67.92,.36)]:
        turn(b,(x,0,APU),X,[(-.013,r-.031),(-.009,r),(.009,r),(.013,r-.031)],A.ca,52)
        flange(b,(x+.009,0,APU),X,r-.012,22,.0064)
    for x0,x1,r0,r1,bulge in [(67.32,67.566,.369,.398,.018),(67.57,67.915,.398,.348,.036),
                               (67.92,68.043,.344,.284,.008),(68.334,68.777,.359,.363,.016),
                               (68.789,69.158,.364,.326,.012)]:
        for i in range(8):
            def q(a,t,extra=0):
                theta=pi/4*(i+a)
                puff=sin(a*pi)*sin(t*pi)
                # Finer wrinkles gather into the tucked ends.
                r=mix(r0,r1,t)+bulge*sin(pi*t)+.006*puff+.0021*sin(19*a+6*t+i)*sin(9*t+3*a+i)+extra
                r-=.008*((1-sin(a*pi))**8+(1-sin(t*pi))**7)
                return (mix(x0,x1,t),r*cos(theta),APU+r*sin(theta))
            b.grid([[q(k/14,j/15) for k in range(15)] for j in range(16)],A.sh)
            b.tube([q(0,j/15,.003) for j in range(16)],.005,P.trim,6)
        for x,r in [(x0,r0),(x1,r1)]:b.ring((x,0,APU),X,r-.005,.006,P.nickel,48,6)
    b.finish('PW980 • Quilted turbine lagging & muffler jackets',c)
    b=Batch()
    turn(b,(0,0,APU),X,[(68.025,.267),(68.065,.288),(68.091,.284),(68.126,.31),(68.19,.33),
                         (68.36,.349),(68.818,.345),(69.148,.32),(69.299,.29),(69.46,.281)],A.sh,60)
    for i in range(8):
        b.ring((68.047+i*.014,0,APU),X,.284+.003*i,.009,A.hot,48,7)
    for x,r in [(68.172,.338),(68.247,.347),(68.341,.364),(68.779,.371),(69.16,.33),(69.382,.29)]:
        turn(b,(x,0,APU),X,[(-.019,r-.016),(-.014,r),(.014,r),(.019,r-.016)],P.nickel,56)
        for s in (-1,1):
            b.box((x,s*r,APU),(.053,.03,.076),A.br,.006,seg=1)
            bolt(b,(x,s*(r+.015),APU),s*Y)
    plate(b,12,(68.55,-.393,8.22),X*.136,Z*.068)
    b.finish('PW980 • Expansion joint, exhaust silencer & nozzle adaptor',c)
    # Aft oil cooler face and pipes visible from the LH access hatch.
    b=Batch()
    for y,m,w,h in [(-.37,A.an,.307,.51),(-.406,A.mg,.297,.496),(-.44,P.dark,.255,.449)]:
        b.box((67.82,y,8.145),(w,.066,h),m,.017)
    for x in np.linspace(67.7,67.94,36):b.box((x,-.477,8.145),(.003,.012,.439),A.ca)
    for z in np.linspace(7.948,8.34,6):b.box((67.82,-.478,z),(.249,.012,.004),P.trim)
    for x in (67.687,67.953):
        for z in np.linspace(7.935,8.355,6):bolt(b,(x,-.44,z),-Y,.005)
    for j in range(2):
        hose(b,[(67.79+.065*j,-.396,7.918),(67.79+.065*j,-.397,7.819-.054*j),
                (67.228,-.375,7.799-.054*j),(66.911,-.261,7.654-.041*j),(66.328,-.324,7.625-.03*j),
                (66.22,-.408,7.678-.031*j)],.012,P.nickel,.06,ties=True)
    b.finish('PW980 • Oil cooler, fins & return lines',c)

def accessories(c):
    b=Batch()
    for s in (-1,1):
        for idx,(x,r,z) in enumerate([(66.41,.054,7.76),(66.545,.065,7.689),(66.705,.074,7.687),(66.881,.058,7.722)]):
            y=(.30-.031*idx)*s
            turn(b,(x,y,z),-Z,[(-.122,r*.87),(-.036,r),(-.021,r*1.1,A.br),(0,r*1.1),(.029,r),
                 (.086,r),(.098,r*.7),(.099,r*.37),(.121,r*.37)],A.ca if idx%2 else A.mg,24)
            b.cylinder((x,y,z-.122),(x,y,z-.139),r*.29,A.gold,6)
            b.cylinder((x,y,z+.055),(x,y+s*.081,z+.055),.026,A.br,12)
            hose(b,[(x,y+s*.069,z+.055),(x,y+s*.114,z+.055),(x+.059,y+s*.135,7.698-.042*idx),
                (66.366,y+s*.135,7.666-.035*idx),(66.282,s*(.42-.043*idx),7.699-.036*idx)],.008,P.nickel,.041)
        p=V((66.259,s*.16,8.358))
        turn(b,p,-X,[(0,.073),(.076,.077),(.081,.091),(.092,.091),(.103,.061),(.114,.042),(.135,.03)],A.br)
        flange(b,p-X*.092,-X,.076,10,.005)
        # Sensor branches with aluminium P-clips and blue anodised inserts.
        for j in range(3):
            y=s*(.476+.016*j)
            path=[(66.162,.24*s,8.31-j*.026),(66.116,.38*s,8.292-.053*j),(66.217,y,8.08-j*.026),
                  (66.403,y,7.962-.027*j),(66.652+j*.056,y,7.973-j*.024),
                  (66.75+.081*j,y,8.207+.046*j),(66.638+.16*j,y,8.401+j*.04),
                  (66.78+.117*j,y,8.635-.036*j),(67.11,y,8.67-.061*j),(67.353,s*.31,8.416-.05*j)]
            hose(b,path,.0069 if j<2 else .005,A.loom if j!=1 else A.an,.083,ties=True)
            for x,_,z in path[5:8]:
                b.cylinder((x,s*.44,z),(x,y,z),.015,A.blue,10)
                b.ring((x,y,z),Y,.013,.0035,P.al,12,5)
        for j in range(3):
            hose(b,[(66.448,.42*s,8.105+j*.036),(66.447,s*.485,8.091+j*.041),
              (66.456+.029*j,s*.519,7.783),(66.611+.016*j,s*.5,7.673-.031*j),
              (67.145,s*.363,7.612-.035*j),(67.411,s*.351,7.84-.032*j),
              (67.512,s*.243,7.917-.021*j)],.009 if j<2 else .013,P.nickel if j!=1 else A.grom,.077,ties=True)
    b.finish('PW980 • Pump stack, scavenge manifold & instrument looms',c)

def polar(x,t,s,d=.024):
    _,y,z=point(x,t,s)
    return V((x,y-s*d*cos(t),z-d*sin(t)))
def ducting(c):
    b=Batch()
    # Transition from a rectangular seal into the upper-right intake housing.
    # Each station carries an orthonormal pair spanning the duct.
    rows=[]
    for x,y,z,w,h,a,q in [
        (66.837,0,8.782,.704,.85,0,0),(66.837,0,8.824,.703,.85,0,0),
        (66.817,.014,8.897,.67,.839,11,8),(66.748,.064,8.969,.621,.795,26,13),
        (66.63,.133,9.026,.556,.747,47,19),(66.497,.216,9.068,.474,.701,65,21),
        (66.321,.327,9.101,.372,.666,77,24),(66.2,.414,9.112,.324,.661,83,27),
        (66.01,.529,9.099,.266,.625,89,29),(65.931,.549,9.085,.254,.596,90,30)]:
        a,q=radians(a),radians(q)
        u=V((cos(a),sin(a)*sin(q),sin(a)*cos(q)))
        v=V((0,cos(q),-sin(q)))
        rows.append([V((x,y,z))+i*u+j*v for i,j in rr(0,0,w,h,min(.091,w*.3),8)])
    b.grid(rows,A.rein,True,cap=True)
    for j in (1,6,7,9):b.tube(rows[j],.014,A.sl if j==6 else A.ca,8,True)
    for i in [3,11,21,29]:b.tube([r[i] for r in rows],.006,P.trim,7)
    for s in (-1,1):
        for x in np.linspace(66.56,67.1,7):bolt(b,(x,s*.437,8.807),Z,.0068)
    # Conformal housing follows the starboard skin, at the end of the elbow.
    rr0=rr(65.695,1.036,.792,.548,.055,7)
    b.grid([[polar(x,t,1,d) for x,t in rr0] for d in (.31,.28,.13,.052,.044)],A.sl,True,rev=True,cap=True)
    for d in [.08,.295]:b.tube([polar(x,t,1,d) for x,t in rr0],.014,A.ca,7,True)
    for j in range(7):
        x=65.393+.092*j
        b.tube([polar(x,t,1,.321) for t in np.linspace(.816,1.256,12)],.009,A.an,7)
    b.cylinder((65.43,.501,8.937),(65.805,.643,8.753),.031,P.trim,14)
    b.cylinder((65.805,.643,8.753),(65.983,.705,8.715),.017,P.nickel,14)
    for p in [(65.43,.501,8.937),(65.983,.705,8.715)]:
        q=polar(p[0],1.004 if p[0]<65.5 else .876,1,.256)
        b.beam(p,q,.055,.047,A.ca,.007)
        b.cylinder(V(p)-Y*.04,V(p)+Y*.04,.03,A.an,14)
    b.finish('FR111–115 • Starboard air inlet, actuator & transition duct',c)
    # Twin cooling-air outlets line up with the pre-existing tailcone vents.
    b=Batch()
    turn(b,(68.617,0,8.51),Z,[(0,.146),(.073,.151),(.082,.166),(.103,.166),(.11,.132),(.284,.119)],A.ca,36)
    flange(b,(68.617,0,8.613),Z,.148,12)
    for s in (-1,1):
        path=[(68.617,0,8.697),(68.617,0,8.93),(68.827,s*.119,8.996),
              (69.105,s*.243,8.924),(69.304,s*.369,8.68),(69.353,s*.51,8.635)]
        hose(b,path,.098,A.sh,.168,28,False)
        for i,j in [(1,2),(2,3),(3,4),(4,5)]:
            p=V(path[i]).lerp(V(path[j]),.45);w=unit(V(path[j])-V(path[i]))
            b.cylinder(p-w*.017,p+w*.017,.108,P.trim,20)
            b.ring(p,w,.108,.005,A.ca,20,6)
    b.finish('FR117–120 • Ejector cooling ducts & saddle',c)
    b=Batch()
    # Starboard bleed path under the stabilizer, with a large isolator.
    w=unit(V((0,.63,.77)));p=V((66.183,.296,8.141))
    turn(b,p,w,[(0,.107),(.16,.108),(.174,.131),(.188,.132,A.hot),(.21,.12),(.37,.121),(.388,.132),
              (.407,.132),(.43,.103),(.518,.102)],A.ca,32)
    flange(b,p+w*.409,w,.12,16,.0062)
    b.box((66.045,.52,8.38),(.106,.155,.14),A.an,.02,(-.65,0,0))
    path=[tuple(p+w*.48),(66.183,.749,8.692),(66.017,.96,8.7),(65.518,1.015,8.556),
          (65.313,1.084,8.316),(65.28,1.101,7.387),(65.073,.883,6.879),
          (64.697,.68,6.582),(64.268,.566,6.424),(62.57,.571,6.07),
          (60.941,.614,5.695),(58.876,.681,5.283),(57.376,.706,4.997)]
    hose(b,path,.095,A.blanket,.204,28,False)
    for a,d in zip(path[1:],path[2:]):
        w=unit(V(d)-V(a));n=max(1,int((V(d)-V(a)).length/.415))
        for j in range(n):
            p=V(a).lerp(V(d),(j+.5)/n)
            b.cylinder(p-w*.019,p+w*.019,.104,P.trim,20)
            b.ring(p,w,.103,.005,P.nickel,20,6)
    b.finish('Pneumatics • Bleed valve & insulated trunk to pressure shell',c)

def suspension(c,s):
    b=Batch()
    for x,y,z,dx in [(66.409,.472,8.428,-.282),(67.293,.292,8.483,.327),(67.894,.303,8.418,.201)]:
        a=V((x,s*y,z))
        p=V((x+dx,s*(y+.157),surface(x+dx,y+.157)-.172))
        b.box(p,(.222,.151,.078),A.web,.014)
        for u in (-1,1):
            o=p+X*(u*.069)
            end=V((o.x,o.y,surface(o.x,o.y)-.055))
            b.beam(o,end,.046,.054,A.rein,.007)
        for i in (-1,1):bolt(b,p+X*(i*.084)-Z*.04,-Z,.012)
        for i in (-1,1):
            o=p+X*(i*.052)
            q=a+X*(.171*i if x<67.5 else .127*i)
            if x<67 and i<0:q-=Y*s*.113
            w=unit(o-q)
            b.cylinder(q,o,.021,P.trim,14)
            b.cylinder(q+w*.093,o-w*.074,.026,A.ca,14)
            for u,axis in [(o,-w),(q,w)]:
                turn(b,u,axis,[(0,.038),(.066,.038),(.076,.029),(.126,.029)],A.br,12)
                b.cylinder(u-Y*.056,u+Y*.056,.036,A.an,18)
                b.cylinder(u-Y*.066,u+Y*.066,.017,P.al,12)
                bolt(b,u+s*Y*.066,s*Y,.013)
            b.beam(q,q-s*Y*.154-Z*.064,.086,.093,A.mg,.012)
            b.box(q-s*Y*.107-Z*.058,(.135,.119,.099),A.mg,.012)
            bolt(b,q-s*Y*.045-Z*.062,s*Y,.017)
    b.finish(('Port' if s<0 else 'Starboard')+' • Upper hangers, clevises & vibration mounts',c)
    if s>0:return
    b=Batch()
    # Bottle at the lower forward edge of the bay, AC 2-12 fig B.
    p=V((65.862,-.564,7.178))
    b.ball(p,(.161,.161,.161),A.wine,36,21)
    for dx in (-.069,.069):
        b.ring(p+X*dx,X,.149,.01,A.ca,36)
        b.beam(p+X*dx-Z*.143,p+X*dx-Z*.143-Y*.23,.034,.057,A.rib)
        b.beam(p+X*dx-Z*.143-Y*.23,(F,-.94,7.017),.051,.045,A.rib,.006)
        b.box((F,-.94,7.017),(.054,.178,.099),A.ca,.009)
    turn(b,p,-X,[(.14,.049),(.189,.049),(.207,.037),(.225,.031)],A.br,18)
    b.box(p+Y*.111-Z*.018,(.113,.102,.11),A.an,.017)
    plate(b,16,p-Y*.163,X*.127,Z*.063)
    hose(b,[p-X*.21,p-X*.21+Z*.206,(65.683,-.789,7.559),(65.804,-.89,8.006),(66.841,-.769,8.415),
        (67.59,-.57,8.519),(67.61,-.374,8.472)],.013,P.nickel,.069,ties=True)
    b.finish('FR112 • Extinguisher sphere, retaining bands & discharge line',c)

def channel(b,x,lo,hi,s,h,w,t,m):
    # Follow the swept shell with an I-section. Angles increase keel to crown.
    path=[(-w,0),(w,0),(w,t),(t*.5,t),(t*.5,h-t),(w,h-t),(w,h),(-w,h),
          (-w,h-t),(-t*.5,h-t),(-t*.5,t),(-w,t)]
    ts=np.linspace(lo,hi,max(5,ceil((hi-lo)*24)+1))
    b.grid([[polar(x+dx,u,s,.019+d) for dx,d in path] for u in ts],
        lambda i,j:m if j not in (3,9) else A.web,True,s=False,rev=s<0,cap=True)
def gaps(x):
    if 58.42<x<65.11:
        d=clamp((x-63.28)/1.82)
        return angle(x,7.043+d*.205),angle(x,8.546-d*.108)
    return 0.,0.
def structural(c,s,side):
    b=Batch();f=Batch();foil=Batch()
    for j,x in enumerate(RIBS):
        special=j in [4,5,9,10,12]
        lo,hi=gaps(x)
        h=.159 if special else .115
        for a,d in [(-pi/2,lo),(hi,pi/2)]:
            channel(b,x,a,d,s,h,.041 if special else .027,.013 if special else .009,A.rein if special else A.rib)
            n=max(3,round((d-a)*section(x)[0]/.228))
            for k in range(n):
                t=mix(a,d,(k+.5)/n)
                p=polar(x,t,s,.02+h)
                normal=V((0,-s*cos(t),-sin(t)))
                f.cylinder(p-normal*.003,p+normal*.006,.011 if special else .008,P.al,7)
                if special:
                    f.beam(p+X*.005+normal*-.015,p+X*.085+normal*-.129,.032,.014,A.rib)
    # Longitudinal stringers, with closely spaced caps over the cut-out.
    for sign in (-1,1):
        for i in range(10):
            def pos(x,t):
                if 58.074<=x<=65.1:
                    a,d=gaps(max(58.71,x))
                    start=(a if sign<0 else d)*clamp((x-58.074)/.315)
                else:start=0
                return mix(start,sign*pi/2,t)
            xx=np.linspace(57.362,64.996,50)
            a=i/10
            rows=[]
            for x in xx:
                t=pos(x,a);w=section(x)[0]
                rows.append([polar(x,t+e/w,s,d) for e,d in
                    [(-.039,.02),(-.019,.02),(-.012,.059),(.012,.059),(.019,.02),(.039,.02)]])
            b.grid(rows,A.rib,rev=s<0)
        # Discrete quilt sections leave structure and the trim envelope exposed.
        for j,(x0,x1) in enumerate(zip(RIBS,RIBS[1:])):
            for i in range(5):
                rows=[]
                for l in range(6):
                    u=l/5
                    x=mix(x0+.044,x1-.044,u)
                    row=[]
                    for k in range(9):
                        v=k/8
                        t=pos(x,(i+.023+.954*v)/5)
                        depth=.037+(.045+.003*sin(4*i+j+k))*sqrt(max(0,sin(u*pi)*sin(v*pi)))
                        row.append(polar(x,t,s,depth))
                    rows.append(row)
                foil.grid(rows,A.blanket if (i+j*3)%7 else P.sill,rev=(s==sign))
    for k in (-1,1):
        def p(x):
            z=gaps(x)[k>0]
            return polar(x,z,s,.133)
        pts=[p(x) for x in np.linspace(58.71,64.99,30)]
        for a,d in zip(pts,pts[1:]):b.beam(a,d,.108,.103,A.rein)
        for x in RIBS[2:]:
            a=p(x);b.box(a,(.144,.113,.124),A.web,.015,seg=1)
            for dx in [-.042,.042]:bolt(f,a+dx*X-s*Y*.057,-s*Y,.009)
    # Vertical jambs fore and aft of the stabiliser aperture.
    for x in (58.39,65.26):
        for idx in [0,1]:
            x0=58.71 if x<60 else 64.99
            b.tube([polar(xx,gaps(x0)[idx],s,.13) for xx in np.linspace(x0,x,6)],.056,A.rib,10)
        b.tube([polar(x,t,s,.122) for t in np.linspace(angle(x,6.964),angle(x,8.6),18)],.066,A.rib,10)
    b.finish(side+' • FR98–110 frames, HTP opening & hat stringers',c)
    f.finish(side+' • Frame clips & flush hardware',c)
    foil.finish(side+' • Stitched acoustic blankets',c)

def aft_bay(c,s,side):
    b=Batch();foil=Batch();wall=Batch()
    for i,x in enumerate([F,F+.54,F+1.08,F+1.62,F+2.16,B,68.79,69.173,69.418]):
        low=angle(x,7.076+.158*(x-F))
        t=pi/2
        if s>0 and i<2:t=.722
        if i in (0,5):
            channel(b,x,-pi/2,t,s,.077,.029,.008,A.ca)
        else:
            channel(b,x,low,t,s,.048,.018,.006,A.rib)
            channel(b,x,-pi/2,low,s,.032,.014,.006,A.sh)
        for a in np.linspace(-1.5,t-.07,15):
            p=polar(x,a,s,.099 if i in (0,5) else .07)
            w=V((0,-s*cos(a),-sin(a)))
            b.cylinder(p-.005*w,p+.006*w,.008,P.nickel,7)
    for k in range(8):
        pts=[polar(x,mix(-pi/2,angle(x,7.076+.158*(x-F)),(k+.5)/8),s,.049) for x in np.linspace(F,B,24)]
        b.tube(pts,.009,A.ca,7)
    for t in (.04,.46,.693,1.311,1.531):
        b.tube([polar(x,t,s,.061) for x in np.linspace(66.355 if s==1 and t>1 else F,B,20)],.014,A.rib,7)
    for x0,x1 in [(64.99,F)]+[(F+.54*j,F+.54*(j+1)) for j in range(5)]+[(B,68.79),(68.79,69.173),(69.173,69.418)]:
        for i in range(6):
            if s>0 and x0<66.274 and i>=4:continue
            if x0>=69.17 and i in (3,4):continue

            rows=[]
            for l in range(7):
                x=mix(65.268 if x0<65 and i in (2,3) else x0+.024,x1-.024,l/6)
                row=[]
                for k in range(9):
                    a=mix(-pi/2,pi/2,(i+.001+.998*k/8)/6)
                    p=polar(x,a,s,.04+.026*sin(pi*l/6)*sin(pi*k/8)+.002*sin(6*l+4*k+x0))
                    row.append(p)
                rows.append(row)
            foil.grid(rows,A.blanket,rev=s>0)
    # Peripheral diaphragms, open in the middle for the equipment paths.
    for x in (F,B):
        for i in range(16):
            if x==F and s==1 and i>=11:continue
            arcs=np.linspace(mix(-pi/2,pi/2,i/16),mix(-pi/2,pi/2,(i+1)/16),7)
            def rad(t,f):
                p=polar(x,t,s,.084)
                if x==B:
                    q=V((x,s*.376*cos(t),APU+.376*sin(t)))
                else:
                    q=polar(x,t,s,.333 if i<6 else .225)
                return p.lerp(q,f)
            wall.grid([[rad(t,j) for t in arcs] for j in (0,.81,.97,1)],A.sh,rev=s<0)
            wall.tube([rad(arcs[0],u) for u in (0,.5,1)],.012,P.trim,7)
            wall.tube([rad(t,1) for t in arcs],.012,A.ca,7)
            bolt(wall,rad(arcs[3],.85),-X,.008)
    b.finish(side+' • Cone ribs, hinge rails & door reinforcement',c)
    foil.finish(side+' • Fire-resistant lining & access leaves',c)
    wall.finish(side+' • FR112 / FR117 stepped firewall returns',c)

def web(b,a,d,up,h,n,m):
    """Spar web with real flanged lightening holes, not black discs."""
    a,d=V(a),V(d);u=unit(d-a);w=unit(u.cross(V(up)));v=w.cross(u)
    L=(d-a).length/n
    for i in range(n):
        p=a+(i+.5)*L*u
        rows=[[],[],[],[]]
        r=min(L,h)*.304
        corners=[atan2(h*i,L*j)%(2*pi) for i in [-1,1] for j in [-1,1]]
        angles=sorted(corners+[t for t in (k*pi/16 for k in range(32)) if min(abs(t-q) for q in corners)>.012])
        for a0 in angles:
            ca,sa=cos(a0),sin(a0)
            q=u*ca+v*sa
            dist=min(.5*L/max(abs(ca),.0001),.5*h/max(abs(sa),.0001))
            for row,off,z in zip(rows,[dist,r+.022,r,r-.002],[0,0,.009,.025]):
                row.append(p+q*off+w*z)
        b.grid(rows,lambda i,j:A.rein if i else m,True,s=False)
    for k in (-1,1):
        offset=v*k*h*.5
        b.beam(a+offset,d+offset,.092,.032,A.rein,.004,up)
def trim(c):
    # The existing tailplane shells finish at y = ±.660. Short centre box
    # spans their root gap and attaches to the actuator and aft pivot.
    b=Batch()
    for x,h in [(59.979,.798),(61.158,.929),(62.518,.784),(63.771,.537)]:
        web(b,(x,-.655,7.77),(x,.655,7.77),Z,h,3,A.web)
    for s in (-1,1):
        a,b0,d=(59.972,s*.517,7.766),(61.701,s*.517,7.766),(63.824,s*.517,7.766)
        web(b,a,b0,Z,.801,3,A.web);web(b,b0,d,Z,.632,4,A.web)
        for k in (-1,1):
            p=V((59.972,s*.509,7.763+.393*k))
            q=V((61.708,s*.509,7.763+.399*k))
            end=V((63.829,s*.509,7.763+.266*k))
            b.beam(p,q,.128,.048,A.rib,.006);b.beam(q,end,.128,.048,A.rib,.006)
            for x in np.linspace(60,63.75,22):
                o=p.lerp(q,(x-p.x)/(q.x-p.x)) if x<q.x else q.lerp(end,(x-q.x)/(end.x-q.x))
                bolt(b,o+Z*k*.023,Z*k,.009)
        for x in [60.2,61.27,62.365,63.3]:
            b.beam((x,s*.49,7.469),(x+.189,-s*.49,8.018),.076,.071,A.rib,.005)
        # Bolted outer root fittings, projecting to the matching HTP end face.
        for x,z in [(60.382,7.755),(61.501,7.762),(62.672,7.763),(63.518,7.766)]:
            for k in (-1,1):
                q=V((x,s*.588,z+k*(.311 if x<62 else .21)))
                b.box(q,(.195,.1438,.16),A.rib,.014)
                for dx in [-.054,.054]:
                    bolt(b,q+X*dx+Z*k*.079,Z*k,.013)
    b.finish('THS • Perforated centre box, beams & shear ties',c)
    b=Batch()
    p=V((63.89,0,7.778))
    turn(b,p,Y,[(-.655,.129),(-.39,.133),(-.289,.16),(.289,.16),(.39,.133),(.655,.129)],P.trim,36)
    for s in (-1,1):
        turn(b,p,s*Y,[(.344,.171),(.39,.192),(.425,.19),(.437,.159),(.538,.157),(.557,.228),(.6,.228),
                      (.616,.157),(.634,.157),(.645,.087)],A.ca,36)
        flange(b,p+s*.601*Y,s*Y,.199,14,.014)
        b.ring(p+s*.616*Y,Y,.14,.012,A.br)
        for k in (-1,1):
            start=p+Y*s*.446+Z*.116*k
            end=V((63.97,s*.46,9.264 if k==1 else 6.113))
            b.beam(start,end,.186,.153,A.web,.016)
            for dx in [-.54,.51]:
                b.beam(start+Z*k*.096,end+dx*X,.115,.115,A.rib,.01)
            b.box(end,(.359,.254,.127),A.rein,.016)
            b.box(start,(.259,.126,.265),A.rib,.047)
            for dx in (-.084,.084):bolt(b,start+X*dx+Z*k*.082-s*Y*.063,-s*Y,.019)
    for z in [6.127,9.264]:web(b,(63.952,-.775,z),(63.952,.775,z),Z,.198,6,A.rib)
    b.finish('THS • Aft pivot shaft, bearing races & fork supports',c)
    b=Batch()
    x=59.378
    turn(b,(x,0,0),Z,[(6.385,.072),(6.416,.119),(6.481,.119),(6.504,.078),(8.941,.078),
                        (8.968,.139),(9.061,.144),(9.103,.218),(9.374,.223),(9.446,.162),(9.495,.146)],P.trim,40)
    # Continuous exposed helical race on both sides of the travelling nut.
    for z0,z1 in [(6.508,7.54),(7.995,8.957)]:
        b.tube([(x+.079*cos((z-z0)*2*pi/.035),.079*sin((z-z0)*2*pi/.035),z)
                  for z in np.linspace(z0,z1,int((z1-z0)/.035*28))],.011,P.nickel,8)
    turn(b,(x,0,0),Z,[(7.525,.094),(7.551,.145),(7.589,.148),(7.611,.126),(7.686,.134),
                     (7.701,.181),(7.843,.181),(7.856,.134),(7.945,.135),(7.958,.152),(7.992,.151),(8.013,.105)],A.mg,36)
    flange(b,(x,0,7.99),Z,.129,12,.011)
    for z,r in [(6.442,.12),(7.59,.142),(7.945,.139),(9.046,.151),(9.104,.219),(9.338,.226)]:
        b.ring((x,0,z),Z,r,.013,A.br)
    for s in (-1,1):
        p=V((x,s*.262,7.766))
        b.cylinder((x,0,7.766),p+Y*s*.123,.093,P.nickel,24)
        turn(b,p,s*Y,[(-.08,.115),(-.064,.148),(.065,.148),(.078,.132),(.081,.087),(.124,.087)],A.rib,24)
        flange(b,p+Y*s*.078,s*Y,.113,10,.011)
        for k in (-1,1):b.beam(p+Z*k*.045,(59.985,s*.421,7.765+.312*k),.119,.129,A.web,.018)
        p=V((x,s*.17,9.218))
        turn(b,p,Y*s,[(0,.132),(.107,.162),(.141,.165),(.151,.128),(.341,.127),(.381,.115),
                      (.397,.119),(.416,.108),(.439,.068)],A.mg,30)
        for i,j in circle(18):
            off=(X*i+Z*j)*.128
            b.cylinder(p+off+Y*s*.162,p+off+Y*s*.339,.0085,A.ca,7)
        flange(b,p+Y*s*.143,Y*s,.141,12,.01)
        b.box(p+Y*s*.278-X*.128,(.091,.191,.148),A.an,.013)
        plate(b,2,p+Y*s*.278-X*.174,-Y*.159,Z*.079)
        for k in (-1,1):
            q=V((x+.139*k,.143*s,9.416));o=V((x+.697*k,.521*s,9.766))
            b.beam(q,o,.123,.123,A.rib,.009)
            b.box(o,(.237,.239,.11),A.web,.014)
        b.box((58.511,s*1.521,8.96),(.168,.187,.219),A.sl,.017)
        b.beam((58.511,s*1.521,8.96),(58.711,s*1.652,9.098),.105,.096,A.web,.006)
        for j in range(2):
            hose(b,[p-X*.15+Y*s*(.228+j*.077),p-X*(.28+j*.06)+Y*s*(.228+j*.077),
               (x-.448-j*.046,s*.637,9.319),(58.876,s*.976,9.215-.058*j),
               (58.54,s*1.521,8.96-.064*j)],.016,A.h if j==0 else A.yl,.094,ties=True)
    b.finish('THSA • Ball screw, trunnion, drive units & upper gimbal',c)

def systems(c,s,side):
    b=Batch()
    # Cable trays rising with the lower skin. Breakout bundles terminate at
    # feed-throughs either side of the APU forward diaphragm.
    def tray(x,dy=0,dz=0):
        y=s*(min(1.265,.847+.095*(64.5-x))+dy)
        return V((x,y,surface(x,y,False)+.415+dz))
    xs=np.linspace(57.365,65.381,41)
    for j in range(7):
        pts=[tray(x,.032*(j-3),.007*sin(x*2+j)) for x in xs]
        b.tube(pts,.015,[A.grom,A.loom,A.loom,A.an,A.br,A.grom,A.loom][j],8)
        for k in range(2,len(pts)-1,3):
            p=pts[k];w=unit(pts[k+1]-pts[k])*.013
            b.cylinder(p-w,p+w,.018,A.strap if j%3 else P.trim,8)
        end=pts[-1]
        hose(b,[end,end+X*.114,(65.537,s*(.839+.038*(j-3)),7.162),
                (65.856,s*(.828+.039*(j-3)),7.418),(66.449,s*(.259+.03*(j-3)),7.29-.02*j)],.012,A.loom if j<3 else A.an,.084,ties=True)
    for j in [-1,1]:
        b.tube([tray(x,.127*j,-.036) for x in xs],.018,A.rib)
    for x in RIBS:
        p=tray(x)
        b.box(p-Z*.04,(.06,.297,.036),A.rein,.004,seg=1)
        b.box(p+Z*.02,(.025,.261,.008),P.al,.003,seg=1)
        for sign in (-1,1):
            q=tray(x,.111*sign)
            b.beam(q-Z*.04,q-Z*.292,.034,.035,A.rib)
            bolt(b,p+Y*.114*sign+Z*.023,Z,.009)
    for j in range(3):
        pts=[(x,s*(.756+j*.064),surface(x,.756+j*.064)-.266) for x in np.linspace(57.365,64.99,46)]
        b.tube(pts,.022 if j==0 else .015,A.an if j==0 else P.al,10)
        for k in range(2,len(pts),4):
            q=V(pts[k]);w=unit(q-V(pts[k-1]))*.029
            b.cylinder(q-w,q+w,.027 if j==0 else .02,A.yl if j==1 else A.h,9)
            b.beam(q,q+Z*.138,.024,.021,A.rib)
    b.finish(side+' • Cable ladders, feeder bundles & hydraulic pipes',c)
    b=Batch()
    # Small modular terminal racks against the cheek, ahead of the tailplane.
    y=s*1.718
    for z in [6.031,6.812]:
        b.beam((57.443,y,z),(58.702,y,z),.094,.088,A.rib,.009)
        for x in RIBS[:3]:b.beam((x,y,z),(x,s*(half(x,z)-.103),z),.056,.065,A.web,.007)
    for x in (57.487,57.937,58.648):
        b.box((x,y,6.426),(.053,.081,.778),A.rein,.008)
    for j,x in enumerate((57.71,58.251)):
        w=.368 if j==0 else .507
        b.box((x,y,6.431),(w,.242,.565),A.sl,.022)
        b.box((x,y-.13*s,6.431),(w-.019,.034,.548),A.rib,.012)
        for dx in (-1,1):
            for dz in (-1,1):bolt(b,(x+dx*(w*.5-.036),y-.148*s,6.43+dz*.247),-s*Y,.008)
        for i in range(4):
            a=V((x+(i-1.5)*.069,y-.146*s,6.304))
            turn(b,a,-s*Y,[(0,.029),(.022,.031),(.039,.028),(.061,.026),(.082,.017)],A.br if i%2 else A.blue,12)
            q=tray(x+(i-1.5)*.069)
            hose(b,[a-Y*s*.079,a-Y*s*(.164+i*.018),q+Z*.243,q],.012,A.an if i%2 else A.loom,.113,ties=True)
        for i in range(11):b.box((x,y-.15*s,6.536+i*.012),(w*.71,.016,.006),A.an)
        plate(b,13,(x,y-.152*s,6.462),X*s*.155,Z*.079)
    b.finish(side+' • Service junctions, terminals & strain relief',c)

def exterior(c,s,side):
    b=Batch()
    def skin(x,t,depth=.003):return polar(x,t,s,-depth)
    def seam(arr,r=.0035,m=None):
        pts=[]
        for a,p in zip(arr,arr[1:]+arr[:1]):
            n=max(1,ceil(hypot(a[0]-p[0],1.7*(a[1]-p[1]))/.032))
            pts.extend(skin(mix(a[0],p[0],i/n),mix(a[1],p[1],i/n)) for i in range(n))
        b.tube(pts,r,m or P.seam,6,True)
    def mark(i,x,t,w):
        # Bend the stencil onto the actual compound curve, including keel panels.
        dt=.005*w/(skin(x,t+.005)-skin(x,t-.005)).length
        for j in range(4):
            for k in range(6):
                uv=[((k+a)/6,(j+d)/4) for a,d in ((0,0),(1,0),(1,1),(0,1))]
                b.poly([skin(x-s*w*(a-.5),t+dt*(d-.5),.0014) for a,d in uv],A.labels,True,
                       uv=[((i%3+.004+.992*a)/3,1-(i//3+.006+.988*(1-d))/6) for a,d in uv])
    def hinge(x,t,length,width=.012):
        b.tube([skin(xx,t,.005) for xx in np.linspace(x-length/2,x+length/2,8)],width,P.trim,9)
        for k in [-1,1]:
            a=x+.33*k*length
            b.tube([skin(xx,t,.005) for xx in [a-.017,a+.017]],width+.002,P.al,9)
    # 315AL / AR are shut. Seams, hook latches and a pressure relief leaf.
    def sill(x):return angle(x,7.076+.158*(x-F))
    xs=list(np.linspace(F+.006,B-.006,46))
    seam([(x,sill(x)) for x in xs]+[(B-.006,-pi/2+.001),(F+.006,-pi/2+.001)],.004,P.trim)
    for x in [F+.174,F+.682,F+1.173,F+1.695,B-.294]:
        hinge(x,sill(x),.135,.009)
    for x in [F+.105,B-.104]:
        for t in (sill(x)-.204,-1.363):
            seam(rr(x,t,.055,.107,.011),.003,P.trim)
            hinge(x,t,.051,.006)
    for x in [F+.315,F+.993,F+1.706,F+2.35]:
        if s<0:
            seam(rr(x,-1.536,.113,.054,.011),.0025,P.ink)
            hinge(x,-1.535,.078,.007)
    mark(4 if s<0 else 5,66.01,-.993,.108)
    if s<0:
        seam(rr(67.621,-1.116,.473,.431,.049,8),.006,P.trim)
        for t in (-1.257,-.982):hinge(67.802,t,.058,.011)
        mark(6,67.511,-1.097,.087)
    # Both sides of the belly inspection panel, split down the keel.
    outline=[(65.051,-pi/2),(65.051,-1.313),(65.106,-1.274),(65.503,-1.274),(65.536,-1.319),(65.536,-pi/2)]
    b.tube([skin(mix(x,x1,t),mix(a,a1,t)) for (x,a),(x1,a1) in zip(outline,outline[1:]) for t in np.arange(0,1,.05)],.0035,P.seam,6)
    if s>0:
        seam(rr(65.695,1.036,.792,.548,.055,7),.005,P.trim)
        seam(rr(65.706,1.036,.719,.488,.046,7),.003,P.ink)
        for t in (.883,1.188):hinge(66.042,t,.08,.008)
        mark(10,65.907,1.036,.143)
        seam(rr(68.798,-.981,.755,.549,.059),.0035)
        mark(9,68.891,-.982,.076)
    b.finish(side+' • Flush APU access lines, latches & stencils',c)

def detail(c):
    # The safety-wire service loops, oil unions and circumferential band
    # clips are separate so they can be isolated during close inspection.
    b=Batch()
    for s in (-1,1):
        p=V((66.111,s*.16,8.358))
        b.cylinder(p-X*.032,p+X*.028,.023,P.trim,12)
        for k,r in enumerate([.088,.094,.1,.104]):
            path=[p-X*(.032+.006*k)+Y*(s*(r*cos(u)+.016*cos(2*u)))+Z*(r*.86*sin(u)+.021*sin(2*u)) for u in np.linspace(.22,2*pi+.22,55)]
            b.tube(path,.004,A.loom,7)
            for i in [3,20,37]:
                t=unit(path[i+1]-path[i-1])
                b.cylinder(path[i]-t*.005,path[i]+t*.005,.0055,A.strap,8)
        hose(b,[path[0],(66.022,s*.293,8.342),(66.055,s*.354,8.278),(66.184,s*.411,8.182),
                (66.269,s*.452,8.049),(66.322,s*.424,7.805),(66.223,s*.426,7.804)],.006,A.loom,.057,ties=True)
        for i in range(3):
            p1=V((66.059,s*(.291+.018*i),8.271-.025*i))
            t=unit(V((-.08,s*.22,-.12)))
            turn(b,p1,t,[(-.032,.015),(-.012,.018),(.002,.016,A.gold),(.018,.014),(.03,.012,A.blue),(.036,.012)],A.mg,14)
            hose(b,[p1+t*.03,p1+t*.066,(66.104,s*(.414+i*.018),8.185-.021*i),
              (66.28,s*(.444+i*.02),8.129-.03*i),(66.389,s*.371,8.055-.028*i)],.006,A.an if i else A.loom,.046)
        # Loom over the lower gearbox, clamped to two raised bosses.
        path=[(65.936,s*.054,7.981),(65.996,s*.06,7.899),(65.989,s*.031,7.695),
              (66.02,s*.039,7.585),(66.12,s*.099,7.547),(66.278,s*.269,7.558),(66.549,s*.293,7.634)]
        hose(b,path,.0065,A.an,.044,ties=True)
        for z,y in [(7.841,.054),(7.691,.033)]:
            p=V((66.034,s*y,z))
            turn(b,p,-X,[(0,.017),(.036,.014),(.047,.019),(.055,.014)],A.br,12)
            bolt(b,p-X*.055,-X,.009)
        # Return filter elbows, union markers and rigid pipes along each sill.
        for j in range(4):
            q=V((66.336,s*(.338+.026*j),7.732-.028*j))
            turn(b,q,s*Y,[(-.083,.021),(-.031,.02),(-.014,.016),(0,.018),(.021,.017),(.028,.014)],A.ca,12)
            b.cylinder(q+s*Y*.009,q+s*Y*.02,.021,A.br,6)
            path=[q+s*Y*.019,q+s*Y*.086,(66.432,s*(.487+.023*j),7.685-.034*j),
                (66.807,s*(.471+.019*j),7.639-.034*j),(67.147,s*(.372+.019*j),7.702-.028*j),
                (67.363,s*(.362+.019*j),7.883-.026*j),(67.441,s*.199,7.941-.024*j)]
            hose(b,path,.0078,P.al if j%2 else A.ca,.055,ties=True)
            a=V(path[2]);d=V(path[3]);p=a.lerp(d,.46);t=unit(d-a)
            b.cylinder(p-t*.027,p+t*.027,.0086,A.yl if j==2 else A.blue,10)
            for k in (-1,1):
                b.cylinder(p+t*(k*.026-.004),p+t*(k*.026+.004),.009,P.nickel,9)
        for x,y,z in [(66.464,.532,7.658),(66.801,.506,7.597),(67.175,.404,7.693)]:
            p=V((x,y*s,z))
            b.beam(p+Z*.107,p-Z*.117,.022,.018,A.sh,.004)
            b.beam(p+Z*.107,p+Z*.172-s*Y*.16,.024,.021,A.ca)
            for k in (-1,1):bolt(b,p+Z*k*.093+Y*s*.01,s*Y,.008)
        # Conduit between generator backshell and the oil sump; ribbed boot.
        path=bends([(65.871,s*.329,8.121),(65.889,s*.389,8.152),(65.981,s*.432,8.146),
                    (66.122,s*.49,8.09),(66.281,s*.53,7.99),(66.382,s*.459,7.873)],.065)
        b.tube(path,.012,A.grom,11)
        for a,d in zip(path,path[1:]):
            n=max(1,int((d-a).length/.009));w=unit(d-a)*.002
            for i in range(n):
                p=a.lerp(d,(i+.5)/n)
                b.cylinder(p-w,p+w,.0138,A.an,10)
        # Lower generator scavenge ports and transfer lines.
        for j in range(2):
            a=V((65.842+j*.066,s*.196,7.927))
            turn(b,a,-Z,[(-.017,.015),(.017,.016),(.025,.013),(.039,.011)],A.br,12)
            hose(b,[a-Z*.03,a-Z*(.086+j*.037),(65.891,s*(.166-.028*j),7.786-j*.037),
                (66.049,s*(.166-.028*j),7.806-j*.037)],.008,P.trim,.044)
        # Fluted drive housing and rear fastener rings.
        p=V((65.997,s*.197,8.052))
        for a,d in circle(12):
            q=Y*a+Z*d
            b.cylinder(p-X*.218+q*.129,p-X*.258+q*.101,.0064,A.mg,7)
            bolt(b,p-X*.222+q*.117,-X,.0061)
        turn(b,p,-X,[(.326,.039),(.337,.039),(.34,.026),(.343,.02),(.345,.018)],P.trim,24)
        flange(b,p-X*.338,-X,.031,6,.0038)
        # Generator harness-to-feeder terminal block and clamps on the sump.
        p=V((66.463,s*.249,7.248))
        b.box(p,(.099,.214,.215),A.sl,.022)
        b.box(p-Z*.088,(.116,.239,.047),A.an,.009)
        for j in range(3):
            q=V((66.403,s*.226,7.29-.02*j))
            b.cylinder(q-X*.031,q+X*.028,.016,A.br,12)
        for z in [7.187,7.318]:
            for y in [.174,.324]:bolt(b,(66.413,s*y,z),-X,.008)
        b.beam(p+Z*.074,(66.325,s*.226,7.597),.042,.039,A.rib,.004)
        b.beam(p+Z*.074,(66.647,s*.236,7.606),.042,.039,A.rib,.004)
        p=V((66.111,s*.16,8.358))
        b.ring(p-X*.033,X,.047,.005,A.ca,24,7)
        for k in (-1,1):
            q=p+Y*(s*.088*k)
            b.beam(q+X*.026,q-X*.047,.019,.016,A.br,.003)
            b.beam(q+X*.017,p+X*.019,.016,.018,A.br,.003)
            bolt(b,q-X*.047,-X,.007)
    b.finish('PW980 • Service loops, gearbox sensors & supply bundles',c)
    b=Batch()
    for x,r in [(67.318,.392),(67.57,.412),(67.917,.361),(68.343,.365),(68.781,.372),(69.157,.336)]:
        for i,j in circle(12):
            d=Y*i+Z*j
            if j>.76 and x>68.33:continue
            u=-Y*j+Z*i
            p=V((x,0,APU))+d*r
            if i<-.7 and 67.7<x<68:continue
            b.beam(p-u*.019,p+u*.019,.041,.014,A.hot,hint=d)
            b.cylinder(p-d*.008,p+d*.01,.011,A.br,10)
            bolt(b,p+d*.009,d,.006)
            for k in (-1,1):
                q=p+k*u*.015
                b.tube([q,q+d*.008+k*X*.02,q-d*.002+k*X*.047,q-d*.014+k*X*.054],.0023,P.nickel,6)
    b.finish('PW980 • Lockwire & blanket retaining tabs',c)

def linkages(c):
    b=Batch()
    x=59.378
    for s in (-1,1):
        # Gimbal guide, travel pickup and flexible sensing harness.
        p=V((x-.169,.084*s,7.767))
        b.box(p,(.073,.066,.288),A.an,.012)
        for i in (-1,1):bolt(b,p-X*.037+Z*i*.108,-X,.009)
        p0=V((x-.213,s*.113,8.847))
        turn(b,p0,Z,[(-.238,.034),(-.219,.041),(-.173,.038),(.126,.038),(.139,.052),(.167,.052),(.194,.043)],A.mg,24)
        b.cylinder(p0-Z*.214,p0-Z*.98,.016,P.nickel,18)
        b.beam(p+Z*.066,p0-Z*.98,.044,.042,P.al,.004)
        b.beam(p0+Z*.122,(x,.121*s,9.174),.071,.058,A.rib,.006)
        for j in range(2):
            path=[(x-.176,s*(.079+j*.019),7.882),(x-.263-j*.027,s*.103,7.922),
                (x-.355-j*.026,s*.131,7.983),(x-.379-j*.027,s*.155,8.441),
                (x-.336-j*.026,s*.216,8.873),(x-.259-j*.026,s*.263,9.119),(x-.131,s*.285,9.174)]
            hose(b,path,.008 if j==0 else .006,A.an if j==0 else A.loom,.126,ties=True)
        p=V((x,s*.262,7.766))
        b.ring(p+Y*s*.117,Y,.078,.011,A.br,28,8)
        turn(b,p,s*Y,[(.121,.064),(.138,.064),(.141,.048),(.152,.046)],P.trim,24)
        b.cylinder(p+Y*s*.144,p+Y*s*.162,.035,A.br,6)
        for k in (-1,1):
            q=V((59.966,s*.418,7.766+k*.309))
            b.box(q,(.169,.184,.146),A.rib,.013)
            bolt(b,q+Z*k*.073,Z*k,.019)
            b.cylinder(q-Y*.115,q+Y*.115,.045,P.trim,16)
            bolt(b,q+Y*s*.115,Y*s,.026)
        # Rear pivot grease lines and the elevator hydraulic bundles.
        for j in range(3):
            y=(.388+j*.044)*s
            path=[(63.829,y,7.991),(63.777,y,8.325),(63.648,y,8.531+.049*j),
                (63.163,y,8.532+.056*j),(62.885,s*.816,8.667+.053*j),
                (62.624,s*1.092,8.86+.044*j),(62.456,s*(.756+j*.064),9.324-.04*j)]
            hose(b,path,.014,P.al if j else A.an,.124,ties=True)
            pp=V(path[-1])
            b.beam(pp,(pp.x,pp.y,surface(pp.x,pp.y)-.258),.049,.053,A.br,.006)
            b.ring(pp,Y,.021,.005,P.nickel,13)
            for i in [2,3]:
                p=V(path[i])
                b.cylinder(p-X*.024,p+X*.024,.017,A.h if j!=1 else A.yl,10)
        for z in [6.818,8.835]:
            p=V((63.939,s*.468,z))
            b.box(p,(.205,.18,.248),A.rib,.018)
            for i in (-1,1):
                for j in (-1,1):bolt(b,p+X*i*.064+Z*j*.08+Y*s*.09,Y*s,.015)
    # Diagonal braces, fastened flange strips and gimbal spine.
    for z in (7.55,7.968,9.135):
        flange(b,(x,0,z),-Z,.119 if z<9 else .183,16,.0085)
    for s in (-1,1):
        for i in [-1,1]:
            for x1,x2,h1,h2 in [(59.979,61.705,.399,.399),(61.705,63.77,.316,.316)]:
                p=V((x1,s*.57,7.766+i*h1));q=V((x2,s*.57,7.766+i*h2))
                b.beam(p,q,.021,.058,A.rein,.003)
                for u in np.linspace(.016,.984,17):
                    v=p.lerp(q,u);b.cylinder(v,v+Y*s*.018,.008,P.al,8)
        for j,x1 in enumerate([59.998,60.551,61.126,61.713,62.406,63.124,63.813]):
            h=.801 if j<3 else .634
            p=V((x1,s*.528,7.766))
            b.box(p,(.033,.035,h-.016),A.rib,.005)
            for u in np.linspace(-.415,.415,7):
                b.cylinder(p+Z*h*u,p+Z*h*u+Y*s*.023,.009,P.al,8)
    for s in (-1,1):
        for j in range(3):
            y=(.388+j*.044)*s
            b.beam((63.829,y,7.991),(63.894,y,7.903),.051,.042,A.br,.006)
    b.finish('THSA • Feedback rods, flexible services & bearing hardware',c)

def fittings(c,s,side):
    b=Batch()
    # Along the cut-out the continuous airframe longeron picks up every
    # interrupted frame. Folded shoes carry the cap into the jambs.
    for j,x in enumerate(RIBS[2:]):
        for k,t in enumerate(gaps(x)):
            q=polar(x,t,s,.139)
            v=unit(polar(x,t+.01,s,.139)-q)*(1 if k else -1)
            w=unit(polar(x,t,s,.18)-q)
            b.beam(q+v*.039,q+v*.222,.073,.028,A.rib,hint=w)
            for dx in [-.103,.103]:
                p=q+X*dx
                b.beam(p,q+v*.153,.029,.03,A.rein,hint=w)
                bolt(b,p+w*.053,w,.009)
            bolt(b,q+v*.171+w*.014,w,.009)
    # Attachment cleats for the swept fin root spars.
    for i,x in enumerate([58.71,59.345,60.615,61.25,62.61]):
        z=surface(x,.362)-.246
        p=V((x,.362*s,z))
        b.box(p,(.222,.247,.118),A.rib,.014)
        for j in [-1,1]:
            q=p+X*(.071*j)
            b.beam(q,q+Z*.193,.053,.166,A.web,.007)
            for k in (-1,1):bolt(b,q+Y*k*.072-Z*.059,-Z,.013)
        b.beam(p,(x,.813*s,surface(x,.813)-.143),.086,.096,A.rein,.008)
    for x in [59.443,61.534,63.255]:
        p=V((x,.287*s,surface(x,.287)-.168))
        q=V((x,.309*s,surface(x,.309)-.153))
        b.beam(p-X*.712,q+X*.692,.087,.084,A.rib,.005)
        for k in (-1,1):
            o=p+X*(k*.63)
            b.beam(o,(o.x,o.y,surface(o.x,o.y)-.063),.056,.059,A.web)
    b.finish(side+' • Stabiliser jamb shoes & fin spar cleats',c)
    b=Batch()
    # Thermal blanket edging, eyelets, shielded harness and cross-feed.
    for x0,x1 in zip(RIBS,RIBS[1:]):
        for sign in (-1,1):
            t0=gaps(max(x0,58.71))[sign>0]
            t1=gaps(max(x1,58.71))[sign>0]
            for u in [.2,.4,.6,.8]:
                points=[]
                for t in np.linspace(.075,.925,7):
                    x=mix(x0,x1,t)
                    angle0=mix(t0,t1,t)*clamp((x-58.074)/.315)
                    points.append(polar(x,mix(angle0,sign*pi/2,u),s,.069))
                b.tube(points,.005,A.ca,5)
                for idx in [0,-1]:
                    p=points[idx];w=unit(V((0,-p.y,section(p.x)[3]-p.z)))
                    b.cylinder(p-.025*w,p+.007*w,.013,A.rib,7)
    for i in range(2):
        pts=[polar(x,-1.207+i*.04,s,.214) for x in np.linspace(57.371,65.539,77)]
        b.tube(pts,.012,A.grom if i==0 else A.loom,9)
        for j in range(2,len(pts)-1,4):
            q=pts[j];u=unit(pts[j+1]-pts[j-1])
            b.cylinder(q-u*.011,q+u*.011,.016,A.strap,9)
            if i==0:b.beam(q,polar(q.x,-1.207,s,.079),.024,.028,A.rib)
        hose(b,[pts[-1],(65.727,s*.449,6.53+i*.06),(65.941,s*.364,6.864+i*.047),
            (66.449,s*.323,7.199+i*.05)],.012,A.grom if i==0 else A.loom,.112,ties=True)
    b.finish(side+' • Insulation fasteners & supply-line saddles',c)


def build():
    if not hasattr(P,'al'):paint()
    palette()
    root=collection('Section 19   •   Tail services & auxiliary power')
    mo=collection('THS • Central structure & pitch trim',root)
    trim(mo)
    linkages(mo)
    core=collection('PW980 • Power unit & accessories',root)
    engine(core)
    ducting(collection('APU • Intake, bleed & ejector',root))
    for s,side in [(-1,'Port'),(1,'Starboard')]:
        c=collection(side+' • Tail frames & APU bay',root)
        structural(c,s,side)
        aft_bay(c,s,side)
        systems(c,s,side)
        fittings(c,s,side)
        suspension(c,s)
        exterior(collection(side+' • Tailcone access markings',root),s,side)

