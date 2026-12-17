"""A380-800 section 21 and adjacent cooling plant. Metres in airframe axes.

See qa/centrebox.txt for the references and limits of the reconstruction.
The CFRP box is dry. Its covers, access shields and two root joints lift
independently to expose the trusses without modifying the underlying meshes.
"""
from studio import *
from section import surface
from belly import keel
from types import SimpleNamespace

X,Y,Z = Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
F,C,A = 24.94,27.76,30.58
RIBS = (-2.06,-1.73,-1.4,-1.07,-.35,0,.35,1.07,1.4,1.73,2.06)
SPAN = 2.337
M = SimpleNamespace()

def finishes():
    M.tags=imgmat('Section 21 • Equipment plates',ASSET/'centrebox/tags.png',rough=.38,metal=.23)
    for key,name,hexcol,r,m in [
        ('carbon','Graphite epoxy','343e43',.38,.22),
        ('web','Sealed web','55665f',.48,.23),
        ('flange','Phosphate primer','b4bf97',.39,.36),
        ('spar','Glass scrim','899b82',.44,.27),
        ('rod','Filament wound tubes','253137',.30,.26),
        ('lug','Forged fittings','9dafad',.38,.63),
        ('cad','Passivated steel','c6a56c',.32,.68),
        ('duct','Duct blanket','bdc7c6',.4,.51),
        ('wrap','Foil lap','d8d6bf',.33,.59),
        ('iron','Cast housing','647b81',.43,.48),
        ('blue','Anodised unions','28688b',.26,.53),
        ('bronze','Braided return','a0704a',.43,.47),
        ('fire','Fire sleeve','ac4a2d',.56,.04),
        ('cool','Loop identification','338e9a',.43,.17),
        ('wire','Loom jacket','dfd8bd',.52,.04),
        ('black','Coated matrix','20282f',.59,.23)]:
        noise=(130,.17,.00052,.1) if key in ('web','duct','carbon','rod') else None
        setattr(M,key,mat('Section 21 • '+name,hexcol,r,m,noise=noise))

def top(x):
    return 4.806-.026*(x-F)-.077*max(x-C,0)

def bottom(y):
    # This project continues the pressure shell and inner liner behind both
    # wings. Return the lower cover around that contour and leave room for frames.
    return surface(C,y,False)+.376

def studs(b,p,n,r=.010,ma=None):
    """Small flared head, open back buried in its seat."""
    u,v,w=frame(n)
    o=Vector(p)
    ring=[(u*co+v*si)*r for co,si in circle(6)]
    start=len(b.v)
    for d,k in [(-.08,1),(.38,.78)]:
        b.v.extend(tuple(o+q*k+w*(r*d)) for q in ring)
    for j in range(6):
        k=(j+1)%6
        b.face((start+j,start+k,start+6+k,start+6+j),ma or P.al)
    b.face(tuple(range(start+6,start+12)),ma or P.nickel)

def profile(b,o,d,stations,n=16):
    # Stations = axial coordinate, radius, material of strip to next station.
    u,v,w=frame(d)
    rings=[u*co+v*si for co,si in circle(n)]
    b.grid([[tuple(o+w*l+r*q) for q in rings] for l,r,_ in stations],
           lambda i,j:stations[i][2],True,cap=True)

def strap(b,x,y,z,w,h,d,ma):
    b.box((x,y,z),(d,w,h),ma)

def spanwise(b,x,y0,y1,zfun,dx,dz,ma,n=48):
    b.grid([[(x+i*dx/2,y,zfun(y)+j*dz/2) for i,j in [(-1,-1),(-1,1),(1,1),(1,-1)]]
            for y in np.linspace(y0,y1,n+1)],ma,True,s=False,cap=True)

