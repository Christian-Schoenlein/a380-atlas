"""A380 • static nose section study. Representative interior fit-out, metres."""
from studio import *
from section import section, point, half, surface, angle
from random import Random

X=Vector((1,0,0)); Y=Vector((0,1,0)); Z=Vector((0,0,1))
SIDES=((-1,'LH'),(1,'RH'))
STATIONS=(1.54,2.095,2.65,3.205,3.76,4.315,4.87,5.365)

def finishes():
    class Metals: pass
    p=Metals()
    for key,c,r,m in [
        ('zinc','a6ad76',.45,.28),('rib','9cae98',.44,.32),('web','819780',.48,.29),
        ('jade','566b64',.49,.18),('alloy','b6c0bf',.32,.68),('tin','d0d5cf',.26,.74),
        ('gold','ad895f',.36,.62),('alodine','c4ad83',.36,.55),('steel','576871',.32,.67),
        ('seal','202531',.62,.08),('void','0c1116',.72,0),('mouse','919a9c',.41,.2),
        ('black','222830',.40,.26),('slate','39434a',.39,.31),('teal','276185',.41,.3),
        ('blue','288acc',.36,.38),('ivory','e5e4d4',.43,.07),('oat','bdbba9',.44,.20),
        ('red','ac3929',.38,.22),('wine','71352c',.47,.15),('honey','e4ad43',.40,.19),
        ('wire','c96229',.50,.09),('sky','5599b6',.45,.09),('cream','d3c09d',.51,.1),
        ('hatch','768393',.37,.17),('plane','c1c6c2',.45,.18),('array','f6e5bb',.43,.17),
        ('cell','836f53',.47,.25),('foil','a7b3b0',.38,.53),('rubber','424547',.62,.06)]:
        grain=(132,.15,.00034,.14) if m>.2 else (286,.10,.00018,.07)
        setattr(p,key,mat('Nose bay • '+key,c,r,m,noise=grain))
    p.tags=imgmat('Nose bay • etched legends and mesh screens',ASSET/'equipment/inventory.png',rough=.38,metal=.13)
    return p

def print_plate(b,p,index,center,u,v,w,h):
    i=index%8;j=index//8
    # Crop the punched sheet to preserve round holes on tall grilles.
    a_scale=min(1.,w/(2*h)) if index>=56 else 1.
    d_scale=min(1.,2*h/w) if index>=56 else 1.
    b.poly([tuple(Vector(center)+u*(k*w)+v*(l*h)) for k,l in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],
           p.tags,uv=[((i+.5+(a-.5)*a_scale)/8,1-(j+.5+(d-.5)*d_scale)/8) for a,d in ((.012,.98),(.988,.98),(.988,.02),(.012,.02))])

def rounded(path,cut=.04,steps=4):
    a=list(map(Vector,path))
    out=[a[0]]
    for l,m,r in zip(a,a[1:],a[2:]):
        d=min(cut,(l-m).length*.45,(r-m).length*.45)
        u=m+unit(l-m)*d;v=m+unit(r-m)*d
        for i in range(steps+1):
            t=i/steps;out.append(u*(1-t)**2+2*t*(1-t)*m+v*t*t)
    return out+[a[-1]]

def plate(b,pts,delta,ma):
    # A planar formed plate, including both faces and the folded edge.
    a=list(map(Vector,pts));d=Vector(delta)
    b.grid([a,[q+d for q in a]],ma,closed=True,cap=True,s=False,
           rev=(a[1]-a[0]).cross(a[2]-a[1]).dot(d)<0)

def bolt(b,q,n,p,r=.008):
    a=Vector(q);b.cylinder(a,a+n*r*.28,r*1.35,p.steel,10)
    b.cylinder(a+n*r*.27,a+n*r*.94,r,p.tin,6)

