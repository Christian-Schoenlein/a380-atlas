"""Fuselage structure. The X origin is 7330 mm aft of the Airbus station datum.
Frame numbers follow Maintenance Facility Planning figs 44–52. Section profiles,
openings in the webs, reversals, doublers and fastener patterns are interpretive.
"""
from studio import *
from outlines import *
from skin import lpos
import joints
from types import SimpleNamespace
A=SimpleNamespace()

def station(fr):
    if fr<19:return [5.661,6.316][fr-17]
    return round(6.970+(fr-19)*.635+min(12,max(0,fr-44))*.0254,3)

def paints():
    A.edge=mat('Structure • Chromate primer','b5bf9f',.36,.41)
    A.web=mat('Structure • Web sealant','67796b',.48,.29)
    A.lap=mat('Structure • Lap strip','a4b397',.395,.35)
    A.trim=mat('Structure • Turned doubler','818976',.43,.30)
    A.fit=mat('Structure • Passivated fastener','bdac7d',.29,.62)
    A.vessel=mat('Plumbing • Wound fibreglass','aac8c5',.37,.09,noise=(188,.12,.00049))
    A.dark=mat('Plumbing • Neoprene','242e35',.55,.14)
    A.hose=mat('Plumbing • Polyethylene hose','267fa8',.43,.072)
    A.waste=mat('Plumbing • Ribbed duct','657775',.46,.17)
    A.flange=mat('Plumbing • Cadmium-plated','b1975e',.27,.64)
    A.lug=mat('Plumbing • Base lug','68716d',.3,.51)

def apertures(s):
    squares=[]
    for deck,ds,z in [('M',MD,6.187),('U',UD,8.951)]:
        for i in range(len(ds)):
            x,zc,w,h=door(deck,i)
            squares.append((x,zc,w/2+.088,h/2+.113,False))
        for x in windows(deck):
            squares.append((x,z,.228,.292,True))
    if s==1:
        for x,z,w,h in CARGO:squares.append((x,z+h/2,w/2+.081,h/2+(.18 if x>50 else .098),False))
    return squares

def free_ranges(x,squares):
    lo,hi=-pi/2,pi/2
    for xc,zc,w,h,win in sorted(squares,key=lambda a:a[1]):
        if abs(xc-x)>w+.041:continue
        bottom=angle(x,zc-h);top=angle(x,zc+h)
        if bottom>lo:yield lo,bottom
        lo=max(lo,top)
    if lo<hi:yield lo,hi

def hoops(col,side,s,squares):
    # Z section, complete with both flanges, inside the pressure boundary.
    for fr in range(17,98):
        x=station(fr);b=Batch()
        reinforced=42<=fr<=56 or fr in (19,22,38,74,95,97)
        r=.139 if reinforced else .117
        k=.038 if reinforced else .03
        profile=[(-k,.043),(.005,.043),(.005,r-.009),(k,r-.009),(k,r),(-.005,r),(-.005,.051),(-k,.051)]
        for t1,t2 in free_ranges(x,squares):
            if t2-t1<.006:continue
            ts=np.linspace(t1,t2,max(2,ceil((t2-t1)*38))+1)
            rows=[[lpos(x+dx,t,s,d) for dx,d in profile] for t in ts]
            b.grid(rows,lambda i,j:A.edge if j in (0,2,4,6) else P.stringer,True,s=False,rev=s>0,cap=True)
            if fr%4==0 or reinforced:
                for t in ts[1:-1:4]:
                    a=lpos(x-.0055,t,s,.082)
                    b.cylinder(a,(a[0]-.006,a[1],a[2]),.007,A.fit,6)
            # Forged splices at the floor levels.
            for z in [4.996,7.757]:
                t=angle(x,z)
                if not t1+.032<t<t2-.032:continue
                for d in (-1,1):
                    plate=[(.004,r-.045),(.058,r-.045),(.058,r-.007),(.004,r-.007)]
                    b.grid([[lpos(x+d*u,t+h,s,r0) for u,r0 in plate] for h in [-.019,0,.019]],A.edge,True,s=False,rev=d==s,cap=True)
                    for h in [-.013,.013]:
                        p=lpos(x+.057*d,t+h,s,r-.026)
                        b.cylinder(p,(p[0]+.006*d,p[1],p[2]),.009,A.fit,6)
        if 16<x<37:joints.trim(b,joints.roots)
        ob=b.finish('%s • FR %02d   /   STA %05d'%(side,fr,round((x+7.33)*1000)),col)
        ob['frame']=fr;ob['station_mm']=round((x+7.33)*1000)

