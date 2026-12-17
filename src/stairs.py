"""Forward double-deck stairs, the aft return staircase and pilot access."""
from cabinkit import *
from decks import WELL_X,RI,RO,FORWARD,CREW

def straight(c,lc):
    x0=7.026;xl=FORWARD[1];r=15
    tread=(xl-x0)/(r-1);rise=(U-M)/r
    H=.662
    B=Batch();T=Batch();A=Batch()
    nylon=mat('Steps • Inky blue pile','25232d',.69,noise=(398,.31,.0017,.26))
    for j in range(r):
        x=x0+tread*j
        z=M+(j+1)*rise
        length=tread if j<r-1 else .018
        B.box((x+.014,0,z-rise/2),(.031,2*H,rise+.001),nylon,.003,seg=1)
        if j<r-1:B.box((x+length*.5,0,z-.019),(length,2*H,.038),C.seating,.004,seg=1)
        B.box((x-.009,0,z-.025),(.049,2*H-.002,.054),P.al,.005)
        for k in [0,1,2]:
            B.box((x-.027+k*.012,0,z+.0028),(.0045,2*H-.007,.0022),C.grip)
        B.box((x-.034,0,z-.046),(.004,2*H-.015,.005),C.steel)
        B.box((x-.003,0,z-.068),(.011,2*H-.002,.029),C.dark)
        for k in range(52):
            y=(k-25.5)*.02465
            T.cylinder((x-.009,y,z-.067),(x-.012,y,z-.067),.0042,C.amber if k%4 else C.kick,8)
        for s in (-1,1):
            T.box((x,tread*.02+s*(H-.037),z-.116),(.005,.042,.049),C.grip,.002,seg=1)
    def h(x):return M+(x-x0)/tread*rise+rise*.57
    def top(x):return min(10.146,7.643+2.503*trans(6.78,11.02,x))
    def guard(x):return h(x)+.77
    # Lower cladding continues above the leading row of the centre seats.
    B.beam((x0+.2,0,M+.037),(xl,0,U-.192),1.322,.091,P.liner,.015,hint=(0,0,1))
    B.box((9.677,0,M+.8625),(.068,1.43,1.725),C.flax,.027)
    B.box((9.718,0,M+.946),(.026,1.317,1.488),P.wall,.011)
    B.box((9.74,0,M+1.231),(.037,1.236,.484),C.taupe,.017)
    relief(B,'crane',(9.764,0,M+1.239),(1,0,0),.357,.008,C.sign,side=C.gilt)
    A.box((9.738,0,M+.21),(.015,1.292,.15),P.al,.006)
    for s in (-1,1):
        # Stringer and side trim. Upper surround continues along the first
        # class washroom walls without narrowing the opening.
        xs=sorted(set(samples(6.965,xl,.071)+[7.515,9.685]))
        def shoe(x):return M if x<=9.685 else h(x)-.236
        rows=[]
        for x in xs:
            z0=shoe(x)
            zh=guard(x)
            rows.append([(x,s*y,z) for y,z in [(.655,z0),(.714,z0),(.714,zh-.022),(.71,zh),(.677,zh+.007),(.655,zh-.012)]])
        B.grid(rows,lambda i,j:[P.liner,P.liner,P.wall,C.mid,P.wall,C.shell][j],True,rev=s<0,s=False,cap=True)
        for y,dh,rad,material in [(.672,.008,.024,P.wall),(.669,.035,.01,C.trim),(.65,-.101,.004,C.grey)]:
            B.tube([(x,y*s,guard(x)+dh) for x in xs],rad,material,12)
        # Separate stainless rail with curved returns and stand-offs.
        pts=[(6.928,s*.666,h(6.993)+.816),(6.91,s*.618,h(6.971)+.848),(6.951,s*.591,h(6.994)+.884)]
        pts+=[(x,s*.59,h(x)+.896) for x in samples(7.036,10.825,.113)]
        pts+=[(10.926,s*.59,U+.829),(11.082,s*.597,U+.832),(11.129,s*.633,U+.833),(11.13,s*.731,U+.83)]
        B.tube(pts,.027,C.steel,16)
        B.tube(pts[3:-4],.0278,C.grip,16)
        for x in np.linspace(7.128,10.74,7):
            a=h(x)
            B.tube([(x,s*.663,a+.779),(x,s*.65,a+.803),(x,s*.594,a+.816),(x,s*.59,a+.891)],.0128,C.steel,9)
            B.cylinder((x,s*.672,a+.758),(x,s*.672,a+.808),.019,C.trim,12)
        for x in [7.03,7.52,8.35,9.64]:
            A.tube([(x,s*.715,shoe(x)+.034),(x,s*.715,guard(x)-.031)],.0024,C.corner,6)
        for x in [.12,.42]:
            A.box((x0+x,s*.717,M+.282),(.248,.008,.133),P.sill,.003,seg=1)
            for i in range(7):A.box((x0+x,s*.723,M+.233+i*.015),(.219,.008,.006),C.dark)
        # Upper shaft walls and the cove over the sloping roof.
        xs=samples(7.455,11.52,.092)
        B.grid([[(x,s*y,z) for y,z in [(.727,min(top(x)-.08,7.697)),(.841,min(top(x)-.08,7.697)),(.841,top(x)+.064),(.727,top(x)+.025)]] for x in xs],P.liner,True,rev=s<0,s=False,cap=True)
        B.tube([(x,s*.721,top(x)-.036) for x in xs],.0188,C.valance,10)
        for z1,xmin,xmax in [(8.614,8.45,10.04),(8.619,10.083,11.075)]:
            x=(xmin+xmax)/2
            A.tube([(p,s*.725,q) for p,q in box_contour(x,z1,xmax-xmin,.843,.053,n=6,pitch=.24)],.0022,C.grey,5,True)
            A.box((xmax-.081,s*.718,z1),(.029,.013,.067),C.steel,.005)
        A.box((8.64,s*.722,8.388),(.149,.008,.063),P.wall,.002,seg=1)
        decal(A,'caution',(8.64,s*.716,8.388),(0,-s,0),.142,.052)
    T.finish('F01 • Tread lights and riser returns',c)
    B.finish('F02 • Straight stair, handrails and stringers',c)
    # A softly curved, back-lit canopy over the stairway.
    B=Batch();xs=samples(6.86,11.61,.062)
    for s in [-1,1]:
        B.grid([[(x,s*y,top(x)+d) for y,d in [(0,.026),(.486,.021),(.53,.008),(.547,-.007),(.578,-.056),(.618,-.062),(.683,-.045),(.817,-.009)]] for x in xs],lambda i,j:[P.liner,P.liner,P.wall,P.wall,C.valance,C.valance,P.liner][j],rev=s<0)
    for x in [7.12,8.524,10.315,11.485]:
        A.tube([(x,y,top(x)+.019-.004*(y/.526)**2) for y in np.linspace(-.527,.527,18)],.0025,C.grey,5)
    for x,yy in [(10.11,.228),(10.88,.176),(11.177,.229)]:
        for s in [-1,1]:
            z=top(x)+.001
            B.ring((x,s*yy,z),(0,0,1),.033,.008,C.steel,18,6)
            B.cylinder((x,s*yy,z+.022),(x,s*yy,z-.002),.027,C.valance,16)
    B.box((11.025,0,10.075),(.043,.417,.108),P.wall,.011)
    for sign in (-1,1):decal(B,'exit',(11.025+.022*sign,0,10.075),(sign,0,0),.387,.082,ma=C.luminous)
    B.finish('F03 • Cove canopy, lamps and guide lights',c)
    A.finish('F04 • Hatch surrounds, step markings and trim',c)
    for x in [7.257,8.255,9.418,10.36]:
        soft('F • Linear tread wash',(x,0,top(x)-.143),(x+.19,0,h(x)),.777,2.4,lc,.694,(1,.873,.745))
    # Broad end cabinet with a raised insignia at eye level and a lit book rack.
    B=Batch();x=12.3
    B.box((x,0,U+1.087),(.256,1.554,2.175),C.pearl,.052,seg=4)
    B.box((x-.121,0,U+1.56),(.048,1.099,1.077),P.liner,.023)
    for s in [-1,1]:
        B.box((x-.127,s*.626,U+1.572),(.055,.185,1.139),C.wood,.022,seg=3)
        B.box((x-.15,s*.514,U+1.58),(.014,.014,1.105),C.gilt,.005)
    relief(B,'crane',(x-.15,0,U+1.671),(-1,0,0),.568,.016,C.steel,side=C.gilt)
    B.box((x-.191,0,U+.489),(.278,1.43,.968),C.pearl,.037)
    B.box((x-.254,0,U+.763),(.171,1.325,.374),C.taupe,.038)
    B.box((x-.251,0,U+.998),(.304,1.428,.053),C.steel,.021)
    B.box((x-.251,0,U+1.033),(.308,1.411,.033),C.pearl,.015)
    B.box((x-.371,0,U+.967),(.034,1.258,.018),C.kick,.007)
    for i in range(6):
        y=(i-2.5)*.202
        B.box((x-.364,y,U+.734),(.039,.192,.261),P.liner,.004)
        decal(B,'cover%d'%i,(x-.384,y,U+.734),(-1,0,0),.189,.251)
    B.box((x-.404,0,U+.586),(.028,1.367,.255),C.wood,.013)
    B.box((x-.417,0,U+.718),(.021,1.343,.021),C.steel,.009)
    B.box((x-.354,0,U+.108),(.076,1.369,.115),C.mid,.015)
    B.finish('U • First Class stair landing & literature cabinet',c)
    soft('F • Book rack',(x-.403,0,U+.936),(x-.293,0,U+.514),1.22,.55,lc,.044,(.768,.921,1),(0,1,0))

