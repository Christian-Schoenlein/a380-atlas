"""Fitted closets, bulkheads, station furniture and gathered class dividers."""
from cabinkit import *
from ceiling import overhead

def jump():
    # A linked seat module. +X points into the vestibule and the seat pan
    # is folded against the backrest to preserve circulation.
    b=Batch()
    def box(x,z,w,h,t,m,r=.006,y=0):b.box((x,y,z),(t,w,h),m,r)
    box(.019,.758,.492,1.505,.038,C.grey,.016)
    box(.042,.796,.462,1.401,.048,C.shell,.023)
    box(.061,.883,.42,1.176,.062,C.dark,.026)
    box(.092,.899,.388,.676,.076,C.leather,.037)
    box(.103,1.33,.366,.262,.111,C.leather,.053)
    box(.169,1.334,.224,.073,.018,C.leather,.008)
    decal(b,'crew',(.179,0,1.335),(1,0,0),.193,.04)
    for z in [1.33,.982]:
        b.tube([(.144 if z>1 else .131,y,h) for y,h in box_contour(0,z,.309,.191 if z>1 else .342,.064,n=5)],.0024,C.dark,6,True)
    # Shoulder harnesses and individual cam-lock closures.
    for s in (-1,1):
        rail=s*.209
        b.box((.065,rail,.714),(.061,.043,.773),P.al,.018)
        b.box((.09,rail,.705),(.038,.038,.667),C.shell,.015)
        b.cylinder((.105,s*.176,.503),(.105,s*.232,.503),.045,C.trim,18)
        b.cylinder((.105,s*.233,.503),(.105,s*.237,.503),.018,C.steel,16)
        pts=[(.086,.119,1.202),(.135,.119,1.182),(.145,.097,1.098),(.15,.077,.976),(.147,.045,.906)]
        b.grid([[(x,s*(y+k),z) for k in (-.017,.017)] for x,y,z in pts],P.gasket,rev=s>0)
        b.box((.148,s*.104,1.123),(.012,.049,.048),C.steel,.005,(s*.186,0,0))
        b.box((.155,s*.104,1.122),(.006,.036,.034),P.gasket,.002,(s*.186,0,0))
        for z in [.08,.295,1.257,1.459]:
            b.cylinder((.038,s*.22,z),(.047,s*.22,z),.0085,C.mid,8)
    box(.149,.928,.123,.066,.021,C.steel,.009)
    b.cylinder((.158,0,.919),(.169,0,.919),.033,P.ink,16)
    box(.164,.687,.405,.385,.057,C.leather,.025)
    box(.187,.685,.414,.366,.022,C.shell,.01)
    box(.199,.673,.367,.297,.009,P.wall,.004)
    box(.203,.738,.146,.069,.009,C.grey,.004)
    decal(b,'lift',(.208,0,.738),(1,0,0),.13,.052)
    box(.205,.633,.118,.035,.01,C.trim,.004)
    b.cylinder((.21,-.062,.635),(.21,.062,.635),.009,C.steel,10)
    box(.083,.245,.398,.336,.11,C.shell,.026)
    box(.14,.25,.355,.282,.02,C.flax,.009)
    box(.148,.25,.329,.262,.012,P.liner,.005)
    for k in range(6):box(.155,.162+k*.009,.211,.003,.004,C.grey,0)
    decal(b,'life',(.156,0,.297),(1,0,0),.136,.045)
    return b

def interphone(b,x,y,z,d):
    # Instrument, cradle, spiral cord and stainless grab bar.
    b.box((x+.017*d,y,z),(.035,.17,.418),C.grey,.017)
    b.box((x+.039*d,y,z),(.022,.151,.391),C.dark,.011)
    b.box((x+.068*d,y,z),(.064,.057,.328),P.gasket,.025)
    for s in (-1,1):
        b.box((x+.061*d,y,z+.145*s),(.078,.088,.088),C.dark,.031,seg=3)
    for i in range(4):
        for j in range(3):b.box((x+.101*d,y+.014*(j-1),z+.056-i*.018),(.004,.01,.01),C.steel,.0017,seg=1)
    b.tube([(x+d*(.064+.008*sin(t*2*pi*21)),y+.012*cos(2*pi*21*t)+.112*t,z-.17-.202*sin(pi*t)-.091*t) for t in np.linspace(0,1,152)],.0035,C.dark,5)
    b.tube([(x+d*k,y+.161,z+h) for k,h in [(.001,-.214),(.04,-.214),(.065,-.194),(.065,.195),(.04,.211),(.001,.211)]],.013,C.steel,10)
    b.box((x+.02*d,y+.118,z-.253),(.04,.046,.048),C.grey,.009)