def rails(col,side,s,squares):
    # Resolve opening boundaries as real breaks in individual formed sections.
    b=Batch()
    ts=np.linspace(-pi/2+.024,pi/2-.024,61)
    breaks=[5.609,57.144]+[max(5.609,min(57.144,x+u*w)) for x,z,w,h,win in squares for u in (-1,1)]
    xx=sorted(set(round(k,5) for k in breaks))
    xs=sorted(set([v for l,r in zip(xx,xx[1:]) for v in np.linspace(l,r,max(1,ceil((r-l)/.292))+1)]))
    profile=((-1,.011),(1,.011),(1,.018),(.16,.018),(.16,.039),(-.16,.039),(-.16,.018),(-1,.018))
    def row(x,t):
        u=.023/section(x)[0]
        return [lpos(x,t+k*u,s,d) for k,d in profile]
    by_x=[[q for q in squares if abs((l+r)*.5-q[0])<q[2]] for l,r in zip(xs,xs[1:])]
    for i,t in enumerate(ts):
        run=[]
        for j,(l,r) in enumerate(zip(xs,xs[1:])):
            mid=(r+l)/2
            z=z_of(mid,sin(t))
            if any(abs(q[1]-z)<q[3]+.025 for q in by_x[j]):
                if run:b.grid(run,A.lap,True,s=False,rev=s<0,cap=True)
                run=[];continue
            if not run:run=[row(l,t)]
            run.append(row(r,t))
        if run:b.grid(run,A.lap,True,s=False,rev=s<0,cap=True)
    joints.trim(b,joints.roots)
    b.finish(side+' • Rolled stringers, 61 runs',col)
    b=Batch()
    for x,z,w,h,win in squares:
        if win:
            rx=.183;rz=.202;h-=.018;w-=.015
        else:
            rx=.197;rz=.214
        outer=box_contour(x,z,w*2,h*2,rx,rz,n=5,pitch=.125)
        uv=to_domain(outer)
        def band(q,d):
            centre=angle(x,z)
            return [lpos(x+q*(a-x),centre+q*(u-centre),s,d) for a,u in uv]
        q=.819 if win else 1-.057/max(h,w)
        rows=[band(q,.015),band(1,.015),band(1,.048),band(q+.03,.048),band(q+.03,.087),band(q,.087)]
        b.grid(rows,lambda i,j:A.edge if i in (0,2,4) else A.trim,True,True,s=False,rev=s>0)
        for j in range(1,len(outer),3 if win else 2):
            a=rows[1][j]
            b.cylinder(a,(a[0],a[1]+.005*s,a[2]),.0071,A.fit,6)
    b.finish(side+' • Machined window rings and door surrounds',col)