def aft(c,lc):
    n=15;inc=(U-M)/n
    a0=-pi/2;da=pi/(n-1)
    def h(t):return M+(.5+(t-a0)/da)*inc
    def q(t,r,z):
        return (WELL_X+r*cos(t),r*sin(t),z)
    lo,hi=RI+.036,RO-.036
    B=Batch();T=Batch();S=Batch()
    for j in range(n):
        t=a0+da*j;z=M+(j+1)*inc
        angles=np.linspace(t,t+(da if j<n-1 else .006),10)
        rows=[[q(a,r,zz) for r,zz in [(lo,z-.041),(hi,z-.041),(hi,z),(lo,z)]] for a in angles]
        B.grid(rows,lambda i,k:[P.wall,C.mid,C.seating,C.mid][k],True,s=False,rev=True,cap=True)
        tangent=Vector((-sin(t),cos(t),0))
        length=hi-lo
        def piece(delta,Z,size,height,ma,fillet):
            p=Vector(q(t,(hi+lo)/2,Z))+tangent*delta
            B.box(p,(length,size,height),ma,fillet,(0,0,t),seg=2)
        piece(.012,z-inc/2-.003,.024,inc-.006,C.dark,.002)
        piece(-.006,z-.023,.044,.052,P.al,.005)
        piece(-.008,z-.058,.014,.025,C.grip,.0033)
        for k in range(3):piece(-.018+.011*k,z+.0032,.004,.002,C.dark,0)
        for k in range(40):
            p=Vector(q(t,lo+.021+(hi-lo-.042)*k/39,z-.059))-tangent*.013
            T.cylinder(p,p-tangent*.006,.0044,C.amber,8)
    angles=np.linspace(a0,pi/2,112)
    for r,sign in [(RI,-1),(RO,1)]:
        def top(t):return h(t)+.854
        def bottom(t):return h(t)-.196
        def panel_row(a):
            r1=r+.043*sign;r2=r-.043*sign
            b0=bottom(a);z=top(a)
            return [q(a,r0,z0) for r0,z0 in [(r1,b0),(r2,b0),(r2,z-.057),(r2+sign*.003,z-.031),
                                   (r,z),(r1,z-.012)]]
        B.grid([panel_row(a) for a in angles],lambda i,j:[C.mid,P.liner,C.mid,C.steel,P.liner,P.liner][j],True,rev=sign<0,s=False,cap=True)
        for dz,offset,radius,m in [(.688,-.099,.028,C.grip),(.862,-.018,.021,C.steel),(.163,-.045,.009,C.trim)]:
            B.tube([q(a,r+offset*sign,h(a)+dz) for a in angles],radius,m,14)
        for a in np.linspace(a0+.084,pi/2-.068,9):
            zz=h(a)
            B.tube([q(a,r-.032*sign,zz+.596),q(a,r-.088*sign,zz+.598),
                    q(a,r-.099*sign,zz+.65),q(a,r-.099*sign,zz+.679)],.013,C.steel,10)
        # At the outer side the curved wall sweeps to the aft pressure liner.
        if sign>0:
            rows=[]
            for a in angles:
                x,y,_=q(a,r+.052,0)
                ceilz=surface(x,y,True)-.184
                rows.append([q(a,r+.043,zz) for zz in [M-.025,ceilz]])
            B.grid(rows,P.liner)
            for x in np.linspace(-1.47,1.47,8):
                p,y,_=q(x,r+.041,0)
                B.tube([q(x,r+.04,h(x)+.86),q(x,r+.04,surface(p,y,True)-.206)],.0024,C.corner,6)
    S.grid([[q(t,r,h(t)-.19) for r in [RI,RO]] for t in angles],P.liner,rev=True)
    # Centre drum, a solid curved enclosure beneath the head of the stairs.
    S.grid([[q(t,RI-.024,zz) for zz in [M+.001,U+.926]] for t in angles],C.flax)
    S.poly([q(t,RI-.022,U+.924) for t in angles],P.wall)
    S.box((WELL_X-.018,0,U+.465),(.041,2*RI,.923),C.flax,.016)
    S.tube([q(a,RI-.027,U+.933) for a in angles],.018,C.steel,10)
    S.box((WELL_X-.047,0,U+.653),(.02,.431,.166),P.liner,.009)
    decal(S,'stair2',(WELL_X-.058,0,U+.653),(-1,0,0),.413,.134)
    # Upper-deck guard over the lower landing.
    S.box((WELL_X,-(RO+RI)*.5,U+.475),(.061,RO-RI+.056,.955),P.liner,.028)
    S.cylinder((WELL_X,-RO-.02,U+.963),(WELL_X,-RI+.041,U+.963),.027,C.steel)
    for u in [-1,1]:
        a=pi*.5*u
        S.box((WELL_X-.002,u*(RI+RO)/2,(M if u<0 else U)+.003),(.06,RO-RI,.006),C.steel,.002)
    for t in [-1.29,-.19,.93]:
        x,y,_=q(t,1.159,.0)
        z=min(h(t)+1.93,surface(x,y,True)-.285)
        soft('Aft • Spiral lighting',(x,y,z),(x,y,h(t)),.449,1.32,lc,.34)
    B.finish('R01 • Radiused stair & handrails',c)
    S.finish('R02 • Balustrade, newel & soffit',c)
    T.finish('R03 • Tread light clusters',c)