def forebody(root,p):
    col=collection('EQ 01    Radome • internal returns & front wall',root)
    # The split line follows skin.paint_details. The upper portion is cropped
    # at flight-deck level, as are the cut ends of the two dark reveals.
    def ring_point(t,s,d,dx):
        x=1.27+.087*sin(t)
        x,y,z=point(x,t,s)
        return Vector((x+dx,y-s*d*cos(t),z-d*sin(t)))
    def face(y,z):
        return Vector((1.322+.056*(z-4.815),y,z))
    for s,side in SIDES:
        b=Batch()
        # A shallow composite nose return joins the inner strips at their tips.
        rows=[]
        for x in np.linspace(.035,.132,9):
            rows.append([(x,y-s*.041*cos(t),z-.041*sin(t))
                         for t in np.linspace(-pi/2,pi/2,36)
                         for _,y,z in [point(x,t,s)]])
        b.grid(rows,p.oat,rev=s<0)
        b.tube(rows[-1],.008,p.cream,8)
        b.tube(rows[0],.006,p.alloy,8)
        for t in (-.83,-.185,.392,.617):
            # Thin inner lips of the radome's bonded strips.
            pts=[]
            for x in np.linspace(.132,1.283+.087*sin(t),56):
                x,y,z=point(x,t,s)
                if z>5.785:break
                pts.append((x,y-s*.041*cos(t),z-.041*sin(t)))
            b.tube(pts,.0055,p.oat,7)
            b.cylinder(pts[-2],ring_point(t,s,.073,.02),.013,p.alloy,10)
            bolt(b,ring_point(t,s,.073,.011),-X,p,.007)
            for k in range(5,len(pts),8):
                b.ball(pts[k],(.008,.009,.009),p.alloy,8,4)
        b.finish('EQ '+side+' • dielectric shell edge strips',col)
        b=Batch()
        ts=np.linspace(-pi/2,angle(1.33,5.79),76)
        profile=[(.051,.013),(.047,.078),(.186,.079),(.186,-.014),(.166,-.014),(.165,.017),(.142,.017),(.142,-.010),(.065,-.010)]
        b.grid([[ring_point(t,s,d,dx) for d,dx in profile] for t in ts],
               lambda i,j:[p.alloy,p.rib,p.jade,p.tin,p.steel,p.seal,p.steel,p.plane,p.tin][j],
               closed=True,cap=True,s=False,rev=s>0)
        b.tube([ring_point(t,s,.159,.006) for t in ts],.011,p.seal,9)
        for t in np.linspace(-1.38,.63,7):
            a=ring_point(t,s,.108,-.009)
            for dx,r,ma in [(.008,.042,p.alloy),(.014,.032,p.steel),(.017,.022,p.void)]:
                b.cylinder(a,a-X*dx,r,ma,20)
            for u in (-.043,.043):
                bolt(b,ring_point(t+u,s,.109,-.010),-X,p,.006)
        for t in np.linspace(-1.53,.61,39):
            a=ring_point(t,s,.078,-.01)
            b.cylinder(a,a-X*.002,.0042,p.steel,7)
        b.finish('EQ '+side+' • stepped rebate, seal & collar bushings',col)
    b=Batch()
    rows=[]
    for z in np.linspace(3.486,5.785,80):
        w=half(face(0,z).x,z)-.089
        rows.append([face(-w,z),face(w,z),face(w,z)+X*.046,face(-w,z)+X*.046])
    b.grid(rows,p.plane,True,s=False,cap=True,rev=True)
    for s,side in SIDES:
        for dy,dz in ((1.327,.36),(.785,.99)):
            a=face(.195*s,4.78)-X*.002;c=face(s*dy,4.78+dz)-X*.002
            b.tube([a,c],.002,p.mouse,6)
            for t in (.38,.61,.8,.82):
                bolt(b,a.lerp(c,t),-X,p,.006)
        outline=[(s*(.169-.087*cos(t)),5.244-.082*sin(t)) for t in np.linspace(0,pi,15)]
        outline.extend([(s*.468,5.783),(s*.122,5.783)])
        q=[face(y,z)-X*.009 for y,z in outline]
        plate(b,q,X*.008,p.slate)
        b.tube(q[-1:]+q[:-1],.017,p.mouse,8)
        b.tube([v-X*.012 for v in q[-1:]+q[:-1]],.006,p.alloy,8)
        for j in (0,7,14):bolt(b,q[j]-X*.016,-X,p,.005)
        # Angled stiffeners and the hinged lower, grey inspection cover.
        a=face(.874*s,4.046)-X*.03;c=face(0,4.51)-X*.03
        b.beam(a,c,.033,.026,p.alloy,hint=X)
        for t in np.linspace(.05,.94,5):bolt(b,a.lerp(c,t)-X*.012,-X,p,.009)
        for y in (.60,.708):
            b.box(face(s*y,3.93)-X*.022,(.075,.068,.071),p.steel,.005,seg=1)
        b.cylinder(face(s*.534,3.932)-X*.047,face(s*.769,3.932)-X*.047,.018,p.alloy,16)
        for y in (.57,.728):b.cylinder(face(s*y,3.932)-X*.047,face(s*(y+.032),3.932)-X*.047,.025,p.gold,16)
        b.beam(face(s*.423,3.59)-X*.025,face(s*.423,3.865)-X*.025,.021,.036,p.steel,hint=X)
        a=face(s*.274,3.807)
        b.cylinder(a,a-X*.029,.047,p.oat,24)
        bolt(b,a-X*.03,-X,p,.012)
    q=[(-.872,3.954),(.872,3.954),(.872,4.046),(0,4.51),(-.872,4.046)]
    plate(b,[face(y,z)-X*.009 for y,z in q],X*.008,p.hatch)
    b.beam(face(-.866,3.943)-X*.016,face(.866,3.943)-X*.016,.013,.024,p.seal,hint=X)
    b.tube(rounded([face(y,3.807)-X*d for y,d in [(-.274,.019),(-.274,.116),(.274,.116),(.274,.019)]],.05),.014,p.ivory,12)
    b.box(face(0,3.638)-X*.026,(.073,.143,.055),p.oat,.014,seg=2)
    b.finish('EQ • sloped front wall, pressed returns and lower cover',col)