def curtain(b,x,l,r,z,h,tie,ma=None):
    if r<l:l,r=r,l
    width=r-l
    b.cylinder((x,l,z+h),(x,r,z+h),.014,C.trim,10)
    for y in (l+.044,r-.044):
        zz=min(overhead(x+delta,y+dy,z) for delta in [-.025,.025] for dy in [-.025,.025])-.009
        if zz>z+h+.015:
            b.cylinder((x,y,z+h),(x,y,zz),.007,C.trim,9)
            b.cylinder((x,y,zz-.019),(x,y,zz),.023,C.grey,12)
    k=1 if tie==l else -1
    amp=min(.143,width*.21)
    # Vary breadth down the length and compress fabric into a fabric tieback.
    rows=[]
    for j in range(33):
        v=j/32
        vv=v*h
        swell=.056+.087*(v-.53)**2+.035*trans(.7,.99,v)
        swell*=1-.56*exp(-((v-.41)/.035)**2)
        row=[]
        for i in range(66):
            u=i/65
            phase=2*pi*(4.4*u+.033*sin(v*8)+.064*v)
            xx=x+(.018+.019*abs(v-.43))*sin(phase)+.008*sin(phase*1.94)
            y=tie+k*(.013+u*(amp*.69+swell))+.003*cos(phase)
            row.append((xx,y,z+.062+vv*(1-.062/h)+.0023*cos(phase)))
        rows.append(row)
    b.grid(rows,ma or C.curtain,s=True,rev=k<0)
    b.tube([row[-1] for row in rows],.0035,C.mid,6)
    b.tube([row[0] for row in rows],.0035,C.curtain,6)
    for i in range(5):
        y=tie+k*(.021+i*.037)
        b.ring((x,y,z+h-.012),(0,1,0),.022,.0034,C.steel,10,5)
    y=tie+k*(amp*.345+.025)
    b.box((x,y,z+h*.42),(.093,amp+.021,.056),C.grip,.022)
    b.box((x-.043,y,z+h*.42),(.02,.041,.039),C.gilt,.007)

def sidepanel(b,x0,x1,z,s,inner,material=None,cap=2.175,storage=False,face=1):
    # Monuments are cut back above shoulder level to follow the changing crown.
    def limit(x,h):
        return min(half(x,z+h)-.222,half(x,z+h+.204)-.064)
    def depth(x,h):return max(inner+.012,limit(x,h))
    f=x1 if face==1 else x0
    top=min(cap,surface(x0,inner+.305)-z-.245,surface(x1,inner+.305)-z-.245)
    hh=samples(.007,top,.078)
    def panel(h):
        r=depth(x1,h);l=depth(x0,h)
        return [(x,s*y,z+h) for x,y in [(x0,inner+.025),(x0+.006,inner+.007),(x0+.017,inner),
                                        (x1-.017,inner),(x1-.006,inner+.007),(x1,inner+.025),
                                        (x1,r),(x0,l)]]
    b.grid([panel(h) for h in hh],material or C.shell,True,rev=s<0,s=False,cap=True)
    b.box(((x0+x1)/2,s*(inner+.002),z+.105),(x1-x0-.018,.015,.154),C.mid,.006,seg=1)
    b.box(((x0+x1)/2,s*inner,z+.893),(x1-x0-.032,.009,.021),C.trim,.004,seg=1)
    for x in [x0,x1]:
        t=1 if x==x1 else -1
        b.tube([(x+t*.002,s*(inner+.037),z+h) for h in [.036,top-.026]],.008,C.trim,7)
        w=depth(x,.082)-inner-.043
        b.box((x+t*.008,s*(inner+.041+w/2),z+.081),(.017,w,.122),C.buckle,.007,seg=1)
    if storage:
        wid=min(depth(f,1.752),depth(f,.084))-inner-.086
        if wid>.28:
            y=(inner+wid*.5+.047)*s
            for d,dm,ma in [(.008,0,C.corner),(.013,.014,P.liner)]:
                b.box((f+face*d,y,z+.957),(.009,wid-dm,1.628-dm),ma,.004)
            b.box((f+face*.025,y-s*(wid/2-.078),z+(1.337 if abs(f-42.333)<.01 else .915)),(.017,.041,.171),C.mid,.008,seg=1)
            b.box((f+face*.037,y-s*(wid/2-.078),z+(1.34 if abs(f-42.333)<.01 else .918)),(.012,.019,.125),C.steel,.005,seg=1)
            decal(b,'coat',(f+face*.02,y,z+1.482),(face,0,0),min(wid*.72,.211),.068)
    return top