def forward_entry(c,lc):
    B=Batch()
    # Pilots sit between the two passenger decks on their own raised platform.
    for i in range(4):
        x=6.515-i*.242
        z=M+(i+1)*.1875
        B.box((x-.125,0,(M+z)*.5),(.255,.94,z-M),C.dark,.011)
        B.box((x-.125,0,z-.003),(.253,.944,.011),C.seating,.005)
        B.box((x,0,z-.019),(.04,.945,.042),C.buckle,.004)
        B.box((x+.021,0,z-.042),(.009,.896,.009),C.olive)
    for s in (-1,1):
        for j in range(4):
            x=6.515-j*.242;z=M+(j+1)*.1875+.279
            B.box((x-.138,s*.522,(M+z)*.5),(.271,.103,z-M),P.liner,.022)
        B.tube([(6.531,s*.507,5.48),(6.523,s*.509,5.986),(6.487,s*.51,6.076),(5.874,s*.514,6.531),
                (5.654,s*.544,6.541),(5.575,s*.54,6.451)],.023,C.steel,12)
        # Fill the shoulder on either side of the door.
        for j,(p,t) in enumerate([(1.1,1.044),(1.916,.533)]):
            B.box((5.514,s*p,6.389),(.081,t,2.483),P.liner,.027)
            B.box((5.564,s*p,6.371),(.023,t-.045,2.284),C.shell,.011)
        B.box((5.55,s*2.174,6.374),(.143,.15,2.442),P.wall,.016)
        B.box((5.507,s*.515,6.881),(.075,.139,2.241),P.wall,.024)
        B.box((5.61,s*1.572,6.492),(.119,.095,.306),P.wall,.027)
        B.box((5.68,s*1.572,6.492),(.033,.092,.243),C.mid,.015)
    B.box((5.522,0,5.524),(.073,1.29,.754),P.sill,.016)
    B.box((5.529,0,8.084),(.079,2.593,.414),P.liner,.025)
    B.box((5.57,-1.166,6.81),(.032,.513,.34),C.mid,.014)
    decal(B,'fap',(5.588,-1.166,6.81),(1,0,0),.488,.303,ma=C.luminous)
    B.box((5.561,.797,6.776),(.041,.312,.116),P.liner,.016)
    decal(B,'crewonly',(5.582,.797,6.776),(1,0,0),.285,.094)
    B.finish('Flight deck approach • graded steps, entry & status panel',c)
    B=Batch()
    # Raised entrance header between the stairs. The ceiling follows the
    # pitched threshold before it rolls into the large stair canopy.
    def lintel(x):
        return 7.944-.281*trans(5.617,6.819,x)
    for s in (-1,1):
        for lo,hi,y0 in ((5.552,6.643,.502),(6.641,6.873,.724)):
            B.grid([[(x,s*y,z) for y,z in [(0,lintel(x)),(y0-.081,lintel(x)-.004),(y0-.024,lintel(x)-.017),(y0,lintel(x)-.048),(y0,7.535)]] for x in samples(lo,hi,.047)],P.liner,rev=s<0)
        B.grid([[(6.642,s*y,z) for z in [7.54,lintel(6.642)-.006]] for y in (.502,.724)],P.liner,rev=s>0)
        for x in (5.879,6.325,6.734):
            z=lintel(x)-.021
            B.ring((x,.366*s,z),(0,0,1),.033,.008,C.steel,18,6)
            B.cylinder((x,s*.366,z+.024),(x,s*.366,z-.002),.027,C.valance,16)
    B.box((5.555,0,7.904),(.028,1.034,.061),P.wall,.004)
    B.finish('M • Raised flight deck entrance header',c)
    soft('Flight steps • dome',(6.63,0,7.708),(5.49,0,6.751),.684,2.98,lc,.575)