def weather(root,p):
    col=collection('EQ 02    Weather array • static display',root)
    b=Batch();z=4.747
    def a(x,y=0,dz=0):return Vector((x,y,z+dz))
    for x,h,r,m in [(1.26,.076,.279,p.alloy),(1.205,.063,.234,p.jade),(1.165,.049,.218,p.tin),
                    (.915,.257,.16,p.steel),(.885,.04,.176,p.alloy),(.693,.2,.103,p.slate)]:
        b.cylinder(a(x),a(x+h),r,m,48)
        b.ring(a(x),X,r-.004,.007,p.alloy,48,7)
    for c,t in circle(12):bolt(b,a(1.26,.254*c,.254*t),-X,p,.012)
    for s in (-1,1):
        for dy in (-1,1):
            b.beam(a(.96,.124*s,.074*dy),a(.665,.224*s,.183*dy),.052,.044,p.alloy,.006)
        b.box(a(.837,s*.161),(.298,.042,.159),p.mouse,.022,seg=2)
        b.cylinder(a(.804,.174*s),a(.804,.212*s),.067,p.steel,32)
        b.cylinder(a(.804,.21*s),a(.804,.219*s),.052,p.alodine,32)
        bolt(b,a(.804,.219*s),Y*s,p,.016)
        b.tube(rounded([a(1.324,.31*s,-.15),a(1.102,.334*s,-.16),a(.889,.292*s,-.215),a(.734,.143*s,-.17),a(.664,.126*s,-.123)],.071),.015,p.seal,10)
        b.cylinder(a(1.248,.31*s,-.15),a(1.319,.31*s,-.15),.033,p.gold,16)
        b.box(a(1.118,s*.151,-.194),(.236,.085,.068),p.black,.007,seg=1)
    b.finish('EQ • weather array pedestal and cast yoke',col)
    b=Batch()
    b.cylinder(a(.635),a(.665),.426,p.alodine,104)
    for r in (.11,.25,.398):
        b.ring(a(.666),X,r,.007,p.alloy,76,6)
    for c,t in circle(16):b.beam(a(.667,.11*c,.11*t),a(.667,.419*c,.419*t),.013,.018,p.alloy,hint=X)
    # Stepped perimeter and diagonal cream combs, traced visually from a
    # frontal A380 photograph. Small dark insets are geometric surface relief.
    u=(Y-Z).normalized();v=(Z+Y).normalized()
    for j in range(-19,20):
        d=j*.023
        length=.025*round(sqrt(.452**2-d*d)/.025)
        c=a(.628)+d*v
        b.box(c,(.026,2*length,.0225),p.array,.0015,(-pi/4,0,0),seg=1)
        for k in range(round(2*length/.028)):
            q=c+u*(-length+.014+k*.028)+v*(.002 if k%2 else -.002)-X*.0131
            b.poly([q+u*dx+v*dy for dx,dy in [(-.006,-.002),(-.006,.002),(.006,.002),(.006,-.002)]],p.cell)
    b.finish('EQ • scalloped ivory weather array',col)

def well_width(x):
    return min(.806,.317+.88*max(x-1.397,0))

def crown(x):
    return 4.46-.49*max(0,min(1,(x-3.1)/1.45))

