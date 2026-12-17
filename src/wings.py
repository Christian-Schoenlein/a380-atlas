"""Paired cantilever wings, actuators, movable surfaces, wing fences & belly."""
from studio import *
from foils import *
from skin import fus_mark
from outlines import rounded,box_contour
from section import section,half,at_z

def side_name(s):return 'L' if s<0 else 'R'
def leading(y):
    a,c=chord(y)
    return clamp((22.14+.7088*(abs(y)-3.57)-a)/c,.097,.192)
def trailing(y):
    return min(.838,.744+.083*trans(4,17,abs(y))-.050*trans(26,37,abs(y)))
def spoiler(y):
    return trailing(y)-(.10+.068*trans(9,26,abs(y)))
def stations(ya,yb,step=.252):
    return np.linspace(ya,yb,max(3,int(ceil((yb-ya)/step)))+1)
def surf_band(b,s,ya,yb,a,b1,ma,up=True,n=9,pitch=.196,roll=None,off=.0):
    rows=[]
    for y in stations(ya,yb,pitch):
        x0=a(y) if callable(a) else a
        x1=b1(y) if callable(b1) else b1
        row=[]
        for j in range(n+1):
            t=mix(x0,x1,j/n)
            if roll:t=roll(t,y)
            row.append(wpoint(t,y*s,up,off))
        rows.append(row)
    b.grid(rows,ma,rev=(s<0)==up)
def wingpath(b,s,ya,yb,a,r,m,up=True,offset=.003,step=.135):
    b.tube([wpoint(a(y) if callable(a) else a,s*y,up,offset) for y in stations(ya,yb,step)],r,m,6)
def chordpath(b,s,y,t0,t1,r,m,up=True,offset=.003):
    b.tube([wpoint(t,y*s,up,offset) for t in np.linspace(t0,t1,ceil(abs(t1-t0)*60)+2)],r,m,6)

def part(label,c,s,ya,yb,kind):
    # The moving elements are individually skinned, with a folded return on the
    # hidden edge. Each can be selected and rotated about its own hinge line.
    b=Batch()
    m=P.wing3; gap=.0055
    def cuts(y):
        a,c0=chord(y);g=gap/c0
        if kind=='slat':return 0,leading(y)-g
        if kind=='box':return leading(y)+g,trailing(y)-g
        if kind=='spoiler':return spoiler(y)+g,trailing(y)-g
        if kind=='tip':return 0,1
        return trailing(y)+g,1.
    axis=[]
    front=kind=='slat';mid=kind=='box';flp=kind=='flap';spl=kind=='spoiler';tip=kind=='tip'
    steps=46 if mid else 27 if front else 19 if not tip else 49
    outputs=[]
    span=stations(ya,yb,.115 if yb>37 else .18)
    for up in (True,False):
        rows=[]
        for y in span:
            t0,t1=cuts(y)
            if spl and not up:offset=-.036
            else:offset=0
            row=[]
            for j in range(steps+1):
                u=j/steps
                if front or tip:u*=u
                elif mid:u=.5-.5*cos(pi*u)
                t=mix(t0,t1,u)
                if spl:z=foil(t,y,True)+.006+offset
                else:
                    z=foil(t,y,up)
                    if up and mid and 4.09<=y<=32.135 and not (12.027<=y<12.748):
                        z-=.048*trans(spoiler(y)-.005,spoiler(y)+.007,t)
                row.append((chord(y)[0]+chord(y)[1]*t,y*s,z))
            rows.append(row)
            if up:axis.append(row[-1 if front else 0])
        def pick(i,j):
            if front:
                if j<9:return P.nickel
                return P.wing3 if up else P.wing
            if spl:return P.wing3
            if mid:return P.wing
            if tip:return P.wing if j>8 else P.nickel
            if j<2 and flp:return P.wing
            return P.wing3
        b.grid(rows,pick,rev=(s<0)==up)
        if up and mid:
            b.finish(label.replace("skins","upper cover"),c)
            b=Batch()
            label=label.replace("skins","lower cover")
        outputs.append(rows)
    top,bot=outputs
    if not (front or tip):
        b.grid([[row[0] for row in top],[row[0] for row in bot]],P.trim,s=False,rev=s<0)
    b.grid([[row[-1] for row in top],[row[-1] for row in bot]],P.trim if spl or front or mid else P.al,s=False,rev=s>0)
    for j in (0,-1):
        b.grid([top[j],bot[j]],P.trim,s=False,rev=(j==0)==(s>0))
    hinge1=Vector(axis[0]);hinge2=Vector(axis[-1])
    if not mid:b.v=[tuple(Vector(q)-hinge1) for q in b.v]
    obj=b.finish(label,c,None if mid else hinge1)
    if not mid:
        obj['hinge_start']=list(hinge1);obj['hinge_end']=list(hinge2)
    return obj