def rest_access(c):
    B=Batch()
    x0,x1,h=CREW
    # The leaf sits in front of the sideboard. The hatch in the deck is open
    # to the lower crew module, so it remains accessible in section views.
    B.box((x0-.029,0,M+1.092),(.043,1.364,2.184),P.wall,.018)
    B.box((x1+.038,0,M+1.092),(.073,2.014,2.184),P.liner,.02)
    B.box(((x0+x1)/2,h+.045,M+1.092),(x1-x0,.065,2.184),P.wall,.014)
    B.box(((x0+x1)/2,.754,M+1.022),(x1-x0,.49,2.044),C.shell,.022)
    B.box(((x0+x1)/2,.994,M+1.139),(.653,.025,1.679),P.wall,.009)
    B.box(((x0+x1)/2,1.013,M+1.139),(.623,.017,1.641),C.shell,.007)
    decal(B,'coat',((x0+x1)/2,1.023,M+1.653),(0,1,0),.216,.066)
    B.box((x1-.18,1.035,M+.991),(.036,.039,.159),C.steel,.016)
    B.box(((x0+x1)/2,0,M+2.138),(x1-x0,1.365,.086),P.liner,.021)
    for x in [x0+.025,x1-.025]:
        B.box((x,-h-.034,M+1.013),(.058,.071,2.025),C.mid,.019)
    B.box(((x0+x1)*.5,-h-.039,M+2),(.796,.076,.184),P.wall,.017)
    B.finish('M • Lower crew rest vestibule',c)
    D=Batch()
    D.box(((x0+x1)*.5,-h-.029,M+.952),(.739,.043,1.893),P.liner,.02)
    D.box((x0+.153,-h-.067,M+.893),(.138,.049,.051),C.steel,.019)
    D.box(((x0+x1)*.5,-h-.058,M+1.55),(.326,.023,.121),C.shell,.009)
    decal(D,'crewrest',((x0+x1)*.5,-h-.071,M+1.55),(0,-1,0),.315,.096)
    decal(D,'crewonly',((x0+x1)*.5,-h-.052,M+1.355),(0,-1,0),.244,.079)
    D.finish('M • Crew rest door',c)
def build():
    fit()
    parent=collection('Stairs & flight deck approach')
    f=collection('Forward stair and upper landing',parent)
    a=collection('Rear stair and turn',parent)
    l=collection('Stair lighting',parent)
    e=collection('M • Crew access and flight deck steps',parent)
    straight(f,l);aft(a,l);forward_entry(e,l);rest_access(e)