def tunnel(root,p):
    col=collection('EQ 03    Wheel well • liner and bridge',root)
    xs=sorted(set([1.397,1.953,3.10,4.55,5.956,*STATIONS,*np.linspace(1.422,5.937,51)]))
    b=Batch()
    def shape(x):
        w=well_width(x);h=crown(x);lo=surface(x,w,False)+(.095 if x<5.4 else .211)
        q=[(x,w,lo),(x,w,h-.116),(x,w-.11,h)]
        return q+[(x,-y,z) for x,y,z in reversed(q)]
    b.grid([shape(x) for x in xs],lambda i,j:p.rib if j%2==0 else p.web,s=False)
    for x in (xs[0],xs[-1]):
        plate(b,shape(x),(0.023,0,0),p.rib)
    for s,side in SIDES:
        for x in (*STATIONS,5.903):
            h=crown(x)
            q=[Vector((x,y*s,z)) for x,y,z in shape(x)[:3]]+[Vector((x,0,h))]
            for u,v in zip(q,q[1:]):
                b.beam(u,v,.053,.039,p.web,hint=None if u.z==v.z else (0,1,0))
            b.beam(q[0]+s*Y*.019,q[1]+s*Y*.019,.071,.011,p.zinc,hint=Y)
            for t in (.15,.45,.75,.93):bolt(b,q[0].lerp(q[1],t)+s*Y*.024,s*Y,p,.009)
        for y in (.22,.539):
            b.tube([(x,y*s,crown(x)+.014) for x in xs if well_width(x)>y+.11],.018,p.jade,8)
        b.tube([(x,s*(well_width(x)+.008),crown(x)-.229) for x in xs],.019,p.alloy,10)
        for x,z in [(3.779,3.136),(5.229,2.991)]:
            # Interior pads aligned with the two upper pivots of machinery.nosegear.
            b.box((x,s*.779,z+.058),(.285,.053,.339),p.zinc,.023,seg=1)
            b.box((x,s*.743,z),(.236,.043,.202),p.web,.019,seg=1)
            b.cylinder((x,s*.721,z),(x,s*.616,z),.10,p.steel,24,.073)
            b.cylinder((x,s*.624,z),(x,s*.614,z),.088,p.tin,24)
            for dx in (-.092,.092):
                for dz in (-.077,.077):bolt(b,(x+dx,s*.72,z+dz),-s*Y,p,.009)
    # Small formed lines and cushioned clamps under the well ceiling.
    for s,side in SIDES:
        for j in range(3):
            y=(.384+.045*j)*s
            line=[(1.812,y,4.192),(1.812,y,4.372),(2.994,y,4.372),
                  (4.563,y,3.862),(5.69,y,3.862),(5.69,y,3.541),(5.954,y,3.541)]
            b.tube(rounded(line,.082),.012,p.alloy if j!=1 else p.steel,10)
            for x in (2.183,2.973,4.707,5.107):
                a=Vector((x,y,crown(x)-(.088 if x<3 else .108)))
                b.cylinder(a-X*.026,a+X*.026,.016,p.gold,10)
                b.cylinder(a-X*.014,a+X*.014,.020,p.alloy,6)
        for x in STATIONS[1:]:
            a=Vector((x,s*.429,crown(x)-(.088 if x<3 else .108)))
            b.box(a-Z*.021,(.034,.176,.015),p.steel,.003,seg=1)
            for k in (-1,1):
                q=a+Y*k*.078
                b.box(q+Z*.048,(.034,.013,.145),p.web)
                bolt(b,q-Z*.029,-Z,p,.009)
        for x in (2.337,4.074,5.567):
            a=Vector((x,s*.798,crown(x)-.412))
            b.box(a,(.288,.018,.261),p.zinc,.008,seg=1)
            b.box(a-Y*s*.014,(.241,.016,.214),p.web,.006,seg=1)
            for dx in (-.123,.123):
                for dz in (-.114,.114):bolt(b,a+X*dx+Z*dz-Y*s*.009,-Y*s,p,.007)
            print_plate(b,p,20,a-Y*s*.024,X*s,Z,.065,.028)
    b.finish('EQ • chamfered well roof, liner webs and bearing pads',col)
    b=Batch()
    for i,(l,r) in enumerate(zip(STATIONS,STATIONS[1:])):
        w=min(well_width(l)-.084,.658)
        for s,side in SIDES:
            zz=4.592
            b.box(((l+r)/2,s*w/2,zz),(r-l-.009,w-.006,.036),p.mouse if i%2 else p.foil,.004,seg=1)
            b.beam((l,s*w,zz-.034),(r,s*w,zz-.034),.039,.044,p.alloy)
            for x in (l+.029,r-.029):
                for y in (.034,w-.034):b.cylinder((x,s*y,zz+.018),(x,s*y,zz+.021),.009,p.steel,8)
            b.box((l,s*w*.77,(crown(l)+zz)/2),(.054,.047,zz-crown(l)),p.web)
    b.finish('EQ • centre bridge panels and spacers',col)

