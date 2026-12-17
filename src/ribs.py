"""Wing box stations traced on Airbus Maintenance Facility Planning, fig. 54.

STAs are the drawing's wing stations, in millimetres. They aren't Y offsets.
Hough peaks on the 2,025 x 2,475 figure locate each rib at the front spar.
The root is fitted to the centre section and the tips to the later 3-view.
Hole sizes, stringer run-outs and service piping are representative.
"""
from studio import *
from foils import *
STATION=[0,1035,1924,2708,3578,4448,5318,6188,7058,7867,8680,9430,10250,11110,11998,12886,13602,14492,15382,16272,17162,18052,18945,19913,20653,21470,22340,23210,24080,24950,25760,26610,27410,28225,29040,29855,30726,31626,32526,33426,34326,35226,36105,36984,37863,38742,39621,40500,41379]
RF=[2354,2298,2254,2220,2183,2145,2107,2070,2032,1997,1961,1929,1893,1858,1819,1781,1751,1713,1677,1642,1606,1571,1534,1496,1465,1431,1396,1361,1323,1291,1256,1226,1191,1160,1122,1092,1058,1021,986,950,914,880,845,810,774,740,706,670,633]
RA=[2354,2303,2300,2297,2284,2234,2231,2194,2155,2120,2085,2052,2017,1981,1943,1904,1873,1834,1794,1756,1717,1679,1640,1599,1566,1529,1492,1453,1413,1378,1340,1307,1271,1236,1196,1164,1127,1087,1050,1011,972,935,897,860,822,784,747,709,668]
_y=Spline([555,633,1251,1443,1641.5,1846,2050,2354],[39.78,38.276,25.973,21.868,17.649,13.493,9.364,3.126])

def spars(y):
    a,c=chord(y)
    slat=a+c*clamp((22.14+.7088*(y-3.57)-a)/c,.097,.192)
    f=max(slat+.162,24.29+.55*(y-4.17)+.176*max(y-14.8,0))
    k=trans(2.5,4.17,y)
    return mix(24.94,f,k),mix(27.76,27.82+.521*(y-4.17),k),mix(30.58,30.82+.523*(y-4.17),k)
def section_line(index):
    ya=_y(RA[index]);yf=_y(RF[index]);x0=spars(yf)[0];x1=spars(ya)[2]
    # The first three oblique webs terminate at the inboard closure.
    if 2<=index<=4:
        x1=mix(spars(ya)[0],x1,[.347,.614,.947][index-2])
    return x0,yf,x1,ya
def limit(x,y):
    # clearance inside the recessed spoiler beds
    a,c=chord(y);t=(x-a)/c
    spoiler=.744+.083*trans(4,17,y)-.05*trans(26,37,y)-(.1+.068*trans(9,26,y))
    top=foil(t,y,True)-.025-.053*trans(spoiler-.016,spoiler-.004,t)*(1-trans(32.135,32.31,y))
    return foil(t,y,False)+.026,top

def rib(col,side,s,index,material):
    cap,prim,seal,fit=material
    b=Batch()
    x0,y0,x1,y1=section_line(index)
    span=hypot(x1-x0,y1-y0);u=(x1-x0)/span;v=(y1-y0)/span
    def p(t,z,d=0):
        x=x0+t*u+d*v;y=y0+t*v-d*u
        za,zb=limit(x,y)
        return x,s*y,mix(za,zb,z)
    n=max(2,round(span/(.95-.395*trans(4,37,y0))))
    # Inboard and tank end closures are sealed. The other webs have turned
    # collars and U-channels, with continuous feet following the local section.
    solid=index in [0,1,9,13,22,34,35,45,48]
    thick=mix(.012,.0056,trans(8,38,y0))
    if solid:
        rows=[[p(t,0,-thick),p(t,0,thick),p(t,1,thick),p(t,1,-thick)] for t in np.linspace(0,span,5*n+1)]
        b.grid(rows,prim,True,s=False,rev=s>0,cap=True)
    else:
        for i in range(n):
            t0=(i+.5)*span/n
            a=span/n*.5
            collar=max(.094,min(.313,.53*a))
            dz=min(.27,collar*1.25/(p(t0,1)[2]-p(t0,0)[2]))
            # Polygonal annulus. Edges shared by the adjacent web stations
            # coincide even when the airfoil height changes rapidly.
            def cell(radius,offset):
                points=[]
                for c,d in circle(24):
                    k=1/max(abs(c),abs(d))
                    if radius==0:points.append(p(t0+a*c*k,.5+.5*d*k,offset))
                    else:points.append(p(t0+collar*c*radius,.5+dz*d*radius,offset))
                return points
            pos,neg=cell(1,thick),cell(1,-thick)
            for sign in (-1,1):
                b.grid([cell(0,thick*sign),pos if sign>0 else neg],prim,True,s=False,rev=sign!=s)
                b.grid([cell(1.11,sign*(thick+.0004)),cell(1.039,sign*(thick+.003)),cell(1,sign*(thick+.017))],cap,True,rev=sign!=s)
            b.grid([cell(1,thick+.017),cell(1,-thick-.017)],fit,True,rev=s<0)
    for h in (0,1):
        dv=.023 if h==0 else -.023
        rows=[]
        for t in np.linspace(0,span,5*n+1):
            q=[p(t,h,d) for d in (-.039,.039)]
            rows.append(q+[(x,y,z+dv) for x,y,z in reversed(q)])
        b.grid(rows,cap,True,s=False,rev=(h==0)==(s==1),cap=True)
    for t in np.linspace(.016,span-.016,n+1):
        for d in [-1,1]:
            a=p(t,.016,d*(thick+.014));z2=p(t,.984,d*(thick+.014))[2]
            b.box((a[0],a[1],(a[2]+z2)/2),(.026,.036,z2-a[2]),cap,rot=(0,0,atan2(v*s,u)))
            for h in (.09,.91):
                pt=p(t,h,d*(thick+.0325))
                b.cylinder(pt,(pt[0]+v*d*.006,pt[1]-u*s*d*.006,pt[2]),.0105,fit,6)
    ob=b.finish('%s · Rib %02d   /   STA %05d'%(side,index+1,STATION[index]),col)
    ob['Wing station (mm)']=STATION[index];ob['Rib']=index+1
    if solid:ob['Closure web']=True
    return ob