def centre(b,x0,x1,z,w,d,kind,insignia=True,h=2.215):
    # Class sections are real front and back faces. A narrow, polished
    # backplate is topped by individual raised letters and a crane in relief.
    x=x1 if d>0 else x0
    b.box(((x0+x1)*.5,0,z+h*.5),(x1-x0,2*w,h),C.pearl if kind=='F' else P.liner,.016)
    for side in (-1,1):
        b.box(((x0+x1)/2,side*(w-.004),z+.978),(x1-x0-.008,.018,1.911),C.flax,.008)
        b.box((x+(.002*d),side*(w-.018),z+1.046),(.022,.024,2.053),C.steel,.01)
    b.box((x+.009*d,0,z+.101),(.022,2*w-.071,.141),C.mid,.01)
    if not insignia:return
    if kind=='F':
        b.box((x+.02*d,0,z+1.55),(.051,w*1.682,1.025),C.pearl,.021)
        b.box((x+.031*d,0,z+1.98),(.066,w*1.716,.076),C.gilt,.022)
        relief(b,'crane',(x+.052*d,-d*.377,z+1.64),(d,0,0),.171,.013,C.gilt,side=P.satin)
        relief(b,'titles',(x+.052*d,d*.094,z+1.655),(d,0,0),.668,.014,C.gilt,side=P.satin)
        relief(b,'first',(x+.052*d,d*.007,z+1.525),(d,0,0),.492,.013,C.gilt,side=P.satin)
    else:
        zc=z+1.485
        b.box((x+.021*d,0,zc),(.044,w*1.769,.58),C.mid,.019)
        b.box((x+.05*d,0,zc),(.023,w*1.748,.567),C.blue if kind=='C' else C.taupe,.01)
        relief(b,'crane',(x+.063*d,0,zc),(d,0,0),.418,.011,C.steel if kind=='C' else C.sign,side=C.gilt)
        for t in [-1,1]:
            for k in [-1,1]:
                y=t*(w-.169);h=zc+.236*k
                b.cylinder((x+.061*d,y,h),(x+.063*d,y,h),.006,C.steel,10)
        for y in [-.246,0,.246]:
            b.cylinder((x+.097*d,y,z+1.79),(x+.097*d,y,z+1.817),.017,C.valance,16)
    if kind=='C' and d==1:return
    for t in (-1,1):
        b.box((x+.018*d,t*w*.642,z+.72),(.025,.176,.195),P.wall,.011)
        for hz in [-.061,.061]:
            b.box((x+.034*d,t*w*.642,z+.713+hz),(.014,.148,.019),C.mid,.006,seg=1)

def nameplate(b,x,z,d,kind,w=.93):
    p=z+1.505
    m=C.taupe if kind in 'YW' else C.blue if kind=='C' else C.pearl
    b.box((x+d*.012,0,p),(.022,w*1.72,.502),m,.01)
    if kind=='F':
        relief(b,'crane',(x+d*.024,-d*.424,p+.042),(d,0,0),.217,.007,C.gilt,side=P.satin)
        relief(b,'titles',(x+d*.024,d*.122,p+.052),(d,0,0),.658,.006,C.gilt,side=P.satin)
        relief(b,'first',(x+d*.024,d*.032,p-.078),(d,0,0),.478,.006,C.gilt,side=P.satin)
    else:
        relief(b,'crane',(x+d*.024,0,p),(d,0,0),.417,.007,C.sign if kind in 'YW' else C.steel,side=C.gilt)
    if kind in 'WYC':
        b.box((x+d*.012,0,z+1.801),(.028,.497,.062),P.liner,.012)
        for y in [-.151,0,.151]:b.ball((x+.026*d,y,z+1.784),(.009,.013,.008),C.valance,10,5)

def bulkhead_tv(b,x,y,z,d):
    from pathlib import Path
    scr=imgmat('Cabin • Monitor',ASSET/'seats/summit.png',emit=.49)
    b.box((x+.026*d,y,z),(.066,.554,.342),P.sill,.028,seg=3)
    b.box((x+.059*d,y,z),(.015,.505,.298),C.dark,.007)
    b.poly([(x+.068*d,y+d*a,z+c) for a,c in [(-.236,-.132),(.236,-.132),(.236,.132),(-.236,.132)]],
           scr,uv=[(0,0),(1,0),(1,1),(0,1)])
    b.ball((x+.069*d,y-d*.221,z-.139),(.002,.003,.003),C.kick,8,4)