def framing(root,p):
    col=collection('EQ 04    Floor beams and stepped return',root)
    b=Batch()
    for i,(l,r) in enumerate(zip(STATIONS,STATIONS[1:])):
        w=half(l,5.789)-.106
        b.box(((l+r)/2,0,5.77),(r-l-.003,2*w,.039),p.rib if i%2 else p.plane,.003,seg=1)
    for x in STATIONS:
        w=half(x-.044,5.75)-(.218 if x>5.3 else .097)
        for h,g,k in ((5.739,.021,.092),(5.676,.108,.018),(5.614,.018,.102)):
            b.box((x,0,h),(k,2*w,g),p.zinc if k>.05 else p.web)
        for t in np.arange(.16,w-.024,.237):
            for s,_ in SIDES:
                # Shaded stamped recesses in the transverse floor beams.
                a=Vector((x,s*t,5.675))
                for d in (-1,1):
                    b.cylinder(a+d*X*.009,a+d*X*.011,.043,p.rib,16)
                    b.cylinder(a+d*X*.011,a+d*X*.012,.033,p.jade,16)
                bolt(b,(x,s*t,5.605),-Z,p,.009)
    for s,side in SIDES:
        for i,y in enumerate((.47,1.016,1.71,2.187)):
            l=STATIONS[[0,0,3,5][i]]
            b.box(((l+5.435)*.5,s*y,5.594),(5.435-l,.045,.026),p.alloy)
    # Main-deck step, just ahead of the sandwich board at X 5.47.
    b.box((5.442,0,5.330),(.025,5.046,.852),p.web,.005,seg=1)
    for y in np.linspace(-2.475,2.475,13):
        b.box((5.411,y,5.288),(.048,.038,.713),p.rib)
        for z in (4.997,5.495):bolt(b,(5.457,y,z),X,p,.011)
    for x in (5.572,5.988,6.412):
        w=half(x-.047,4.865)-.272
        b.box((x,0,4.9),(.026,2*w,.058),p.web)
        b.box((x,0,4.861),(.078,2*w,.021),p.zinc)
    b.finish('EQ • flight floor crossmembers and deck step',col)
    for s,side in SIDES:
        col=collection('EQ 05    '+side+' • lower shell structure',root)
        b=Batch();rivets=Batch()
        def xyz(x,t,d):
            _,y,z=point(x,t,s)
            return Vector((x,y-s*d*cos(t),z-d*sin(t)))
        def span(x):
            return -acos((well_width(x)+.053)/section(x)[0]),angle(x,5.747)
        for x in STATIONS:
            low,high=span(x)
            ts=np.linspace(low,high,39)
            # Thin channel webs with rolled lips, open to the inside.
            profile=[(-.034,.05),(.034,.05),(.034,.062),(-.012,.062),(-.012,.125),(.026,.125),(.026,.139),(-.023,.139),(-.023,.062),(-.034,.062)]
            b.grid([[xyz(x+dx,t,d) for dx,d in profile] for t in ts],
                   lambda i,j:p.web if j in (3,7) else p.rib,closed=True,cap=True,s=False,rev=s>0)
            for t in ts[1:-1:2]:
                pt=xyz(x,t,.139)
                a=Vector((0,-s*cos(t),-sin(t)))
                rivets.cylinder(pt,pt+a*.006,.008,p.alloy,8)
            # Kneed brackets under each beam.
            q=xyz(x,high,.114)
            b.beam(q-Z*.267,q-s*Y*.245-Z*.104,.042,.034,p.zinc,hint=X)
        b.finish('EQ '+side+' • rolled frames and knees',col)
        rivets.finish('EQ '+side+' • frame fasteners',col)
        b=Batch()
        # Stagger the longerons as the section widens, leaving open cutaway views.
        for t in (-1.18,-.97,-.765,-.562,-.348,-.119,.116,.324,.526):
            xs=[x for x in np.linspace(1.413,5.452,56) if span(x)[0]+.016<t<span(x)[1]-.016]
            if len(xs)<2:continue
            b.grid([[xyz(x,t+ang,d) for ang,d in [(-.011,.023),(.011,.023),(.011,.031),(.005,.031),(.005,.053),(-.005,.053),(-.005,.031),(-.011,.031)]] for x in xs],
                   lambda i,j:p.zinc if j==4 else p.rib,closed=True,cap=True,rev=s<0,s=False)
        b.finish('EQ '+side+' • conformal longitudinal channels',col)