def marking(c,s):
    b=Batch()
    # Corrosion-resistant center field, filleted maintenance walkway, wing box
    # inspection panels and distinct, shallow heads of the flush fasteners.
    forward=lambda y:leading(y)+.045
    aft=lambda y:spoiler(y)-.019 if y<32.135 else mix(spoiler(y)-.019,trailing(y)-.048,trans(32.135,33.88,y))
    surf_band(b,s,4.41,37.53,forward,aft,P.wing2,True,40,.135,off=.0045)
    for u in [forward,aft]:
        wingpath(b,s,4.36,37.57,u,.011,P.ink,offset=.009)
    for y in [4.39,37.55]:
        chordpath(b,s,y,forward(y),aft(y),.011,P.ink,offset=.009)
    for up in [True,False]:
        for u in [leading,trailing]:wingpath(b,s,3.55,38.21,u,.0061,P.trim,up,.0006)
        for y in [4.52,6.42,8.35,10.32,11.50,13.43,15.92,17.92,19.84,21.92,24.03,26.26,28.32,30.43,32.53,34.61,36.69,37.95]:
            chordpath(b,s,y,leading(y),spoiler(y) if up and y<32.13 else trailing(y),.0035,P.seam,up,.006)
        for u in [.264,.398,.522]:
            wingpath(b,s,4.4,37.61,u,.0025,P.seam,up,.006)
    for y in [6.16,9.3,12.41,15.91,19.23,22.64,25.39,28.64,31.97,35.42]:
        a,c0=chord(y)
        yy=y*s
        # Fuel caps on upper surface.
        x0=a+c0*.325
        def wp(x0,y0,d=.006):return (x0,y0,wing(x0,y0,True)+d)
        rad=.108 if y<20 else .083
        for radius,ma,d in [(rad,P.seam,.009),(rad-.012,P.wing,.011),(rad*.37,P.al,.013)]:
            b.poly([wp(x0+radius*u,yy+radius*v,d) for u,v in circle(24)],ma)
        b.tube([wp(x0+rad*u,yy+rad*v,.01) for u,v in circle(24)],.0046,P.ink,6,True)
        for u,v in circle(8):
            b.ball(wp(x0+.8*rad*u,yy+.8*rad*v,.012),(.007,.007,.003),P.trim,6,3)
    for j,y in enumerate(np.linspace(5.44,36.96,32)):
        a,c0=chord(y)
        x0=a+c0*(.43+.073*cos(j*pi))
        # Pinned oval inspection lids on the wing undersides.
        pts=box_contour(x0,s*y,min(.72,c0*.112),.39,.157,n=5)
        def low(x,v,d=.005):return x,v,wing(x,v,False)-d
        b.tube([low(x,v) for x,v in pts],.006,P.trim,7,True)
        b.poly([low(x,v,.002) for x,v in pts],P.wing3,True,rev=True)
        for x,v in pts[::4]:b.ball(low(x,v,.007),(.007,.007,.003),P.al,6,3)
    for up in (False,True):
        for v in [leading,trailing] if not up else [leading,aft]:
            for y in np.arange(4.65,37.3,.16):
                a,c0=chord(y);u=v(y)+(.059 if v==leading else -.036)/c0
                x,q,z=wpoint(u,s*y,up,.007 if up else .003)
                b.poly([(x+cos(t)*.005,q+sin(t)*.005,z) for t in np.linspace(0,2*pi,7)[:-1]],P.rivet,rev=not up)
    # Black escape reference arrows by the overwing doors.
    for y in [5.15,7.93]:
        x=32.59+(y-4)*.23
        shapes=[[(x-.068,y-.69),(x+.068,y-.69),(x+.065,y+.14),(x+.33,y+.14),(x,y+.72),(x-.33,y+.14),(x-.069,y+.14)]]
        for poly in shapes:
            b.poly([(a,s*u,wing(a,u,True)+.012) for a,u in poly],P.ink,rev=s<0)
    # Fine spoiler hinge lines, grounded brackets and lightning dischargers.
    wingpath(b,s,4.09,32.13,spoiler,.008,P.trim,True,.009)
    for y in [4.75,6.17,8.2,10.5,12.8,14.4,16.75,18.3,19.55,21.28,23.5,25.6,26.53,28.614,29.42,31.642]:
        x,q,z=wpoint(spoiler(y)+.004,s*y,True,.017)
        b.box((x,q,z),(.072,.138,.013),P.al,.005,seg=1)
    for y in [27.2,28.84,30.26,31.21,32.19,33.15,34.04,34.82,35.61,36.59,37.04,37.48,38.16,38.71,39.12]:
        x,q,z=wpoint(1,s*y,True)
        b.cylinder((x-.086,q,z),(x+.065,q,z),.014,P.al,9,.008)
        b.cylinder((x+.056,q,z),(x+.255,q,z-.003),.0052,P.dark,7,.003)
    b.finish(side_name(s)+' • Field, seams, tank lids & static wicks',c)
    for y in [7.23,12.65,16.48,19.87,22.54,24.69,27.50,31.8,35.43]:
        def mark(a,b):
            k=y+b*s
            x=chord(y)[0]+chord(y)[1]*(trailing(y)+.043)+a+.424*(k-y)
            return x,k*s,wing(x,k,True)+.009
        fus_mark(side_name(s)+' • Movement caution',c,'roll',mark,P.ink,rev=s<0)
    if s<0:
        def aftid(a,b):
            y=28.99+a*2.7
            x=chord(y)[0]+.461*chord(y)[1]+2.7*b
            return x,-y,wing(x,y,False)-.012
        fus_mark('Underwing • D-AIMK',c,'registration',aftid,P.blue,rev=True)