def build():
    fit()
    parent=collection('Cabin • Partitions and crew stations')
    seats=[]
    for z in [M,U]:
        col=collection(('Main' if z==M else 'Upper')+' • Vestibules',parent)
        B=Batch();T=Batch();Q=Batch();D=Batch()
        if z==M:
            centre(B,19.434,20.452,z,.961,1,'Y')
            centre(B,43.639,43.677,z,.993,-1,'Y',False)
            centre(B,46.783,46.849,z,.99,1,'Y')
            for x,d,k in [(14.567,-1,'W'),(30.927,-1,'Y'),(34.294,1,'Y'),(52.446,-1,'Y')]:
                nameplate(B,x,z,d,k)
            for s in (-1,1):
                # Before and after the long forward and mid-cabin banks.
                for a,b,w in [(7.326,7.764,1.744),(15.46,15.557,1.824),(19.538,19.752,1.817),
                              (31.692,31.782,1.813),(43.451,43.699,1.823),(46.757,47.02,1.801),
                              (52.683,52.776,1.782)]:
                    sidepanel(B,a,b,z,s,w)
                for x,y in [(7.764,2.24),(19.753,2.346),(47.02,2.375)]:
                    bulkhead_tv(Q,x,y*s,z+1.319,1)
                # Recessed aisle-facing storage near the aft stair landing.
                if s<0:sidepanel(B,54.674,55.252,z,s,1.752,C.shell,2.169,True,-1)
                else:sidepanel(B,54.602,55.129,z,s,1.989,P.liner,2.152,True,-1)
                for x,y,d in [(7.32,2.135,-1),(15.56,2.382,1),(31.787,2.224,1),(43.705,2.27,1),(52.779,2.027,1)]:
                    seats.append((col,x,s*y,z,d))
                interphone(T,7.322,2.576*s,z+1.23,-1)
                for x,y,d in [(15.559,2.915,1),(31.786,2.806,1),(43.701,2.842,1)]:
                    interphone(T,x,s*y,z+1.239,d)
                for x,wi,wo,tie,h in [(7.47,.764,1.739,'o',2.181),(15.596,1.08,1.797,'o',2.167),
                                      (19.708,1.021,1.79,'o',2.152),(43.508,1.096,1.807,'o',2.156),
                                      (46.898,1.056,1.779,'o',2.152)]:
                    curtain(D,x,s*wi,s*wo,z,h,s*wo)
            seats.append((col,54.601,2.261,M,-1))
        else:
            centre(B,16.827,16.941,z,1.025,-1,'F',True,2.27)
            nameplate(B,12.432,z,1,'F',.727)
            centre(B,22.641,23.741,z,.711,1,'C',True)
            centre(B,42.433,42.659,z,.737,1,'C',True)
            nameplate(B,38.221,z,-1,'C',.792)
            nameplate(B,39.805,z,1,'C',.793)
            centre(B,49.181,49.503,z,1.01,1,'Y',True,2.208)
            from seats import business_headwalls
            business_headwalls(col,z)
            for s in (-1,1):
                sidepanel(B,11.599,12.311,z,s,1.619,C.pearl,2.051,True,1)
                sidepanel(B,16.796,18.331,z,s,1.665,C.pearl,2.044,True,1)
                sidepanel(B,19.678,19.763,z,s,1.649,C.shell,2.147)
                sidepanel(B,24.015,24.216,z,s,1.436,C.shell,2.089)
                sidepanel(B,41.452,42.333,z,s,1.459,C.shell,2.109,True,1)
                for x,y,d in [(19.765,1.926,1),(19.765,2.422,1),(41.445,2.038,-1)]:
                    seats.append((col,x,y*s,z,d))
                interphone(T,41.447,s*1.613,z+1.165,-1)
                for x,wi,wo,tie,h in [(11.943,.812,1.592,'o',2.073),(16.862,1.065,1.615,'o',2.157),
                                      (23.93,.741,1.396,'i',2.126),(42.369,.889,1.417,'o',2.141),
                                      (49.457,1.036,1.47,'i',2.153)]:
                    curtain(D,x,s*wi,s*wo,z,h,s*(wi if tie=='i' else wo))
            seats.append((col,54.049,-1.933,U,-1))
        B.finish(label(z)+' • Closets, end walls & relief insignia',col)
        T.finish(label(z)+' • Crew handsets, coiled cords & grab rails',col)
        if z==M:Q.finish(label(z)+' • Bulkhead monitors',col)
        D.finish(label(z)+' • Gathered cabin dividers',col)
    assert len(seats)==18
    first=None
    for i,(col,x,y,z,d) in enumerate(seats):
        name=label(z)+' • Attendant station %02d'%(i+1)
        if first is None:
            ob=jump().finish(name,col)
            first=ob
        else:ob=copy(first,name,col)
        ob.location=(x,y,z);ob.rotation_euler.z=pi if d<0 else 0
        ob['folded_seat']=i+1