def cartridge(b,tags,p,s,x,y,z,w,h,idx,kind,rng):
    # The front plane's horizontal axis is reversed across the aircraft so all
    # inventory artwork reads left to right from the corresponding cut side.
    u=-s*X;n=s*Y
    a=Vector((x,s*y,z))
    def q(dx,dz,d=0):return a+u*dx+n*d+Z*dz
    def box(dx,dz,d,bw,bh,bd,ma,r=0):
        b.box(q(dx,dz,d),(bw,bd,bh),ma,r,seg=1)
    def disc(dx,dz,d,r,length,ma,k=10):
        b.cylinder(q(dx,dz,d),q(dx,dz,d+length),r,ma,k)
    def label(i,dx,dz,bw,bh,d=.001):
        print_plate(tags,p,i,q(dx,dz,d),u,Z,bw,bh)
    ma=[p.black,p.slate,p.black,p.teal,p.alodine,p.black,p.alloy,p.black][kind]
    d=.382 if y>1.3 else .266
    body=rng.choice([p.steel,p.alloy,p.slate,p.black])
    box(0,0,-d*.5-.008,w-.005,h-.008,d,body,.005)
    box(0,0,-.007,w,h,.014,ma,.004)
    for dz in (-h*.422,h*.422):
        for dx in (-w*.414,w*.414):
            disc(dx,dz,0,.0036,.003,p.tin,6)
    if kind in (0,1,3,5,7):
        box(0,h*.445,.0009,w-.005,.018,.002,p.red if kind!=3 else p.sky)
        box(0,h*.390,.0009,w-.005,.002,.001,p.ivory)
        label(idx%8,w*.041,h*.215,min(.075,w*.73),.032)
    if kind in (2,4,6):
        label(12+idx%20,0,h*.23,min(.089,w*.75),.041)
        label(48+idx%8,0,h*.061,min(.058,w*.58),.025)
    if kind in (2,4,7) or w>.186:
        span=w*.31
        b.tube(rounded([q(-span,-h*.162),q(-span,-h*.162,.054),q(span,-h*.162,.054),q(span,-h*.162)],.014,3),
               .006,p.tin if kind!=4 else p.wine,8)
        for dx in (-span,span):disc(dx,-h*.162,0,.010,.009,p.steel)
        label(56+kind%4,0,-h*.315,w*.623,.033)
    elif kind in (0,3,6):
        b.tube(rounded([q(-w*.283,h*.1),q(-w*.283,h*.1,.046),q(-w*.283,-h*.263,.046),q(-w*.283,-h*.263)],.012,3),
               .005,p.black if kind==6 else p.tin,8)
        label(56+kind%4,w*.127,-h*.13,w*.42,.072)
    else:
        for i,col in enumerate((p.teal,p.honey,p.seal)):
            disc(-.19*w,h*(.05-i*.101),0,.007,.004,p.tin)
            disc(-.19*w,h*(.05-i*.101),.004,.005,.004,col)
            box(.11*w,h*(.05-i*.101),.0008,.24*w,.004,.001,p.oat)
        label(8+idx%4,0,-h*.317,w*.64,.022)
    if kind in (4,7) and w>.15:
        for j in range(4):
            box(-w*.36+j*.008,h*.211,.001,.004,.046,.003,p.steel)
        disc(w*.363,.007,0,.012,.007,p.steel,12)
        disc(w*.363,.007,.007,.0085,.01,p.seal,12)
        box(w*.363,.007,.018,.014,.003,.003,p.alloy)
    if kind==0 and w>.125:
        for j in range(3):
            box(-w*.143,h*(.05-j*.056),.001,w*.069,.004,.002,p.oat)
        box(-w*.282,-h*.071,.042,.013,.057,.015,p.seal,.002)
    # Captive shoe and knurled knob beneath each tray.
    for dx in ((0,) if w<.17 else (-w*.321,w*.321)):
        dz=-h*.5-.006
        box(dx,dz,.003,.034,.027,.05,p.steel)
        disc(dx,dz,.025,.014,.026,p.seal,12)
        disc(dx,dz,.051,.011,.008,p.blue if kind in (0,3,4) else p.slate,10)
        disc(dx,dz,.059,.004,.002,p.alloy,6)
    if kind in (1,5) and idx%3==0:
        dx=w*.22
        for dd,rad,ma in [(0,.016,p.tin),(.009,.013,p.gold),(.018,.009,p.seal)]:
            disc(dx,-h*.275,dd,rad,.011,ma)
        for j,m in enumerate((p.ivory,p.wire,p.sky)):
            b.tube(rounded([q(dx+.004*(j-1),-h*.275,.028),q(dx+.004*(j-1),-h*.3,.074),
                            q(w*.42+.004*j,-h*.5,.087),q(w*.45+.004*j,-h*.58,.052),q(w*.47,-h*.58,-.046)],.022,3),.0026,m,6)
    # Patch of dark countersunk mesh on the upper skin.
    print_plate(tags,p,56+idx%4,q(0,h*.5-.003,-d*.48),X,Y,w*.74,d*.58)

def cabinet(col,p,s,side,i,l,r,start,levels,y,rng):
    pitch=.317
    b=Batch();body=Batch();tags=Batch();rack=i+1+(0 if s<0 else 9)
    w=r-l;cx=(r+l)/2;top=start+levels*pitch
    depth=.46 if i else .296
    for x in (l+.012,r-.012):
        for off in (0,depth):
            b.box((x,s*(y-off-.018),(start+top)/2),(.022,.035,top-start+.062),p.alodine,.003,seg=1)
            b.box((x,s*(y-off+.001),(start+top)/2),(.029,.006,top-start+.052),p.gold)
        b.beam((x,s*(y-depth),start),(x,s*y,top),.018,.016,p.alodine)
        low=surface(x,y,False)+(.227 if i>=7 else .144)
        if i==0:low=max(low,4.037)
        b.box((x,s*(y-.055),(start+low)*.5),(.019,.053,start-low),p.web)
        b.box((x,s*(y-.055),low),(.041,.084,.013),p.zinc)
        b.beam((x,s*(y-.058),low+.024),(x,s*(y-depth),start),.019,.026,p.rib)
        cap=5.601 if i<7 else 4.852
        b.box((x,s*(y-.055),(top+cap)*.5),(.022,.022,cap-top),p.rib)
        b.box((x,s*(y-.055),cap-.003),(.06,.069,.009),p.zinc)
    for j in range(levels+1):
        z=start+j*pitch
        b.box((cx,s*(y-depth/2-.022),z),(w-.034,depth+.038,.016),p.alloy,.0025,seg=1)
        b.box((cx,s*(y+.001),z-.006),(w-.022,.022,.036),p.alodine,.0025,seg=1)
        for k in range(12):
            a=Vector((cx+w*(k-5.5)/13,s*(y+.012),z-.005))
            b.cylinder(a,a+s*Y*.0012,.010,p.jade if j==0 else p.steel,8)
            b.cylinder(a+s*Y*.0012,a+s*Y*.0016,.008,p.void,8)
        for x in (l+.013,r-.013):bolt(b,(x,s*(y+.011),z),s*Y,p,.005)
        if j==levels:
            print_plate(tags,p,32+(rack-1)%16,(cx,s*(y+.015),z-.005),-s*X,Z,.058,.025)
            continue
        widths=rng.choice([(2,2,2),(2,1,1,2),(1,3,2),(3,3),(1,1,2,2),(1,1,1,1,2),(4,2)])
        if i in (0,7,8):widths=rng.choice([(3,3),(2,2,2),(2,1,3)])
        x=l+.024
        for k,n in enumerate(widths):
            dw=(w-.048)*n/6
            idx=rack*88+j*8+k
            b.box((x+dw/2,s*(y-depth*.5+.005),z+.012),(dw-.004,depth+.014,.008),p.steel)
            if idx%23==1 or (i==3 and j==2 and k==0):
                # Empty channel, slide rails, and a shadowed backing plate.
                b.box((x+dw/2,s*(y-depth+.014),z+.142),(dw-.005,.031,.247),p.slate)
                for dx in (.011,dw-.011):
                    b.box((x+dx,s*(y-depth*.5),z+.027),(.007,depth,.021),p.tin)
                print_plate(tags,p,57,(x+dw/2,s*(y-depth+.031),z+.152),-s*X,Z,dw*.73,.115)
            else:
                h=rng.choice([.232,.244,.248,.251,.258])
                kind=rng.choice([0,0,1,2,2,3,4,5,6,7]) if j%3!=1 else (1 if k==1 else 0)
                cartridge(body,tags,p,s,x+dw/2,y+.023,z+.017+h/2,dw-.009,h,idx,kind,rng)
            x+=dw
    name='EQ '+side+' %02d'%(i+1)
    b.finish(name+' • rack, trays & braces',col)
    body.finish(name+' • slide-in electronics',col)
    tags.finish(name+' • data plates & grille screens',col)