def chordwise(b,a,c,y,zfun,dy,dz,ma):
    xs=[a]+([C] if a<C<c else [])+[c]
    b.grid([[(x,y+i*dy/2,zfun(x)+j*dz/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            for x in xs],ma,True,s=False,cap=True)

def covers(parent):
    for up,label in [(True,'Upper'),(False,'Lower')]:
        col=collection('21   '+label+' • Removable covers',parent)
        s=1 if up else -1
        for k,(a,c) in enumerate([(F-.061,C-.002),(C+.002,A+.061)]):
            b=Batch()
            for y in RIBS:
                start=len(b.v)
                level=lambda x:(top(x) if up else bottom(y))
                for off,w,h,ma in [(.031,.123,.018,M.web),(.079,.016,.083,M.carbon),
                                   (.126,.084,.013,M.spar)]:
                    chordwise(b,a,c,y,lambda x:level(x)+off*s,w,h,ma)
                for x in np.linspace(a+.09,c-.09,10):
                    for j in [-1,1]:
                        studs(b,(x,y+.043*j,level(x)+.040*s),Z*s,.008)
                if not up:
                    b.v[start:]=[(x,q,h+bottom(q)-bottom(y)) for x,q,h in b.v[start:]]
            b.finish(label+(' aft' if k else ' forward')+' • Eleven external I beams',col)
            b=Batch()
            b.grid([[(x,y,(top(x) if up else bottom(y))+j*.022)
                    for x,j in [(a,-1),(a,1),(c,1),(c,-1)]]
                    for y in np.linspace(-SPAN,SPAN,81)],M.web,True,s=False,cap=True)
            count=5 if not up and k else 9
            for i in range(count):
                x=a+.197+i*.298
                # Bonds straddle individual rod shoes.
                height=lambda y:top(x) if up else bottom(y)
                for off,w,h,ma in [(.028,.086,.013,M.carbon),(.053,.014,.046,M.spar),(.079,.046,.009,M.flange)]:
                    spanwise(b,x,-SPAN,SPAN,lambda y:height(y)-off*s,w,h,ma)
            b.finish(label+(' aft' if k else ' forward')+' • Stiffened skin',col)

def eye(t):
    return copysign(abs(cos(t))**.81,cos(t)),copysign(abs(sin(t))**.81,sin(t))

def spar_web(b,x,holes,z):
    # Build two closed half-webs around the access apertures. The ring hole
    # goes all the way through. Corner rays avoid clipped corners on the web.
    for side in (-1,1):
        cy=side*.71
        if not holes:
            spanwise_web=[[(x+d,y,l) for d,l in [(-.017,bottom(y)),(-.017,top(x)),(.017,top(x)),(.017,bottom(y))]]
                           for y in np.linspace(min(side*SPAN,0),max(side*SPAN,0),40)]
            b.grid(spanwise_web,M.web,True,s=False,cap=True)
            continue
        a,c=sorted([side*SPAN,0])
        bounds=[(y,bottom(y)) for y in np.linspace(a,c,32,endpoint=False)]
        bounds+=[(c,h) for h in np.linspace(bottom(c),top(x),16,endpoint=False)]
        bounds+=[(y,top(x)) for y in np.linspace(c,a,32,endpoint=False)]
        bounds+=[(a,h) for h in np.linspace(top(x),bottom(a),16,endpoint=False)]
        rows=[]
        for y,h in bounds:
            u,v=eye(atan2((h-z)/.403,(y-cy)/.229))
            inner=(cy+.229*u,z+.403*v)
            rows.append([(x-.017,*inner),(x-.017,y,h),(x+.017,y,h),(x+.017,*inner)])
        b.grid(rows,M.web,True,True,s=False,rev=True)
        for j in [-1,1]:
            rows=[]
            for t in np.arange(64)*tau/64:
                u,v=eye(t)
                rows.append([(x+j*d,cy+u*(.229+r),z+v*(.403+r)) for r,d in
                            [(-.004,0),(.056,.013),(.055,.027),(.015,.033),(.011,.05),(-.004,.05)]])
            b.grid(rows,lambda i,k:M.carbon if k in [3,4,5] else M.flange,True,True,rev=j<0)
            for t in np.arange(24)*tau/24:
                u,v=eye(t)
                studs(b,(x+j*.031,cy+u*.264,z+v*.438),j*X,.012,M.cad)

def hatch(col,x,y,z):
    b=Batch()
    for d,w,h,depth,m in [(.032,.225,.399,.022,P.gasket),(.045,.222,.394,.021,M.lug),
                          (.055,.25,.425,.016,P.trim),(.07,.272,.449,.022,P.al)]:
        b.grid([[(x+l,y+u*w,z+v*h) for u,v in [eye(t*tau/48) for t in range(48)]]
               for l in (d-depth/2,d+depth/2)],m,True,cap=True)
    for j in [-1,1]:
        b.box((x+.087,y+j*.104,z),(.021,.036,.592),M.lug,.009,seg=1)
    for t in np.arange(16)*tau/16:
        u,v=eye(t)
        studs(b,(x+.081,y+.241*u,z+.414*v),X,.015)
    b.box((x+.083,y,z+.143),(.006,.123,.077),P.ink)
    label(b,(x+.0865,y,z+.143),Y,Z,.118,1)
    b.finish(('LH' if y<0 else 'RH')+' • Access door & debris shield',col)

def spars(parent):
    covers_col=collection('21   Rear access • Removable doors',parent)
    for k,(x,name) in enumerate([(F,'46 front'),(C,'51 centre'),(A,'56 rear')]):
        col=collection('21   FR'+name+' spar',parent)
        b=Batch()
        z=3.78 if k==1 else 3.625
        spar_web(b,x,k>0,z)
        b.finish('FR'+name+' • CFRP shear web',col)
        if k==2:
            for j in [-1,1]:hatch(covers_col,x,j*.71,z)
        b=Batch()
        for u in (-1,1):
            level=lambda y:top(x) if u>0 else bottom(y)
            for dx,dz,o,ma in [(.259,.033,.039,M.flange),(.069,.103,.096,M.carbon),
                               (.118,.014,.15,M.spar)]:
                spanwise(b,x,-SPAN,SPAN,lambda y:level(y)-o*u,dx,dz,ma)
            for y in np.linspace(-2.282,2.282,45):
                for i in (-1,1):
                    studs(b,(x+.094*i,y,level(y)-.056*u),-Z*u,.011)
        d=1 if k==0 else -1
        for y in RIBS:
            z0=bottom(y)+.058
            z1=top(x)-.058
            for off,w,dx,ma in [(.024,.121,.016,M.spar),(.057,.014,.058,M.lug),(.089,.065,.016,M.flange)]:
                strap(b,x+d*off,y,(z0+z1)/2,w,z1-z0,dx,ma)
            for t in np.linspace(z0+.11,z1-.11,8):
                for j in (-1,1):studs(b,(x+d*.032,y+j*.044,t),d*X,.0096,M.cad)
            for h in (z0+.054,z1-.054):
                b.box((x+d*.099,y,h),(.117,.139,.11),M.lug,.013,seg=1)
                for j in (-1,1):studs(b,(x+d*.157,y+j*.044,h),d*X,.017)
        for f in ([.21,.41,.61,.8] if k==0 else [.17,.835]):
            # Crop horizontal stiffeners above/below both manways.
            h=bottom(0)+(top(x)-bottom(0))*f
            end=SPAN-.021
            while bottom(end)>h-.09:end-=.035
            for off,w,dz,ma in [(.028,.021,.078,M.spar),(.06,.046,.015,M.carbon),(.087,.012,.048,M.flange)]:
                b.box((x-d*off,0,h),(w,2*end,dz),ma)
        b.finish('FR'+name+' • Angles, caps & vertical fittings',col)

def root_joint(parent,s):
    side='Port' if s<0 else 'Starboard'
    col=collection('21   '+side+' • Rib 1 & wing joint',parent)
    b=Batch()
    y=2.353*s
    base=bottom(y)
    for a,c in [(F,C),(C,A)]:
        b.grid([[(x,y+j*s*.018,h) for j,h in [(-1,base),(1,base),(1,top(x)),(-1,top(x))]]
                for x in (a,c)],M.web,True,s=False,cap=True,rev=s<0)
    for d in (-1,1):
        level=lambda x:top(x) if d==1 else base
        for q,w,off,h,ma in [(2.352,.203,.016,.053,M.lug),(2.379,.115,.074,.075,M.flange),
                              (2.426,.043,.144,.082,M.spar),(2.303,.086,.095,.025,M.carbon)]:
            chordwise(b,F-.061,A+.061,q*s,lambda x:level(x)-off*d,w,h,ma)
        for x in np.linspace(F+.023,A-.023,64):
            for t in (.055,.095,.145):
                studs(b,(x,s*(2.4365 if t<.11 else 2.4475),level(x)-t*d),s*Y,.012)
    for x in np.linspace(F,A,17):
        h=top(x)-base-.112
        z=base+.056+h*.5
        b.box((x,s*2.381,z),(.116,.024,h),M.spar)
        b.box((x,s*2.41,z),(.022,.04,h),M.lug)
        b.box((x,s*2.434,z),(.068,.017,h),M.flange)
        for k in (-1,1):
            for t in np.linspace(-h*.33,h*.33,5):
                studs(b,(x+k*.041,s*2.393,z+t),s*Y,.01)
    from foils import wing
    for x in (F,C,A):
        # The pre-existing wing roots end at 2.490. A short flange on the
        # rib fitting brings the matching three web axes to within 0.5 mm.
        hi=wing(x,2.49,True)-.042
        lo=base+.05
        b.box((x,s*2.452,(hi+lo)/2),(.026,.075,hi-lo),M.web)
        for t in (lo,hi):
            b.box((x,s*2.455,t),(.153,.069,.032),M.lug)
        for d in (-1,1):
            h=(top(x)-.149 if d>0 else base+.149)
            b.box((x,s*2.38,h),(.254,.147,.207),M.lug,.021,seg=1)
            for i in (-1,1):
                for j in (-1,1):
                    studs(b,(x+i*.083,s*2.4535,h+j*.057),s*Y,.022,M.cad)
    b.finish(side+' • Rib web, butt strap & cruciform joint',col)

def trusses(parent):
    col=collection('21   Truss ribs • 143 carbon rods',parent)
    for idx,y in enumerate(RIBS):
        b=Batch()
        for bay,(x0,x1) in enumerate([(F+.161,C-.164),(C+.164,A-.161)]):
            xx=np.linspace(x0,x1,5)
            def node(i,upper):
                x=xx[i]
                return Vector((x,y,top(x)-.151 if upper else bottom(y)+.151))
            for upper in (False,True):
                for i in range(5):
                    if (i in (0,4) or (bay and i==2)) and upper!=bool(bay):continue
                    p=node(i,upper)
                    sign=1 if upper else -1
                    b.box(p+Z*(sign*.088),(.181,.121,.092),M.lug,.012,seg=1)
                    for k in (-1,1):
                        b.box(p+Y*k*.046+Z*(sign*.015),(.14,.021,.112),M.flange,.009,seg=1)
                    b.cylinder(p-.066*Y,p+.066*Y,.029,P.trim,10)
                    for k in (-1,1):studs(b,p+.066*Y*k,Y*k,.023,M.cad)
            rods=[(node(i,bool((i+bay)%2)),node(i+1,not (i+bay)%2)) for i in range(4)]
            rods.extend((node(i,False),node(i,True)) for i in ([1,2,3] if bay==0 else [1,3]))
            for a,c in rods:
                # Adjacent struts fan into a shared shoe, with offset sockets.
                if abs(a.x-c.x)>.2:
                    a+=X*.052
                    c-=X*.052
                u=unit(c-a);L=(c-a).length
                end=[(.009,.026,M.lug),(.07,.027,P.trim),(.09,.039,M.lug),(.16,.039,M.cad),
                     (.18,.04,M.rod),(.186,.034,M.rod)]
                profile(b,a,u,end+[(L-t,r,end[max(i-1,0)][2]) for i,(t,r,m) in reversed(list(enumerate(end)))],12)
                if (idx+bay)%3==1:
                    b.cylinder(a+u*.225,a+u*.255,.0347,M.wire,12)
        ob=b.finish('Rib %02d • 13 rods, clevises & pins'%(idx+1),col)
        ob['rod_count']=13

def transitions(parent):
    col=collection('21   Floor cradles & end frames',parent)
    for x,s,station in [(F,-1,24.041),(A,1,31.492)]:
        b=Batch()
        for y in RIBS:
            z=top(x)+.035
            base=bottom(y)+.108
            # Leave two shoulder cut-outs for the potable water tanks and
            # their suspension rails immediately behind FR56.
            shoulder=s>0 and abs(y)>1.25
            end=3.967 if shoulder else 4.948
            for j in [-1,1]:
                b.box((station+.038*j,y,(end+base)/2),(.013,.079,end-base),M.flange)
            b.box((station,y,(end+base)/2),(.067,.015,end-base),M.spar)
            if not shoulder:
                b.beam((x+s*.093,y,z-.017),(station,y,4.867),.082,.116,M.web)
                b.beam((x+s*.121,y,z-.156),(station,y,4.463),.049,.056,M.flange)
            else:
                b.beam((x+s*.09,y,3.966),(station,y,3.939),.049,.056,M.flange)
            b.beam((x+s*.099,y,base),(station,y,base+.14),.067,.084,M.web)
            for v in np.linspace(base+.04,end-.059,3 if shoulder else 7):
                studs(b,(station+s*.0445,y,v),s*X,.013)
        for offset,z,w,h,m in [(0,4.908,.022,.093,M.web),(.0,4.961,.104,.013,M.flange),
                               (0,4.857,.104,.017,M.spar)]:
            b.box((station+offset,0,z),(w,2.38 if s>0 else 2*SPAN,h),m)
        spanwise(b,station,-SPAN,SPAN,lambda y:bottom(y)+.239,.091,.059,M.spar)
        b.finish(('Fwd' if s<0 else 'Aft')+' • Lower deck end frame',col)
    b=Batch()
    for x in np.linspace(F+.06,A-.06,9):
        z=top(x)+.133
        for y in RIBS:
            b.box((x,y,(z+4.951)/2),(.071,.064,4.951-z),M.spar)
        b.box((x,0,4.956),(.106,4.61,.017),M.lug)
        b.box((x,0,(z+4.946)/2),(.012,4.61,4.946-z),M.web)
        b.box((x,0,z+.006),(.08,4.61,.012),M.flange)
    b.finish('Main deck • Tapered crossheads',col)


def label(b,p,u,v,w,i):
    q=Vector(p)
    corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
    b.poly([q+u*(a*w/2)+v*(c*w/4) for a,c in corners],M.tags,
           uv=[((i%4+.5+.492*a)/4,1-(i//4+.5-.492*c)/4) for a,c in corners])

def bend(path,r):
    pts=list(map(Vector,path))
    out=[pts[0]]
    for a,c,d in zip(pts,pts[1:],pts[2:]):
        h=min(r,(c-a).length*.46,(d-c).length*.46)
        p=c+unit(a-c)*h
        q=c+unit(d-c)*h
        for t in (0,.18,.35,.5,.65,.82,1):
            out.append((1-t)**2*p+2*t*(1-t)*c+t*t*q)
    return out+[pts[-1]]

def band(b,p,u,r,ma,width=.022,n=16):
    p=Vector(p);v=unit(u)*width*.5
    b.cylinder(p-v,p+v,r,ma,n)

def pipe(b,path,r,ma,clad=False):
    points=list(map(Vector,path))
    n=22 if r>.09 else 12 if r>.025 else 8
    b.tube(bend(path,max(.059,2.38*r)),r,ma,n)
    for p,q in [(points[0],points[1]),(points[-1],points[-2])]:
        u=unit(q-p)
        if r<.04:
            band(b,p+u*.026,u,r*1.35,P.nickel,.044,10)
            band(b,p+u*.052,u,r*1.57,M.blue if ma!=M.blue else M.cad,.029,6)
        else:
            band(b,p+u*.035,u,r*1.069,P.gasket,.046,n)
            band(b,p+u*.046,u,r*1.098,P.al,.019,n)
    if clad:
        for a,c in zip(points,points[1:]):
            u=unit(c-a)
            L=(c-a).length
            for f in np.linspace(.29,.71,int(L/.44)):
                p=a+(c-a)*f
                band(b,p,u,r+.004,M.wrap,.048,n)
                band(b,p,u,r+.007,P.trim,.012,n)
                b.box(p-Z*r,(.027,.049,.024),P.al,.005,seg=1)

def loom(b,path,colors,r=.006):
    pts=bend(path,.116)
    for i,ma in enumerate(colors):
        a=tau*i/len(colors)
        b.tube([p+(Y*cos(a)+Z*sin(a))*r*1.49 for p in pts],r,ma,7)
    for a,c in zip(map(Vector,path),map(Vector,path[1:])):
        for j in range(int((c-a).length/.31)):
            p=a+(c-a)*((j+.5)/int((c-a).length/.31))
            band(b,p,c-a,2.67*r,P.gasket,.012,9)

def twin(b,name,cols):
    # Keep both halves editable with outward normals and legible data plates.
    b.finish('RH • '+name,cols[1])
    b.v=[(x,-y,z) for x,y,z in b.v]
    b.f=[face[::-1] for face in b.f]
    for i,uv in b.uvs.items():
        mid=sum(u for u,v in uv)/len(uv)
        b.uvs[i]=[(2*mid-u,v) for u,v in reversed(uv)]
    b.finish('LH • '+name,cols[0])

def fan(b,p,axis,r):
    u,v,w=frame(axis)
    o=Vector(p)
    def radial(t):return u*cos(t)+v*sin(t)
    wall=[(-.25,.962),(.10,.962),(.16,.986),(.162,1.055),(.11,1.068),(.078,1.012),(-.21,1.012),(-.25,1.04)]
    b.grid([[o+r*(radial(t*tau/44)*d+w*a) for a,d in wall] for t in range(44)],
           lambda i,j:[M.black,P.trim,P.nickel,M.iron,M.iron,M.iron,P.al,P.al][j],True,True)
    for i in range(13):
        t=i*tau/13
        rows=[]
        for a in np.linspace(.21,.948,7):
            angle=t+.48*a*a
            rows.append([o+r*(radial(angle+g)*a+w*(d*(1.15-.56*a)+h)) for g,d,h in
                         [(-.185,-.11,0),(.032,.038,.009),(.177,.083,0),(.176,.068,0),(.03,.022,0),(-.185,-.123,0)]])
        b.grid(rows,P.al if i%2 else M.lug,True,cap=True,rev=True)
    profile(b,o,w,[(a*r,d*r,m) for a,d,m in [(-.28,.27,P.trim),(.06,.27,M.iron),(.108,.24,P.nickel),(.151,.167,M.lug),(.16,.075,P.trim)]],24)
    for i in range(6):
        q=radial(tau*i/6)
        b.beam(o+w*.167*r+q*.17*r,o+w*.167*r+q*1.011*r,.012,.013,P.trim)
        studs(b,o+w*.168*r+q*1.021*r,w,.01)
    for a in (.37,.57,.772,.95):b.ring(o+w*r*.19,w,r*a,.0035,P.trim,36,5)

def machine(b,p,axis,r,L,kind):
    o=Vector(p);u,v,w=frame(axis)
    bands=[(-.5,.51,M.lug),(-.478,.714,P.trim),(-.407,.876,M.iron),
           (-.36,.891,P.al),(-.34,.953,P.trim),(-.30,.954,M.iron),
           (-.294,.829,M.iron),(.115,.829,P.al),(.134,.864,P.trim),(.157,.941,P.al),
           (.18,.94,M.iron),(.24,.999,M.iron),(.31,1,M.lug),(.373,.951,P.al),
           (.398,.832,M.iron),(.435,.598,M.iron),(.447,.484,P.trim),(.49,.461,P.al),(.50,.37,P.al)]
    profile(b,o,w,[(a*L,t*r,m) for a,t,m in bands],24)
    for i in range(22):
        co,si=circle(22)[i];q=u*co+v*si
        b.beam(o+q*.851*r-w*.285*L,o+q*.851*r+w*.083*L,.009,.067*r,M.lug,hint=q)
    for i in range(12):
        q=u*cos(tau*i/12)+v*sin(tau*i/12)
        studs(b,o+q*r*.877+w*.39*L,w,.011,M.cad)
        studs(b,o+q*r*.88-w*.343*L,-w,.011,M.cad)
    for a in [-.25,.027]:band(b,o+w*a*L,w,.91*r,P.al,.015,24)
    for a in (-.378,.219):
        band(b,o+w*L*a,w,r*(.904 if a<0 else 1.014),P.gasket,.013,24)
    o2=o-.101*L*w-v*.89*r
    b.box(o2,(.155,.109,.075),M.iron,.009,Matrix([w,u,v]).transposed(),seg=1)
    label(b,o2-v*.038,-w,u,.128,kind)

def comb(b,p,size,ma,tag=4):
    # Rectangular plate-fin block with individual folded fins and split headers.
    x,y,z=p
    l,w,h=size
    b.box(p,(l,w,h),M.iron,.024,seg=1)
    for sign in (-1,1):
        a=y+sign*w*.452
        b.box((x,a,z),(l+.014,.102,h+.014),ma,.022,seg=1)
        for t in (-1,1):
            for d in np.linspace(-.412*l,.412*l,7):studs(b,(x+d,a,z+t*(h*.5+.007)),Z*t,.009)
        for dx in [-.446*l,0,.446*l]:
            b.box((x+dx,y+sign*(w*.5+.004),z),(.034,.016,h*.96),P.al)
        for j in range(18):
            b.box((x,y+sign*(w*.5+.005),z+h*(j/18-.47)),(.797*l,.014,.006),P.trim)
    for sign in [-1,1]:
        a=z+sign*(h/2+.004)
        b.box((x,y,a),(l*.936,w-.157,.009),M.black)
        for j in range(52):
            b.box((x+(j/51-.5)*l*.902,y,a+sign*.01),(.005,w-.15,.016),P.trim)
        for dy in np.linspace(-.5*w+.073,.5*w-.073,6):
            b.box((x,dy+y,a+sign*.022),(l*.954,.018,.021),P.al)
        for dx in [-.47*l,.47*l,0]:
            b.box((x+dx,y,a+sign*.025),(.031,w-.098,.019),ma)
    for j in [-1,1]:
        b.box((x+j*.5*l,y,z),(.078,w*.948,h*.96),ma,.027,seg=2)
    label(b,(x,y+.5*w+.014,z),-X,Z,.18,tag)

def inlet(b,x0,y0,z0,x1,y1,z1,w,h,r):
    # Tapered rectangular to circular transition. Superellipse corner paths
    # let the flanged bell retain clearance over the curved canoe.
    rows=[]
    for f,k in [(0,1),(.041,1.025),(.058,1),(.156,1),(.68,.995),(.91,1),(.94,1.04),(.972,1.04),(1,1)]:
        row=[]
        for a,c in circle(36):
            u=(1-f)*copysign(abs(a)**.37,a)*w*.5+f*a*r
            v=(1-f)*copysign(abs(c)**.37,c)*h*.5+f*c*r
            row.append((x0+(x1-x0)*f,y0+(y1-y0)*f+u*k,z0+(z1-z0)*f+v*k))
        rows.append(row)
    b.grid(rows,lambda i,j:P.al if i in (0,1,5,6) else M.duct,True,rev=x1<x0,cap=True)
    for i in (2,4):b.tube(rows[i],.006,P.trim,7,True)

def refrigeration(cols):
    b=Batch()
    # Condenser, ground ventilation fan and ram-air transition.
    comb(b,(25.71,1.578,2.279),(1.05,1.006,.39),M.lug)
    inlet(b,25.161,1.578,2.292,24.49,1.64,2.342,.938,.387,.224)
    inlet(b,26.239,1.578,2.279,26.82,1.624,2.296,.968,.389,.24)
    fan(b,(26.89,1.624,2.296),X,.253)
    for f in (25.317,26.082):
        for j in (-1,1):
            b.box((f,1.578+j*.54,2.269),(.126,.089,.309),M.web,.014,seg=1)
            for k in (-1,1):studs(b,(f,1.578+j*.584,2.269+k*.102),j*Y,.015)
    twin(b,'CRU • Condenser matrix & fan',cols)
    b=Batch()
    pipe(b,[(24.495,1.64,2.342),(23.43,1.64,2.342),(22.58,2.027,2.502),(21.72,2.147,2.636),(21.125,2.147,2.636)],.185,M.duct,True)
    # Inlet bell above the existing forward grille.
    inlet(b,20.781,2.147,2.635,21.146,2.147,2.635,.523,.296,.182)
    for x in [21.37,21.58,21.79,22.,22.21]:
        z=2.635-max(x-21.72,0)*.156
        band(b,(x,2.147-max(x-21.72,0)*.14,z),X,.192,P.al,.025,22)
    pipe(b,[(23.95,1.58,2.317),(23.95,1.17,2.317),(23.31,1.123,2.261),(22.28,1.123,2.261)],.102,M.iron,True)
    for x in [23.49,24.235]:
        band(b,(x,1.64,2.342),X,.202,M.iron,.065,26)
        for i in (-1,1):
            b.beam((x,1.64+i*.194,2.342),(x,1.64+i*.24,2.54),.019,.025,P.al)
    twin(b,'Ram scoop transitions & branches',cols)
    b=Batch()
    machine(b,(27.887,1.729,2.268),X,.259,1.222,10)
    machine(b,(28.657,1.179,2.13),X,.169,.727,3)
    # Longitudinal evaporator, spool and filter drier.
    o=Vector((27.679,.945,2.103))
    profile(b,o,X,[(u,r,m) for u,r,m in [(-.63,.081,M.iron),(-.535,.143,P.al),(-.487,.161,M.lug),
            (.39,.161,P.al),(.44,.158,M.iron),(.526,.088,P.trim),(.549,.083,P.al)]],28)
    for i in [-.476,-.331,.19,.376]:band(b,o+X*i,X,.173,M.iron,.027,24)
    for i in (-1,1):
        y=1.729+i*.216
        b.box((27.89,y,2.081),(1.05,.076,.085),M.web,.012,seg=1)
        for x in (27.55,28.22):
            b.box((x,y,2.119),(.122,.091,.157),M.lug,.018,seg=1)
            studs(b,(x,y,2.036),-Z,.023,M.cad)
    label(b,o-.163*Z,X,-Y,.151,5)
    for i in (0,1):
        y=2.119+i*.148
        a=Vector((27.917,y,2.343))
        profile(b,a,X,[(-.52,.045,M.iron),(-.47,.067,P.al),(.361,.067,M.iron),(.41,.049,P.trim)],16)
        for dx in [-.371,.265]:band(b,a+dx*X,X,.072,M.cad,.024)
    twin(b,'CRU • Compressor, evaporator & receiver',cols)
    b=Batch()
    for i,(r,ma) in enumerate([(.041,P.al),(.032,M.bronze),(.024,P.nickel)]):
        z=2.127+i*.095
        pipe(b,[(25.31+i*.25,2.008,2.277),(25.31+i*.25,2.252,2.277),
                (25.55+i*.25,2.332,z),(27.054,2.332,z),(27.46+i*.18,2.233,z),
                (27.46+i*.18,1.902,2.27)],r,ma)
    pipe(b,[(28.433,1.729,2.265),(28.857,1.729,2.265),(28.857,1.492,2.129),(28.857,1.244,2.129)],.073,M.duct,True)
    pipe(b,[(27.298,1.726,2.263),(27.138,1.726,2.263),(27.138,1.324,2.146),(27.138,1.045,2.146)],.068,M.iron,True)
    pipe(b,[(27.898,1.838,2.107),(27.898,2.081,1.955),(27.255,2.081,1.955),(27.255,1.373,1.955),(27.393,1.025,1.962),(27.393,1.025,2.053)],.026,M.bronze)
    for i in range(3):
        x=27.596+i*.088
        pipe(b,[(x,2.118,2.335),(x,2.118,2.58),(x-.34,1.824,2.58),(x-.34,1.743,2.328)],.016,P.al)
    twin(b,'CRU • Discharge, return & equalisation lines',cols)

def carrier(cols):
    b=Batch()
    # Exposed channel sections and hangers underneath the pressure shell.
    for a,c,y,z in [(24.626,29.3,.704,2.318),(24.626,29.3,2.179,2.713),
                    (29.3,32.86,.704,2.313),(29.3,32.86,2.179,2.621)]:
        for dy,w,off,h,ma in [(0,.011,0,.082,M.spar),(0,.084,.044,.012,M.flange),(0,.084,-.044,.012,M.lug)]:
            b.box(((a+c)/2,y+dy,z+off),(c-a,w,h),ma)
        for x in np.linspace(a+.102,c-.102,7):
            for d in (-1,1):
                studs(b,(x,y+d*.027,z-.05),-Z,.009)
        for x in (a+.171,(a+c)*.5,c-.171):
            b.box((x,y,z-.076),(.165,.102,.049),M.web,.007,seg=1)
            for d in (-1,1):studs(b,(x+d*.048,y,z-.101),-Z,.015,M.cad)
    for x in (24.82,26.584,28.27,29.742,31.45,32.66):
        z=2.716 if x<29 else 2.612
        b.beam((x,.729,2.315),(x,2.179,z),.055,.052,M.spar)
        for y in (.704,2.179):
            h=2.315 if y<1 else z
            b.beam((x,y,h),(x,y,h-.274),.054,.031,M.lug)
            b.box((x,y,h-.28),(.093,.07,.033),P.trim)
            for d in (-1,1):studs(b,(x+d*.031,y,h-.296),-Z,.012,M.cad)
    for x in (25.307,26.049,27.566,28.195,29.429,30.173,31.123,32.034):
        for y in (.767,2.114):
            z=2.073 if x<26.2 else 1.952
            b.box((x,y,z),(.061,.108,.024),M.spar)
            b.cylinder((x,y,z),(x,y,2.302 if y<1 else 2.592),.017,P.al,10)
            band(b,(x,y,z+.046),Z,.03,M.cad,.062,6)
            studs(b,(x,y,z-.013),-Z,.022)
    twin(b,'Suspension channels, links & isolation mounts',cols)

def pump_set(cols):
    b=Batch()
    # Twin pumps, reservoir and valve rail per cooling loop.
    for i in range(2):
        y=1+i*.429
        machine(b,(29.796,y,2.098),X,.18,.84,7)
        b.box((29.756,y,2.265),(.529,.218,.048),M.web,.012,seg=1)
        for t in (-1,1):
            b.box((29.76+t*.193,y,2.278),(.074,.36,.027),M.lug,.01,seg=1)
            for d in (-1,1):studs(b,(29.76+t*.193,y+d*.15,2.263),-Z,.014)
        pipe(b,[(30.182,y,2.098),(30.397,y,2.098),(30.397,y,1.918),(30.397,1.696 if i else 1.429,1.918)],.049,P.al)
        pipe(b,[(29.39,y,2.098),(29.215,y,2.098),(29.215,y,2.32),(29.215,1.85,2.32)],.044,M.iron)
    p=Vector((30.14,1.962,2.244))
    profile(b,p,X,[(-.839,.089,M.iron),(-.787,.137,P.trim),(-.768,.156,P.nickel),
                  (-.697,.20,M.lug),(-.614,.23,M.duct),(.486,.23,M.lug),(.559,.214,P.al),
                  (.606,.172,M.iron),(.659,.088,P.trim),(.674,.079,P.al)],32)
    for dx in [-.478,.317]:
        band(b,p+dx*X,X,.237,P.gasket,.086,30)
        band(b,p+dx*X,X,.241,P.al,.055,30)
        b.box(p+dx*X-.234*Z,(.087,.122,.056),M.iron,.011,seg=1)
        for j in (-1,1):studs(b,p+dx*X-.262*Z+.036*Y*j,-Z,.014)
    for dx in [-.634,.471]:band(b,p+dx*X,X,.2315,M.cool,.027,30)
    b.box(p-Z*.228-X*.054,(.241,.106,.017),M.iron,.004,seg=1)
    label(b,p-Z*.237-X*.054,X,-Y,.181,6)
    for i in range(2):
        z=1.904+i*.243
        pipe(b,[(30.397,1.684,z),(30.397,1.949,z),(30.97,1.949,z),(30.97,1.813,2.338),(30.66,1.813,2.338)],.032+i*.003,M.lug)
    twin(b,'SCS • Twin pumps and accumulator',cols)
    b=Batch()
    for i in range(2):
        x=31.37+i*.41
        pipe(b,[(x,2.15,2.329),(x,1.651,2.329),(x,1.3,2.135),(x,.873,2.135)],.05,P.al)
        p=Vector((x,1.435,2.198))
        profile(b,p,Y,[(-.159,.062,P.trim),(-.14,.097,P.al),(-.118,.103,M.iron),(-.086,.096,M.iron),
                     (.086,.096,P.al),(.118,.103,P.trim),(.14,.097,M.iron),(.159,.062,M.iron)],18)
        b.box(p-.132*Z,(.194,.211,.167),M.iron,.024)
        b.box(p-.22*Z,(.173,.191,.021),P.trim,.007,seg=1)
        band(b,p-.238*Z,Z,.056,P.gasket,.02,16)
        band(b,p-.255*Z,Z,.048,P.al,.018,16)
        b.box(p-.276*Z,(.017,.09,.04),M.fire,.006,rot=(0,0,i*pi/2),seg=1)
        for t in [-1,1]:
            for u in [-1,1]:studs(b,p+X*t*.066+Y*u*.074-Z*.231,-Z,.009)
        pipe(b,[(x,2.148,2.329),(x,2.251,2.329),(x-.149,2.251,2.489),(30.162+i*.3,2.251,2.489),
                (30.162+i*.3,1.962,2.367)],.031,M.bronze)
    b.box((31.616,1.012,2.006),(.924,.347,.319),M.iron,.028)
    b.box((31.616,1.012,1.848),(.91,.34,.026),P.trim,.01,seg=1)
    b.box((31.616,1.012,1.831),(.874,.32,.022),M.lug,.007,seg=1)
    for i in range(22):
        b.box((31.682+i*.017,1.012,1.815),(.007,.246,.017),P.trim)
    label(b,(31.366,1.012,1.819),X,-Y,.251,11)
    for t in (-1,1):
        for i in range(7):
            studs(b,(31.212+.131*i,1.012+t*.146,1.82),-Z,.009)
    for y in [.928,1.011,1.093]:
        profile(b,Vector((32.071,y,2.002)),X,[(0,.034,P.trim),(.019,.037,P.al),(.062,.035,M.blue),
                (.095,.034,P.trim),(.129,.017,P.gasket)],12)
    twin(b,'SCS • Valves and controller',cols)

def trunks(cols):
    b=Batch()
    # Low-profile central insulated ducts follow the rise ahead of the box.
    path=[(22.282,1.124,2.262),(22.694,.799,2.251),(23.46,.332,2.214),
          (25.41,.332,2.13),(27.607,.332,2.061),(29.222,.332,2.061),
          (31.166,.401,2.097),(32.49,.401,2.097),(33.407,.708,2.118),(34.224,.708,2.118)]
    pipe(b,path,.117,M.duct,True)
    for a,c in zip(map(Vector,path),map(Vector,path[1:])):
        n=floor((a-c).length/.24)
        if n<3:continue
        for t in np.linspace(.207,.793,n):
            q=a+(c-a)*t
            band(b,q,c-a,.119,P.al,.01,18)
        for f in (.276,.685):
            p=a+(c-a)*f
            band(b,p,c-a,.124,P.gasket,.052,22)
            band(b,p,c-a,.128,M.lug,.03,22)
            b.box(p-Z*.126,(.04,.061,.031),M.cad,.006,seg=1)
            studs(b,p-Z*.141,-Z,.011)
    for x,y,z in [(24.48,.332,2.18),(28.285,.332,2.061),(31.955,.401,2.097)]:
        band(b,(x,y,z),X,.119,M.cool,.114,22)
        label(b,(x,y,z-.12),X,-Y,.106,13)
    for x in (26.15,30.527):
        pipe(b,[(x,.331,2.084),(x,.661,2.084),(x+.554,.661,2.136),(x+.554,1.229,2.136)],.069,M.duct,True)
    twin(b,'Ventilation risers & insulated mains',cols)
    b=Batch()
    for j,(ma,y,z,r) in enumerate([(M.bronze,.102,2.074,.039),(P.al,.147,2.184,.032),(M.fire,.112,1.963,.021)]):
        pipe(b,[(23.17,y,2.216+j*.042),(24.227,y,2.158+j*.043),(26.733,y,z),(31.955,y,z),(33.157,y+.079,z),(34.313,y+.079,z)],r,ma)
        for x in np.linspace(27.,31.555,8):
            band(b,(x,y,z),X,r+.006,P.trim,.034,12)
            band(b,(x+.083,y,z),X,r+.002,M.wire,.039,12)
    for j in range(2):
        z=1.918+j*.077
        pipe(b,[(27.018,.967,2.103),(26.81,.967,2.103),(26.81,.607+j*.109,z),
               (29.1,.607+j*.109,z),(29.1,1.113+j*.429,z),(29.467,1.113+j*.429,2.11)],.021,M.blue if j else P.al)
        pipe(b,[(30.395,1.365,z),(30.564,1.365,z),(30.564,.588+j*.113,z),
                (32.674,.588+j*.113,z),(33.116,1.107+j*.113,z),(34.233,1.107+j*.113,z)],.024,P.al if j else M.bronze)
    # Oblique branch to the far end of the secondary cooling run.
    pipe(b,[(31.696,1.869,2.311),(32.843,1.869,2.311),(33.426,1.593,2.29),(34.228,1.593,2.29)],.126,M.duct,True)
    twin(b,'Coolant lines & crossover manifolds',cols)
    b=Batch()
    for j,colors in enumerate([(M.wire,P.ink,M.wire,M.bronze,M.wire),(M.fire,P.gasket,P.gasket,M.fire,M.wire)]):
        z=2.053+j*.068
        loom(b,[(24.814,2.109,2.219),(24.814,2.331,z+.218),(26.2,2.331,z+.218),
                (26.7,2.349,z),(28.95,2.349,z),(29.3,2.292,z),(31.086,2.292,z),
                (32.53,2.292,z),(32.794,1.767,z),(32.794,1.226,z),(32.308,1.012+j*.081,2.002),
                (32.193,1.012+j*.081,2.002)],colors,.0075)
        for x in (27.981,29.651):
            loom(b,[(x,2.343,z),(x,2.263,z-.121),(x,2.016,z-.121),(x,1.942,z-.041)],colors,.0054)
    for x in np.linspace(26.811,32.362,11):
        y=2.345 if x<29 else 2.292
        b.box((x,y,2.092),(.046,.077,.148),M.lug,.011,seg=1)
        studs(b,(x,y+.0385,2.092),Y,.014,M.cad)
        b.beam((x,y,2.158),(x,2.183,2.618 if x>29 else 2.715),.022,.025,M.spar)
    loom(b,[(32.193,.928,2.002),(32.337,.928,2.002),(32.683,1.365,2.012),
            (33.119,1.409,2.029),(34.251,1.409,2.029)],(M.cool,M.wire,M.fire,P.gasket,M.wire))
    twin(b,'Laced control looms, plugs & P-clips',cols)

def pack(cols):
    # Local X runs outboard, local Y faces the leading edge. Carry the
    # equipment cradle along the sweep and rise of the fixed inboard wing.
    def place(b,name):
        angle=atan2(1,.7088)
        u,v=cos(angle),sin(angle)
        b.v=[(22.14+.7088*(5.48-3.57)+.347+x*u-y*v,5.48+x*v+y*u,4.246+.87*z+.129*x)
             for x,y,z in b.v]
        twin(b,name,cols)

    b=Batch()
    for s in (-1,1):
        comb(b,(s*1.333,0,-.013),(.524,.373,.719),M.lug,9)
        for t in (-1,1):
            for i in range(2):
                z=-.181+i*.322
                b.box((s*1.333,t*.198,z),(.443,.023,.255),M.black)
                for k in range(33):
                    b.box((s*1.333+(k-16)*.0129,t*.214,z),(.004,.012,.231),P.trim)
                for offset in (-.11,0,.11):
                    b.box((s*1.333,t*.222,z+offset),(.466,.009,.009),P.al)
                for offset in [-.221,.221]:
                    b.box((s*1.333+offset,t*.222,z),(.014,.014,.243),M.iron)
                    for j in [-1,1]:studs(b,(s*1.333+offset,t*.229,z+.094*j),t*Y,.008,M.cad)
            b.box((s*1.333,t*.209,-.024),(.458,.017,.056),M.iron)
            label(b,(s*1.333,t*.218,-.024),-X*t,Z,.098,9)
        for k in [-1,1]:
            for dx in [-.143,.143]:
                o=Vector((s*1.333+dx,0,k*.355))
                band(b,o,k*Z,.061,P.trim,.102)
                band(b,o+Z*(k*.049),Z,.076,P.al,.019)
                for i in range(8):
                    co,si=circle(8)[i]
                    studs(b,o+Z*k*.059+(X*co+Y*si)*.064,k*Z,.006,M.cad)
    place(b,'AGU • Dual heat exchangers & headers')

    b=Batch()
    for s in (-1,1):
        machine(b,(s*.644,0,-.009),s*X,.182,.549,8)
        # Annular turbine cases, tapered exhaust and fan guards.
        for j in range(2):
            a=s*(.435+j*.142)
            band(b,(a,0,-.009),X,.183+j*.009,P.trim,.096,24)
            for k in (-1,1):
                band(b,(a+.039*k,0,-.009),X,.19+j*.01,M.lug,.018,24)
                for i in range(12):
                    co,si=circle(12)[i]
                    studs(b,(a+.048*k,co*.179,-.009+si*.179),k*X,.008,M.cad)
        fan(b,(s*.966,0,-.009),s*X,.201)
        for j in range(8):
            co,si=circle(8)[j]
            b.beam((s*.832,.161*co,-.009+.161*si),
                   (s*.927,.199*co,-.009+.199*si),.011,.019,P.al)
        band(b,(s*.923,0,-.009),X,.212,P.trim,.022,30)
        band(b,(s*1.027,0,-.009),X,.206,M.duct,.043,28)
        b.box((s*.592,.167,.101),(.154,.052,.091),M.iron,.011,seg=1)
        label(b,(s*.592,.194,.101),-X,Z,.127,8)
        for q in (-1,1):
            b.beam((s*.582,q*.179,-.072),(s*.342,q*.168,-.339),.019,.02,M.lug)
            b.beam((s*.87,q*.157,.087),(s*1.095,q*.167,.338),.017,.022,M.lug)
    place(b,'AGU • Paired air cycle machines')

    b=Batch()
    comb(b,(0,0,.084),(.457,.334,.437),M.iron,4)
    for t in (-1,1):
        b.box((0,.171*t,.074),(.397,.035,.329),M.iron,.013,seg=1)
        for i in range(18):
            b.box((0,.198*t,.071+(i-8.5)*.016),(.351,.026,.008),P.trim)
        b.box((0,.21*t,.073),(.144,.015,.082),P.al)
        label(b,(0,.218*t,.073),-X*t,Z,.124,4)
    profile(b,Vector((0,0,-.307)),X,[(-.411,.05,P.trim),(-.324,.063,M.lug),(-.213,.111,M.lug),
            (-.185,.127,M.duct),(.194,.127,M.iron),(.235,.116,P.al),(.338,.064,M.iron),(.394,.052,P.trim)],24)
    for d in (-1,1):
        band(b,(d*.155,0,-.307),X,.131,M.iron,.026,24)
        band(b,(d*.244,0,-.307),X,.114,P.trim,.019,22)
        pipe(b,[(d*.373,0,-.307),(d*.579,0,-.307),(d*.629,0,-.089)],.054,P.al)
        pipe(b,[(d*.189,0,.004),(d*.308,0,.004),(d*.408,0,.004)],.106,M.duct)
        pipe(b,[(d*.169,.073,.126),(d*.32,.073,.126),(d*.32,.073,.297),
                (d*.782,.073,.297),(d*.782,.073,.049)],.077,M.iron)
    pipe(b,[(0,-.097,-.294),(0,-.187,-.294),(0,-.187,-.513)],.022,M.bronze)
    place(b,'AGU • Condenser & water separator')

    b=Batch()
    for s in (-1,1):
        pipe(b,[(s*1.476,0,.361),(s*1.476,0,.523),(s*1.086,0,.523),
                (s*.954,-.094,.413),(s*.142,-.094,.413),(s*.142,-.094,.228)],.076,M.duct,True)
        pipe(b,[(s*1.19,0,-.374),(s*1.19,0,-.50),(s*.944,0,-.50),
                (s*.79,0,-.411),(s*.79,0,-.117)],.073,M.lug,True)
        pipe(b,[(s*1.476,0,-.375),(s*1.476,0,-.557),(s*1.657,0,-.557)],.071,M.iron)
        pipe(b,[(s*1.19,0,.335),(s*1.19,0,.436),(s*.983,.113,.436),(s*.916,.113,.339),
                (s*.916,.113,.103)],.066,P.al)
        pipe(b,[(s*.495,-.068,-.142),(s*.495,-.068,-.497),(s*.212,-.068,-.497),
                (s*.212,-.068,-.35)],.051,M.duct,True)
        # Bleed line expansion joints, short corrugated sections between flanges.
        for i in range(11):
            a=s*(.446+i*.029)
            band(b,(a,-.094,.413),X,.082,M.iron,.012,20)
            band(b,(a,-.094,.413),X,.085,P.al,.006,20)
        for i in (-1,1):
            p=Vector((s*.878,-.094,.413))
            band(b,p+X*i*.029,X,.096,M.lug,.019,22)
            for j in range(8):
                co,si=circle(8)[j]
                studs(b,p+X*i*.039+(Y*co+Z*si)*.086,i*X,.0075,M.cad)
        band(b,(s*.878,-.094,.413),X,.085,M.black,.035)
        b.box((s*.878,.045,.413),(.121,.135,.117),M.iron,.016)
        b.box((s*.878,.107,.413),(.133,.025,.13),P.trim,.007,seg=1)
        for i in (-1,1):
            for j in (-1,1):
                studs(b,(s*.878+i*.049,.119,.413+j*.049),Y,.009)
        for z in (-.307,.283):
            pipe(b,[(s*1.585,.1,z),(s*1.637,.1,z),(s*1.637,.1,z*.66),
                    (s*1.637,-.109,z*.66),(s*1.587,-.109,z*.66)],.018,M.bronze)
    place(b,'AGU • Bypass, bellows & pneumatic valves')

    b=Batch()
    for side in (-1,1):
        for d in (-1,1):
            y=side*.178;z=d*.404
            b.box((0,y,z),(3.277,.026,.046),M.web)
            b.box((0,y,z+d*.025),(3.277,.062,.009),M.flange)
            for x in np.linspace(-1.51,1.51,16):
                studs(b,(x,y,z+d*.03),Z*d,.009)
        for x in [-1.608,-1.043,-.27,.27,1.043,1.608]:
            b.box((x,side*.188,0),(.037,.045,.802),M.spar)
            for d in (-1,1):
                b.box((x,side*.183,d*.396),(.078,.06,.076),M.lug,.009,seg=1)
                studs(b,(x,side*.213,d*.396),Y*side,.012,M.cad)
        for x in (-1.59,-1.018,1.018,1.59):
            b.box((x,0,side*.364),(.056,.416,.025),M.lug)
            for t in (-1,1):studs(b,(x,t*.119,side*.377),Z*side,.011)
    for s in (-1,1):
        for j in range(3):
            x=s*(.424+j*.108)
            p=Vector((x,.122,-.267))
            profile(b,p,Y,[(-.096,.021,P.trim),(-.063,.033,M.lug),(-.013,.032,M.iron),
                            (.013,.043,P.al),(.046,.037,M.blue),(.068,.025,P.trim)],12)
            pipe(b,[p-Y*.042,p-Y*.223,(x,-.101,-.115)],.011,P.al)
        loom(b,[(s*1.556,.16,-.238),(s*1.556,.157,-.459),(s*.855,.157,-.459),
                (s*.76,.185,-.275),(s*.424,.185,-.275)],(P.gasket,M.wire,M.fire,M.wire),.0047)
        loom(b,[(s*.82,.061,.419),(s*.774,.152,.456),(s*.483,.171,.456),
                (s*.329,.17,.354),(s*.329,.17,.204),(s*.593,.17,.131)],(M.fire,P.gasket,M.wire,M.wire),.005)
        pipe(b,[(s*.67,-.089,.112),(s*.67,-.187,.251),(s*.219,-.187,.251),
                (s*.219,-.187,.153),(s*.105,-.145,.153)],.013,M.bronze)
    place(b,'AGU • Cradle, transducers & braided leads')


def fittings(parent):
    col=collection('21   Truss feet & shear ties',parent)
    for k,y in enumerate(RIBS):
        b=Batch()
        for bay,(x0,x1) in enumerate([(F+.161,C-.164),(C+.164,A-.161)]):
            for i,x in enumerate(np.linspace(x0,x1,5)):
                for up in (0,1):
                    if (i in (0,4) or (bay and i==2)) and up!=bay:continue
                    d=2*up-1
                    h=top(x) if up else bottom(y)
                    foot=Vector((x,y,h-.034*d))
                    b.box(foot,(.218,.203,.022),M.spar)
                    for t in [-1,1]:
                        b.box(foot+Y*t*.064-Z*.018*d,(.158,.012,.051),M.flange)
                        for j in (-1,1):
                            q=foot+X*.074*j+Y*t*.082-Z*.012*d
                            studs(b,q,-Z*d,.011,M.cad)
                    if i in (0,4):
                        # Triangular, folded gussets on the spar-adjacent feet.
                        face=1 if i==4 else -1
                        for j in [-1,1]:
                            web=[(x+face*a,y+j*.071,h-d*z)
                                 for a,z in [(-.022,.052),(.123,.052),(.123,.231),(.083,.218),(-.022,.11)]]
                            b.grid([web,[(x1a,y1a+j*.013,z1a) for x1a,y1a,z1a in web]],M.lug,True,
                                   s=False,cap=True,rev=d*face*j<0)
                            for a,z in [(.044,.094),(.096,.153)]:
                                studs(b,(x+face*a,y+j*.084,h-d*z),j*Y,.012)
        b.finish('Rib %02d • Joint pads & spar gussets'%(k+1),col)
    b=Batch()
    for x,d in [(F,-1),(A,1)]:
        for i in [-1,1]:
            p=Vector((x+.018*d,i*1.698,4.114))
            b.box(p+X*d*.003,(.008,.166,.089),P.trim)
            label(b,p+X*d*.008,Y*d,Z,.151,0)
        # Connect the fore and aft end frames along the two shelf levels.
        for side in (-1,1):
            y=side*(1.164 if d>0 else 2.129)
            h=bottom(y)+.326
            q=Vector((x+.143*d,y,h))
            end=Vector((x+.897*d,y,4.686))
            b.beam(q,end,.045,.065,M.spar)
            for p in (q,end):
                b.box(p,(.113,.058,.099),M.lug,.009,seg=1)
                studs(b,p+Y*.03*side,Y*side,.019,M.cad)
    b.finish('End frame • Diagonal clips & identification',col)

def details(cols):
    b=Batch()
    # Flow couplings and connections on the paired receivers.
    for i in range(2):
        y=2.119+i*.148
        pipe(b,[(28.309,y,2.343),(28.595+i*.106,y,2.343),
                (28.595+i*.106,1.966,2.431),(28.208+i*.106,1.837,2.411)],.023,M.iron)
    for j in range(3):
        z=2.127+j*.095
        for x in (25.959,26.584):
            p=Vector((x,2.332,z))
            r=[.041,.032,.024][j]
            profile(b,p,X,[(-.07,1.02*r,P.al),(-.044,r+.009,M.blue),(-.013,r+.009,P.trim),
                           (.012,r+.009,P.nickel),(.04,r+.008,P.al),(.063,r*1.02,P.al)],12)
            band(b,p,X,r+.013,M.cad,.023,6)
    for x in (26.018,26.72):
        b.box((x,2.389,2.212),(.033,.014,.28),M.spar)
        for h in (2.095,2.32):studs(b,(x,2.396,h),Y,.009)
        b.beam((x,2.389,2.331),(x,2.172,2.708),.017,.022,M.web)
    for x in (22.718,24.066,25.351,26.365,27.619,29.223,30.475,31.599,32.296,33.862):
        y=1.99 if x<23 else 1.642 if x<24.5 else .335 if x<31 else .401 if x<33 else .708
        z=2.47 if x<23 else 2.343 if x<24.5 else 2.13 if x<26 else 2.064 if x<31 else 2.098
        r=.185 if x<24.5 else .117
        band(b,(x,y,z),X,r+.006,P.trim,.064,20)
        band(b,(x,y,z),X,r+.011,P.al,.036,20)
        p=Vector((x,y,z-r-.009))
        b.box(p,(.054,.085,.033),M.lug,.006,seg=1)
        for i in [-1,1]:
            studs(b,p-.017*Z+Y*i*.025,-Z,.01,M.cad)
    twin(b,'Duct clamps, receiver elbows & line unions',cols)
    b=Batch()
    # Aft coolant service head, offset from the gear and cargo envelope.
    p=Vector((32.699,1.76,1.982))
    b.box(p,(.648,.603,.19),M.iron,.026)
    b.box(p-Z*.093,(.619,.571,.024),P.gasket,.011,seg=1)
    b.box(p-Z*.11,(.598,.55,.026),M.lug,.009,seg=1)
    for i in range(3):
        q=p+X*(i-1)*.177+Y*.057-Z*.122
        band(b,q-.009*Z,Z,.074,P.trim,.019,20)
        band(b,q-.018*Z,Z,.062,P.al,.014,18)
        band(b,q-.026*Z,Z,.049,(M.fire,M.cool,M.blue)[i],.013,16)
        band(b,q-.036*Z,Z,.036,P.nickel,.015,8)
        b.box(q-Z*.05,(.018,.071,.016),P.ink,.004,seg=1)
        label(b,q-Y*.146-Z*.0018,X,-Y,.114,13+i)
    for j in [-1,1]:
        for x in np.linspace(-.263,.263,6):
            studs(b,p+X*x+Y*j*.253-.124*Z,-Z,.01)
        pipe(b,[p+X*j*.147+Z*.046,p+X*j*.147+Z*.218,p+X*j*.147+Y*.338+Z*.218,
                (32.326+.132*j,2.098,2.298),(32.326+.132*j,1.852,2.298)],.031,P.al)
        b.beam(p+X*.27*j+Z*.066,(32.699+j*.27,2.177,2.608),.027,.023,M.spar)
    twin(b,'Coolant service heads & panel fittings',cols)
    b=Batch()
    # Four short fan outlet supports, coupling lugs, locking hardware.
    for i in range(4):
        t=tau*(i+.5)/4
        d=Y*cos(t)+Z*sin(t)
        p=Vector((26.916,1.624,2.296))+d*.265
        q=Vector((26.276,1.578,2.278))+Y*copysign(.457,cos(t))+Z*copysign(.181,sin(t))
        w=unit(q-p)
        b.cylinder(p,q,.012,P.trim,12)
        for a,u in [(p,w),(q,-w)]:
            b.ball(a,(.025,.022,.021),M.iron,10,6)
            band(b,a+u*.06,u,.017,P.al,.085,12)
            band(b,a+u*.107,u,.02,M.cad,.021,6)
            studs(b,a+d*.022,d,.012)
    twin(b,'Condenser • Fan outlet stabilisers',cols)

def suspension(cols):
    # Underfloor rail at the joint between the two systems. The clamp feet
    # are part of the assembly and stay behind when a duct is hidden.
    b=Batch()
    for x,y,z in [(24.52,.332,2.164),(25.133,.332,2.142),(25.913,.332,2.115),
                  (26.705,.332,2.089),(27.481,.332,2.067),(28.42,.332,2.061),
                  (29.26,.332,2.061),(29.942,.358,2.074),(30.792,.388,2.09),
                  (31.639,.401,2.097),(32.392,.401,2.097),(33.652,.708,2.118)]:
        h=z+.136
        b.box((x,(y+.177)/2,h),(.039,y+.175,.019),M.spar)
        for t in (-1,1):
            o=Vector((x,y+.135*t,h))
            b.box(o,(.086,.072,.022),M.lug,.006,seg=1)
            studs(b,o-Z*.011,-Z,.011,M.cad)
            b.beam(o,(x,y+.122*t,z-.008),.013,.018,M.lug)
        a=Vector((x,y,z))
        b.tube([a+(Y*cos(t)-Z*sin(t))*.124 for t in np.linspace(0,pi,21)],.009,M.lug,9)
        b.tube([a+(Y*cos(t)-Z*sin(t))*.12 for t in np.linspace(0,pi,21)],.006,P.gasket,9)
        for t in (-1,1):
            band(b,a+Y*.121*t,Z,.016,P.trim,.032,10)
            band(b,a+Y*.121*t-Z*.02,Z,.017,M.cad,.014,6)
    # Aft collector bracket, the two hose connection plates and their unions.
    for x in (33.671,34.091):
        b.box((x,1.023,2.315),(.046,1.117,.02),M.flange)
        b.box((x,1.573,2.506),(.063,.366,.022),M.spar)
        b.beam((x,1.335,2.315),(x,1.39,2.501),.023,.022,P.al)
        for y,z,r in [(1.107,1.918,.024),(1.22,1.995,.024),(.708,2.118,.117),(1.593,2.29,.126)]:
            p=Vector((x,y,z))
            band(b,p,X,r+.006,P.gasket,.049)
            band(b,p,X,r+.01,P.al,.029)
            for d in (-1,1):
                q=p+Y*d*(r+.007)
                t=2.315 if y<1.38 else 2.505
                b.beam(q,(x,q.y,t),.014,.012,M.lug)
                studs(b,q-Z*.007,-Z,.01)
    twin(b,'Insulated saddles & aft collector mounts',cols)

def build():
    if not hasattr(P,'al'):paint()
    finishes()
    root=collection('Centre wing box & environmental control')
    dry=collection('Section 21  •  Dry centre wing box',root)
    covers(dry)
    spars(dry)
    trusses(dry)
    for s in (-1,1):root_joint(dry,s)
    transitions(dry)
    fittings(dry)
    belly=collection('Canoe  •  Supplemental cooling & services',root)
    cols=[collection(side+' • Refrigeration & coolant distribution',belly) for side in ('Port','Starboard')]
    refrigeration(cols)
    carrier(cols)
    pump_set(cols)
    trunks(cols)
    details(cols)
    suspension(cols)
    leading=collection('Wing roots  •  Air generation units',root)
    pack([collection(name,leading) for name in ('AGU 1 • Port','AGU 2 • Starboard')])
    return root