def beams(col):
    for z,label in ((5.15,'Main'),(7.90,'Upper')):
        b=Batch()
        for fr in range(17 if z<6 else 20,98):
            x=station(fr)
            y=min(half(x,z-.048),half(x,z-.159))-.123
            t=.054 if fr in [19,30,38,42,44,56,59,61,73,81,91,95] else .042
            cut=0
            if z<6:
                if 18.45<x<19.428:cut=.441
            else:
                if x<7.4:continue
                if x<11.55:cut=.875
                if x>55.16:cut=sqrt(max(0,1.71**2-max(0,x-55.37)**2))+.033
            for l,r in [(-y,-cut),(cut,y)] if cut>.001 else [(-y,y)]:
                if r-l<.057:continue
                my=(l+r)/2
                b.box((x,my,z-.101),(.014,r-l,.103),P.stringer)
                for q in (.052,.151):
                    b.box((x,my,z-q),(2*t,r-l,.012),A.edge)
                for yy in np.linspace(l+.059,r-.059,max(2,round((r-l)/.46))):
                    b.box((x,yy,z-.101),(.058,.013,.092),A.lap)
                    for d in [-1,1]:
                        b.cylinder((x+.025,yy,z-.101+.026*d),(x+.034,yy,z-.101+.026*d),.0085,A.fit,6)
        b.finish(label+' • Floor beams and shear clips',col)
    b=Batch()
    # Vertical supports below the aisle tracks, upstream of the stair wells.
    for x in [7.6,8.25,8.89,9.52,10.15,10.79]:
        for d in (-1,1):b.box((x,d*.876,7.798),(.137,.052,.11),A.lap)
    b.finish('Front stair sill • Attachment clips',col)

def diaphragm(col):
    b=Batch();x0=57.155
    zmid=section(x0)[3]
    def q(t,r):
        x=x0+.173*(1-r*r)
        w,lo,hi,mid=section(x)
        return (x,r*(w-.094)*cos(t),mid+r*(z_of(x,sin(t))-mid-.074*sin(t)))
    ts=np.linspace(0,2*pi,145)[:-1]
    b.grid([[q(t,r) for t in ts] for r in np.linspace(.002,1,25)],A.web,True,rev=True)
    b.poly([q(t,.002) for t in ts],A.web)
    for r in (.135,.52,.86,.992):
        b.tube([q(t,r) for t in ts],.036 if r>.9 else .019,A.edge,9,True)
    for t in ts[::4]:
        b.tube([q(t,r) for r in np.linspace(.134,.98,19)],.014,A.lap,7)
        for r in (.52,.86,.99):b.ball(q(t,r),(.026,.019,.019),A.fit,7,5)
    b.cylinder((57.286,0,zmid),(57.337,0,zmid),.376,A.lap,48)
    b.finish('Dished aft pressure bulkhead',col)

def build():
    paints()
    c=collection('11   Airframe')
    for s,where in [(-1,'Port'),(1,'Starboard')]:
        col=collection(where+' • Body frames',c)
        squares=apertures(s)
        hoops(col,where,s,squares)
        rails(col,where,s,squares)
    cockpit_frames(collection('Flight deck frames',c))
    beams(collection('Floor structure',c))
    diaphragm(collection('Pressure bulkhead',c))
    reservoirs(collection('Water and waste tanks',c))