def racks(root,p):
    rng=Random(267)
    for s,side in SIDES:
        col=collection('EQ 06    '+side+' • electronics banks',root)
        for i,(l,r) in enumerate(zip(STATIONS,STATIONS[1:])):
            start,levels,y=[(4.543,3,1.165),(3.926,5,1.369),(3.624,6,1.42)][min(i,2)]
            cabinet(col,p,s,side,i,l,r,start,levels,y,rng)
        cabinet(col,p,s,side,7,5.51,5.976,3.239,5,1.507,rng)
        cabinet(col,p,s,side,8,5.976,6.442,3.239,5,1.507,rng)

def bundle(b,p,path,r,colors,ties=6):
    pts=rounded(path,.121,3)
    b.tube(pts,r*.78,p.cream,9)
    u=frame(pts[1]-pts[0])[0]
    spines=[[] for _ in colors]
    for i,pt in enumerate(pts):
        axis=unit(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)])
        u=unit(u-axis*axis.dot(u))
        v=axis.cross(u)
        for j,spine in enumerate(spines):
            t=2*pi*j/len(colors)+.15*sin(1.7*pt.x+pt.z)+.041*i
            spine.append(pt+r*.781*(u*cos(t)+v*sin(t)))
    for spine,ma in zip(spines,colors):b.tube(spine,r*.23,ma,5)
    length=sum((a-c).length for a,c in zip(pts,pts[1:]))
    for j in range(ties):
        d=(j+.37)*length/ties
        for a,c in zip(pts,pts[1:]):
            if d<=(c-a).length:
                n=unit(c-a);q=a+n*d
                b.cylinder(q-n*.007,q+n*.007,r*1.065,p.seal,12)
                if j%3==1:b.cylinder(q+n*.012,q+n*.032,r*1.056,p.ivory,12)
                break
            d-=(c-a).length