def fence(c,s):
    b=Batch()
    # Upper and lower wingtip fence taken from the side silhouette.
    table=[(6.622,50.798,51.17,39.807,.017),(6.65,50.757,51.19,39.809,.02),(6.8,50.632,51.18,39.799,.024),
        (7.0,50.44,51.167,39.785,.03),(7.16,50.25,51.157,39.773,.035),(7.32,50.019,51.147,39.762,.041),
        (7.5,49.658,51.135,39.75,.05),(7.6,49.367,51.129,39.743,.055),(7.75,49.166,51.119,39.753,.059),
        (7.9,49.459,51.121,39.76,.051),(8.,49.698,51.123,39.76,.05),(8.05,49.8,51.125,39.766,.047),
        (8.3,50.305,51.373,39.792,.04),(8.5,50.72,51.571,39.812,.033),(8.7,51.124,51.769,39.833,.026),
        (8.86,51.459,51.927,39.85,.02),(8.923,51.604,51.99,39.857,.018),(8.934,51.658,52.,39.857,.013)]
    rows=[]
    for z,le,te,y,th in table:
        rows.append([(le+(.5-.5*u)*(te-le),s*y-v*th*(1+.37*u),z) for u,v in circle(36)])
    b.grid(rows,P.white,True,cap=True)
    b.tube(rows[10],.005,P.al,6,True)
    b.tube(rows[7],.007,P.nickel,7,True)
    nav=mat('Nav • Ruby' if s<0 else 'Nav • Emerald','ef1329' if s<0 else '09bc84',.11,.16,emit=1.6,coat=.6)
    b.ball((49.28,s*39.742,7.767),(.213,.116,.104),P.nickel,24,12)
    b.ball((49.259,s*39.755,7.776),(.18,.116,.089),nav,24,12)
    b.ball((51.109,s*39.767,7.799),(.094,.066,.059),P.lamp,22,10)
    b.cylinder((51.102,s*39.767,7.674),(51.55,s*39.767,7.66),.006,P.dark,7)
    b.finish(side_name(s)+' • Wingtip fence, nav lens & strobe',c)

from ribs import framework
from highlift import SLATS,TRAILING,SPOILERS,build_hardware

def build():
    parent=collection('03   Wings')
    for s,where in [(-1,'Port'),(1,'Starboard')]:
        c=collection(where+' • Wing',parent)
        fixed=collection(where+' • Wing box & fairings',c)
        mov=collection(where+' • Flight controls',c)
        labels=collection(where+' • Finish & stencils',c)
        # 2 droop-nose portions, then 6 outer slat panels.
        for name,a,b in SLATS:
            destination=mov if name.startswith(('Slat','Droop')) else fixed
            part(name+' · '+side_name(s),destination,s,a+.005,b-.005,'slat')
        part(where+' • fixed wing skins',fixed,s,2.5,38.34,'box')
        part(where+' • wing tip',fixed,s,38.341,39.805,'tip')
        for label,a,b in TRAILING:
            destination=mov if label.endswith('flap') or label.startswith('Aileron') else fixed
            part(where+' • '+label,destination,s,a+.008,b-.008,'aileron' if 'Aileron' in label else 'flap')
        for j,(a,b) in enumerate(SPOILERS):
            part(where+' • Spoiler '+str(j+1),mov,s,a+.008,b-.008,'spoiler')
        build_hardware(c,s,leading)
        fence(fixed,s);marking(labels,s);framework(c,s)
        import wingdetail
        wingdetail.build(c,s)