def vessel(col,label,centre,ax,length,head,litres,clean=False):
    a=Vector(ax);o=Vector(centre);k=Vector((0,0,1));n=k.cross(a)
    r=sqrt((litres*.001)/(pi*(length-2*head/3)))+.005
    b=Batch()
    def rim(d,rad):
        return [o+a*d+rad*(n*c+k*s) for c,s in circle(48)]
    h=length/2-head
    ts=np.linspace(-pi/2+.011,0,13)
    profiles=[(head*sin(t)-h,r*cos(t)) for t in ts]
    b.grid([rim(d,rad) for d,rad in profiles+[(-d,rad) for d,rad in reversed(profiles)]],A.vessel,True,cap=True)
    for dr in (-1,1):
        for off in (.018,.043,.071):
            b.ring(o+a*dr*(h-off),a,r+.001,.0052,A.lap,44,6)
        tip=o+a*dr*length/2
        b.cylinder(tip-a*.025,tip+a*.015,.083,A.lug,24)
        b.cylinder(tip+a*.014,tip+a*.027,.061,A.flange,24)
        for cc,ss in circle(8):
            m=tip+a*.016+n*.072*cc+k*.072*ss
            b.cylinder(m,m+.006*a,.006,P.nickel,6)
        # Strap, liner, saddles and brackets.
        d=dr*(h-.139);p=o+d*a
        for w,rad,ma in [(.063,r+.006,A.dark),(.052,r+.012,P.nickel),(.037,r+.013,A.edge)]:
            b.grid([rim(d-w/2,rad),rim(d+w/2,rad)],ma,True)
        for q in (-1,1):
            m=p+n*(r+.016)*q-k*.078
            z=(r*.76)
            b.box(m,(.066,.066,.094),A.lug,.007)
            b.box(m-k*(z/2),(.045,.044,z),A.edge,.003)
            b.box(m-k*z,(.092,.075,.026),A.edge,.003)
            for sign in (-1,1):
                m1=m+.034*n*q+k*(.025*sign)
                b.cylinder(m1,m1+n*q*.006,.008,A.fit,6)
        if not clean:
            p=o+a*dr*.239+k*(r-.019)
            b.cylinder(p,p+k*.054,.125,A.lug,28)
            b.ring(p+k*.047,k,.118,.008,A.flange,36,8)
            b.cylinder(p+k*.054,p+k*.083,.079,A.dark,24)
            b.cylinder(p+k*.079,p+k*.12,.071,P.al,24)
            for cc,ss in circle(10):
                u=p+k*.054+n*.098*cc+a*.098*ss
                b.cylinder(u,u+k*.011,.007,P.al,6)
    if clean:
        p=o-k*.01+k*r+a*.212
        b.cylinder(p,p+k*.033,.036,P.nickel,20)
        b.cylinder(p+k*.033,p+k*.061,.023,A.flange,8)
        b.cylinder(p+k*.061,p+k*.092,.015,A.hose,14)
    else:
        p=o+k*(r+.083)+a*.239
        t=n*-copysign(1,o.y)
        pts=[p,p+t*.133,p+t*.171-k*.016,p+t*.203-k*.055,p+t*.223-k*.155]
        b.tube(pts,.046,A.waste,16)
        for u in [.069,.117]:b.ring(p+t*u,n,.046,.0065,A.flange,18,6)
    ob=b.finish(label,col)
    ob['nominal_litres']=round(litres,2)
    return r
def reservoirs(col):
    for s,k in [(-1,'L'),(1,'R')]:
        b=Batch()
        for i in range(3):
            x=31.087+.635*i
            vessel(col,k+str(i+1)+' · Potable water',(x,s*2.062,4.478),(0,s,0),1.386,.125,1700/6,True)
            b.tube([(x,s*2.274,4.835),(x,s*2.274,4.869),(x,s*2.262,4.887),(x,s*2.249,4.89),(x,s*1.632,4.89)],.014,A.hose,12)
            for y in [2.171,1.975,1.734]:
                b.cylinder((x,s*(y-.016),4.89),(x,s*(y+.016),4.89),.019,A.flange,8)
            for y in [1.617,2.50]:
                b.box((x,s*y,4.155),(.584,.079,.053),A.edge,.006)
        b.tube([(30.83,s*1.632,4.89),(32.624,s*1.632,4.89)],.022,P.al,16)
        for x in [30.912,31.087,31.722,32.357,32.56]:
            b.cylinder((x-.032,s*1.632,4.89),(x+.032,s*1.632,4.89),.032,A.hose,10)
        for y in [1.633,2.49]:
            b.box((31.726,s*y,4.114),(1.916,.065,.044),A.lug,.005)
        b.finish(k+' · Supply rails and common manifold',col)
        vessel(col,k+' · Main wastewater',(53.273,.514*s,4.375),(1,0,0),1.438,.22,675)
        vessel(col,k+' · Upper wastewater',(54.767,.571*s,4.513),(1,0,0),1.310,.172,373)
        b=Batch()
        for x0,x1,y,z in [(52.695,53.843,.514,3.966),(54.224,55.25,.571,4.192)]:
            y*=s
            for d in (-1,1):
                b.box(((x0+x1)/2,y+d*.197,z),(x1-x0,.077,.064),A.lap,.005)
            for x in [x0+.141,x1-.141]:
                b.box((x,y,z-.048),(.079,.74,.042),A.lug,.003)
        b.tube([(52.674,s*1.111,4.338),(53.664,s*1.111,4.338),(53.792,s*1.14,4.37),(53.938,s*1.142,4.49),(54.071,s*1.123,4.52),(55.092,s*1.123,4.52)],.048,A.waste,12)
        for x in (52.784,53,53.354,53.647,54.181,54.62,55.024):
            y=(1.111 if x<54 else 1.123)*s
            z=4.338 if x<54 else 4.52
            b.cylinder((x-.026,y,z),(x+.026,y,z),.055,P.al,12)
            b.ring((x,y,z),(1,0,0),.056,.009,A.flange,16,6)
        b.finish(k+' · Aft tank racks & collectors',col)