def runs(root,p):
    for s,side in SIDES:
        col=collection('EQ 07    '+side+' • services & dunnage',root)
        b=Batch()
        copper=[p.wire,p.wire,p.cream,p.sky,p.wire,p.wire,p.wine,p.wire,p.ivory,p.wire,p.wire,p.cream]
        pale=[p.ivory,p.cream,p.sky,p.ivory,p.ivory,p.cream,p.ivory,p.cream,p.sky,p.ivory,p.cream,p.ivory]
        for j in range(3):
            y=1.032+j*.071
            pts=[(1.425,s*(.694+j*.079),5.17),(1.813,s*(.77+j*.069),5.048),
                 (2.107,s*.868,4.875-j*.081),(2.265,s*.868,3.682-j*.057),
                 (2.91,s*y,3.491-j*.055),(4.31,s*y,3.432-j*.046),(5.366,s*y,3.392-j*.059),
                 (5.616,s*(y+.123),3.124-j*.043),(6.451,s*(y+.123),3.125-j*.043)]
            bundle(b,p,pts,.029,copper if j==0 else pale,21)
        for j in range(2):
            h=5.533-j*.061
            pts=[(1.48,s*.724,h-.11),(2.203,s*.754,h),(3.341,s*.777,h-.048),(4.817,s*.796,h),(5.278,s*.799,h-.037),
                 (5.314,s*.798,4.742-j*.062),(5.61,s*.859,4.716-j*.062),(6.447,s*.849,4.691-j*.064)]
            bundle(b,p,pts,.026,pale if j else copper,20)
        for i,x in enumerate(STATIONS[2:-1]):
            # Upper branch bundles descend inboard of the slide rails.
            pts=[(x-.122,s*.777,5.48),(x+.063,s*.849,5.301),(x+.083,s*.856,4.568),
                 (x+.055,s*.883,3.669),(x+.206,s*1.062,3.441)]
            bundle(b,p,pts,.028,pale if i%2 else copper,8)
            for k in range(4):
                z=3.749+k*.398
                b.tube(rounded([(x+.06,s*.856,z-.127),(x+.158,s*.877,z),(x+.371,s*.91,z+.03),
                                (x+.39,s*.982,z+.031)],.066),.012,p.cream if k%2 else p.wire,8)
                b.cylinder((x+.391,s*.915,z+.031),(x+.391,s*.973,z+.031),.022,p.gold,12)
        # Outer tray follows the stepped base of the equipment. Visible with
        # either half-shell removed, clear of the lower frame returns.
        for j in range(2):
            y=1.508+j*.037
            pts=[(2.277,s*1.376,3.948+j*.069),(2.838,s*1.482,3.811+j*.053),
                 (3.266,s*y,3.524+j*.062),(4.051,s*y,3.483+j*.057),(5.281,s*y,3.51+j*.063),
                 (5.705,s*(y+.117),3.422+j*.057),(6.438,s*(y+.142),3.424+j*.053)]
            bundle(b,p,pts,.026,copper if j else pale,17)
        for x in STATIONS[3:]:
            b.beam((x,s*1.355,3.445),(x,s*1.596,3.445),.029,.025,p.gold)
            b.box((x,s*1.587,3.519),(.029,.013,.162),p.gold)
            bolt(b,(x,s*1.594,3.505),s*Y,p,.007)
        b.finish('EQ '+side+' • woven harnesses, clips and branch looms',col)
        b=Batch()
        def duct(path,r):
            b.tube(rounded(path,.204,7),r,p.foil,24)
            for a,c in zip(path,path[1:]):
                a=Vector(a);c=Vector(c);n=unit(c-a)
                for k in range(int((c-a).length/.38)):
                    v=a.lerp(c,(k+.5)/int((c-a).length/.38))
                    b.cylinder(v-n*.023,v+n*.023,r+.008,p.rubber,24)
                    for d in (-.014,.014):b.cylinder(v+n*(d-.004),v+n*(d+.004),r+.011,p.tin,24)
        duct([(1.417,s*.49,5.189),(2.412,s*.49,5.189),(2.667,s*.49,5.338),
              (4.698,s*.49,5.338),(5.146,s*.49,5.271),(5.146,s*.49,4.502),
              (6.443,s*.49,4.502)],.109)
        for x in (2.205,3.482,4.525):
            h=5.338 if x>2.42 else 5.189
            b.tube(rounded([(x,s*.49,h),(x,s*.49,5.475),(x,s*.694,5.475)],.074),.06,p.foil,16)
            b.cylinder((x,s*.687,5.475),(x,s*.724,5.475),.068,p.steel,16)
        duct([(3.283,s*1.262,3.295),(4.325,s*1.262,3.253),(5.193,s*1.262,3.161),
              (5.774,s*1.358,3.098),(6.444,s*1.358,3.098)],.077)
        for k in range(2):
            h=3.983+.243*k
            a=Vector((1.641,s*.966,h))
            b.cylinder(a,a+X*.418,.102,p.alloy,28)
            for d in (.024,.088,.317,.406):b.cylinder(a+X*d,a+X*(d+.017),.107,p.steel,24)
            b.cylinder(a+X*.415,a+X*.509,.101,p.foil,24,.056)
            b.tube(rounded([a+X*.496,a+X*.647,(2.285,s*.969,3.657+k*.12)],.078),.055,p.foil,18)
            print_plate(b,p,16+k,a+X*.184+s*Y*.103,-s*X,Z,.089,.043)
        b.finish('EQ '+side+' • circulation trunks, sleeves and in-line canisters',col)
        b=Batch()
        for x in STATIONS[2:]:
            low=surface(x,1.406,False)+.086
            b.box((x,s*1.165,low),(.077,.477,.055),p.web)
            b.beam((x,s*.92,low+.02),(x,s*1.364,3.609),.034,.044,p.zinc,hint=X)
            b.box((x,s*.887,3.279),(.084,.114,.116),p.rib,.006,seg=1)
            bolt(b,(x,s*.948,3.277),s*Y,p,.013)
        for x in (3.446,3.987,4.529,5.071):
            b.box((x,s*1.436,3.411),(.524,.276,.021),p.mouse,.003,seg=1)
            for k in (-1,1):
                b.box((x,s*(1.436+.124*k),3.394),(.53,.019,.034),p.steel)
            print_plate(b,p,59,(x,s*1.436,3.422),X,Y,.49,.204)
        b.finish('EQ '+side+' • footboards, pads and bracing',col)

def build():
    p=finishes()
    root=collection('Forward electronics & radome')
    forebody(root,p)
    weather(root,p)
    framing(root,p)
    tunnel(root,p)
    racks(root,p)
    runs(root,p)