def stringers(col,side,s,material):
    cap,prim,seal,fit=material
    b=Batch()
    for i,desc in enumerate(('Front','Intermediate','Rear')):
        ys=np.linspace(2.49,14.618 if i==1 else 38.276 if i==0 else _y(668),77 if i==1 else 211)
        rows=[[],[],[]]
        for y in ys:
            x=spars(y)[i];z,h=limit(x,y)
            for j,(width,lo,hi) in enumerate([(.012,z,h),(.078,z-.009,z+.024),(.078,h-.024,h+.009)]):
                rows[j].append([(x-width,y*s,lo),(x+width,y*s,lo),(x+width,y*s,hi),(x-width,y*s,hi)])
        for j,r in enumerate(rows):
            b.grid(r,seal if j==0 else cap,True,s=False,rev=s==1,cap=True)
        for y in np.arange(ys[0]+.14,ys[-1],.364):
            x=spars(y)[i];lo,hi=limit(x,y)
            b.box((x,y*s,(lo+hi)/2),(.084,.024,hi-lo-.042),prim)
    b.finish(side+' · Spar webs & stiffeners',col)
    # Layered blade stringers. Half of the inner stringers run out as the
    # front and rear spars converge.
    for h in (0,1):
        b=Batch()
        for i in range(1,26):
            xs=[]
            for y in np.linspace(2.54,(37.62 if i%3==0 else 31.38 if i%2==0 else 24.36),126):
                f,m,r=spars(y);x=mix(f,r,i/26)
                lo,hi=limit(x,y);z=hi if h else lo
                t=1 if h else -1
                xs.append([(x+a,s*y,z+v*t) for a,v in ((-.026,.008),(-.026,.018),(.026,.018),(.026,.008),(.004,.008),(.004,-.028),(-.004,-.028),(-.004,.008))])
            b.grid(xs,cap,True,s=False,rev=(s>0)!=(h==1),cap=True)
        b.finish(side+(' · Top blade stringers' if h else ' · Lower blade stringers'),col)
    b=Batch()
    # Dry conduit bundles behind the rear spar. Twin braided sleeves,
    # couplings, rolled supports and a branch at each track.
    for j in range(3):
        def pt(y):
            x=spars(y)[2]+.123
            z0,z1=limit(x,y)
            return Vector((x,s*y,mix(z0,z1,.32+j*.18)))
        b.tube([pt(y) for y in np.linspace(3.64,37.28,178)],.024 if j==0 else .015,(P.al,P.dark,seal)[j],10)
        for y in np.arange(4.05,37.16,.674):
            b.cylinder(pt(y-.024),pt(y+.024),.033 if j==0 else .024,fit if j>0 else cap,9)
            if j==0:
                x=spars(y)[2];lo,hi=limit(x,y)
                b.box((x+.073,s*y,(lo+hi)*.5),(.168,.035,.56*(hi-lo)),prim)
    b.finish(side+' · Rear spar conduits & clamps',col)