# MFP fig. 2-3-0, stations on the crown differ locally from the lower bay.
FOREHEAD=[('5',8789),('6',9114),('7',9437),('8',9763),('9',10083),
          ('10',10406),('11A',10805),('12',11128),('13',11453),('14',11778),
          ('15',12053),('15A',12355),('16A',12657)]

def cockpit_frames(col):
    panes=[pane_domain(canopy(i)) for i in range(3)]
    def opening(x):
        # The reveal grows in the return to the acoustic wall. Allow for the
        # flange on each frame and trim stringers short of the forged surround.
        ts=[q[abs(q[:,0]-x)<.086,1] for q in panes]
        ts=np.concatenate(ts)
        if not len(ts):return 2.,-2.
        return min(ts)-.052,min(pi*.5,max(ts)+.052)
    stations=np.linspace(1.506,5.607,115)
    limits=[opening(x) for x in stations]
    def keep(x,y,z):
        # Cowl relief, wiper drive pocket, local pressure probe doubler
        # and a cut-back at the intersection of the stair lintel.
        return min(max(abs(x-2.321)-.413,abs(z-6.69)-.166),
                   max(abs(x-3.801)-.078,abs(z-6.12)-.112),
                   max(5.41-x,abs(z-7.5)-.148))
    for s,where in [(-1,'Port'),(1,'Starboard')]:
        for label,mm in FOREHEAD:
            x=(mm-7330)/1000
            b=Batch()
            lo=angle(x,5.825);hi=pi/2
            left,right=opening(x)
            profile=[(-.022,.035),(.021,.035),(.021,.042),(.003,.042),(.003,.085),(.012,.085),(.012,.091),(-.019,.091),(-.019,.085),(-.004,.085),(-.004,.042),(-.022,.042)]
            for a,c in ((lo,min(hi,left)),(max(lo,right),hi)):
                if c-a<.014:continue
                ts=np.linspace(a,c,max(3,round(56*(c-a))))
                b.grid([[lpos(x+dx,t,s,d) for dx,d in profile] for t in ts],lambda i,j:A.edge if j in (0,5,6,7) else P.stringer,True,s=False,rev=s>0,cap=True)
                for t in ts[1:-1:3]:
                    p=Vector(lpos(x-.004,t,s,.064))
                    b.cylinder(p,p-Vector((.004,0,0)),.006,A.fit,7)
            joints.trim(b,keep)
            if b.f:
                ob=b.finish(where+' • Flight deck FR '+label+'   /   STA '+str(mm),col)
                ob['flight_frame']=label;ob['station_mm']=mm
        b=Batch();prof=((-1,.015),(1,.015),(1,.019),(.14,.019),(.14,.032),(-.14,.032),(-.14,.019),(-1,.019))
        for t in np.linspace(.134,1.546,23):
            rows=[]
            for x,(l,r) in zip(stations,limits):
                if z_of(x,sin(t))<5.844 or l-.016<t<r+.016:
                    if len(rows)>1:b.grid(rows,A.lap,True,s=False,rev=s<0,cap=True)
                    rows=[];continue
                rows.append([lpos(x,t+i*.0071,s,d) for i,d in prof])
            if len(rows)>1:b.grid(rows,A.lap,True,s=False,rev=s<0,cap=True)
        joints.trim(b,keep)
        b.finish(where+' • Forehead stringers and glazing relief',col)