def framework(col,s):
    side='L' if s<0 else 'R'
    where='Port' if s<0 else 'Starboard'
    col=collection(where+' • Wing structure',col)
    material=(mat('Structure • Chromate primer','b5bf9f',.36,.41),P.stringer,
              mat('Structure • Web sealant','67796b',.48,.29),mat('Structure • Passivated fastener','bdac7d',.29,.62))
    stringers(col,side,s,material)
    for j in range(len(STATION)):rib(col,side,s,j,material)
    wet_installation(collection(where+' • Integral tank fittings',col),side,s,material)


def wet_installation(col,side,s,material):
    """The box itself forms the tank. The baffles remain visible through
    the opened upper cover. Boundaries follow the public Airbus 2015 diagram."""
    cap,prim,seal,fit=material
    sleeve=mat('Wing bay • Sealed boot','384344',.52,.24)
    brass=mat('Wing bay • Passivated manifold','c5b07c',.337,.68)
    tag=mat('Wing bay • Loop colour','527272',.41,.2)
    composite=mat('Wing bay • Glass fibre','d3c7a6',.4,.15)
    def pt(y,q,h):
        f,m,a=spars(y);x=mix(f,a,q);base,top=limit(x,y)
        return Vector((x,s*y,mix(base,top,h)))
    def coupling(b,y,q,h,r):
        a,b0=pt(y-.042,q,h),pt(y+.042,q,h)
        b.cylinder(a,b0,r*1.29,sleeve,16)
        for t in (.136,.84):
            b.ring(a.lerp(b0,t),b0-a,r*1.23,r*.153,brass,18,6)
    b=Batch()
    for i,(a,z,h,r) in enumerate([(3.26,36.211,.181,.045),(3.25,28.28,.234,.032),(7.7,37.191,.758,.024)]):
        q=[.819,.882,.231][i]
        pts=[pt(y,q,h) for y in np.linspace(a,z,1+ceil((z-a)/.19))]
        b.tube(pts,r,P.al if i<2 else composite,12)
        for j in range(2,48):
            x0,y0,x1,y1=section_line(j)
            yf=mix(y0,y1,q)
            if a+.05<yf<z-.05:coupling(b,yf,q,h,r)
        for y in np.arange(a+.19,z-.07,.947 if i<2 else 1.202):
            p=pt(y,q,h)
            b.ring(p,pt(y+.02,q,h)-p,r+.003,.005,tag,16,6)
            if i==0:
                u=pt(y,q,.032)
                b.beam(u,p,.031,.044,cap,.005)
    b.finish(side+' • Transfer manifolds, ducts & clips',col)
    # Representative tank access equipment. The interiors are segmented at
    # sealed webs rather than separate solid blocks filling the fuel space.
    for name,y,q,capacity in [('Feed '+('2' if s<0 else '3'),5.83,.646,29340),('Inner',8.63,.297,46140),('Mid',12.867,.691,39460),('Feed '+('1' if s<0 else '4'),20.15,.608,27960),('Outer',29.66,.594,10520)]:
        b=Batch()
        base=pt(y,q,.088)
        gap=pt(y,q,.91).z-base.z
        h=min(.237,gap*.411)
        v=Vector((0,0,1))
        for d,r,m in [(.008,.165,seal),(.013,.154,brass),(.039,.133,prim),(.083,.098,P.al),(.312,.091,tag),(.586,.078,P.al),(.812,.082,fit)]:
            p=base+v*d*h
            b.cylinder(p,p+v*(.012 if d<.08 else h*.24),r,m,26)
        for u,w in circle(12):
            p=base+Vector((u,w,0))*.146
            b.cylinder(p,p+v*.026,.0082,P.nickel,6)
        for u in (-1,1):
            path=[base+v*(h*.682)+Vector((.029,u*.046,0)),base+v*(h*.682)+Vector((.101,u*.052,0)),base+v*(h*.748)+Vector((.165,u*.061,0)),pt(y+.112*u,.802,.221)]
            b.tube(path,.015 if u==1 else .018,composite if u==1 else P.al,9)
            coupling(b,y+.112*u,.819,.181,.045)
        ob=b.finish(side+' • '+name+'   /   scavenge bay',col)
        ob['Nominal volume (litres)']=capacity
    b=Batch()
    for j,y in enumerate([4.3,6.42,8.35,10.32,11.50,13.43,15.92,17.92,19.84,21.92,24.03,26.26,28.32,30.43,32.53,34.61,36.69,37.58]):
        a=.33 if j%2 else .716
        p=pt(y,a,.069);r=pt(y,a,.907)
        b.cylinder(p,r,.015,composite,10)
        for t in [0,.16,.835,.92]:
            q=p.lerp(r,t)
            b.cylinder(q,q+Vector((0,0,.026)),.027,P.al if t else sleeve,14)
    b.finish(side+' • Level transmitters & stand-offs',col)

