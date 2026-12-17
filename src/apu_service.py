"""A380-841, FR112–117. Inspection study based on AC 2-7, 2-12, 5-4-8 and 10-0.
Only the supplied scene's new branch receives objects. All parts stay in place
throughout playback. The motion, offsets and concealed structure are inferred.
"""
from studio import *
from auxiliary import A, F, B, X, Y, Z, V, bolt, polar, rr, turn, palette, bends, plate
from section import section, point, mix
from functools import lru_cache

PROPS=[
    ('APU doors','Swing the two curved tail panels away from the PW980 and extend the support rods.'),
    ('APU intake','Raise the starboard air intake flap over the tail duct.'),
]
DOOR,INTAKE=[p[0] for p in PROPS]
HEAD0,HEAD1=6.986,7.575
SWING=radians(64.5)
GAP=.006
KEEL=.0028
FRAMES=tuple(F+.54*i for i in range(1,5))
INLET=65.706,1.036,.719,.488,.046
RELIEF=67.621,-1.116,.473,.431,.049
HALF=pi/2

def head(x):
    return HEAD0+(HEAD1-HEAD0)/(B-F)*(x-F)

@lru_cache(maxsize=16384)
def sill(x):
    w,lo,hi,mid=section(x)
    return asin((head(x)-mid)/(mid-lo))

def shaft(s):
    # A true straight line in three dimensions. Pad heights taper on the
    # curved skin. The deployed forward and aft tips correspond to AC 2-7.
    a=polar(F,sill(F),s,0)+.050*s*Y-.0275*Z
    b=polar(B,sill(B),s,0)+.006*s*Y-.0033*Z
    return a,unit(b-a)

def empty(c,name,p):
    o=bpy.data.objects.new(name,None)
    o.empty_display_type='PLAIN_AXES'
    o.empty_display_size=.027
    o.location=p
    c.objects.link(o)
    return o

def parent(o,p):
    if o and p:
        o.parent=p
        o.matrix_parent_inverse=Matrix.Translation(-p.location)
    return o

def hinge(c,name,origin,direction,drive,k,expr):
    p=empty(c,name,origin)
    p.rotation_mode='AXIS_ANGLE'
    p.rotation_axis_angle=(0.,*unit(direction))
    drive(p,'rotation_axis_angle',0,k,expr)
    return p

def read(items,key,dtype,n):
    a=np.empty((len(items),n),dtype)
    items.foreach_get(key,a.ravel())
    return a if n>1 else a[:,0]

class Cut:
    """Partition existing triangles at the actual paint surface. Edges shared
    by two cut faces get one new vertex. Unaffected triangles are reused en
    bloc with their original coordinates, material IDs, UVs and shading.
    """
    def __init__(self,obj,c,name):
        self.obj,self.c,self.name=obj,c,name
        m=obj.data
        assert obj.matrix_world==Matrix.Identity(4),obj.name
        v=read(m.vertices,'co',np.float32,3)
        f=read(m.loop_triangles,'vertices',np.int32,3)
        poly=read(m.loop_triangles,'polygon_index',np.int32,1)
        self.smooth=read(m.polygons,'use_smooth',bool,1)[poly]
        self.paint=read(m.polygons,'material_index',np.int32,1)[poly]
        self.uv=[]
        if m.uv_layers:
            loops=read(m.loop_triangles,'loops',np.int32,3)
            for layer in m.uv_layers:
                self.uv.append((layer.name,read(layer.data,'uv',np.float32,2)[loops]))
        self.N=None
        if m.has_custom_normals:
            # The smooth airframe uses a single custom normal per vertex.
            corners=read(m.loops,'vertex_index',np.int32,1)
            self.N=np.zeros_like(v)
            self.N[corners]=read(m.corner_normals,'vector',np.float32,3)
        self.v=v.astype(float)
        self.parts=[(f,np.arange(len(f)))]

    def partition(self,j,fields):
        """Convex clip in a local chart. Positive half-spaces are inside.
        Process only crossing cells. UV artwork lives in separate, whole
        submeshes on this model. Their face sets are selected by mask.
        """
        f,ids=self.parts[j]
        tests=np.atleast_2d(fields)
        maybe=np.ones(len(f),bool)
        inside=np.ones(len(f),bool)
        for d in tests:
            pos=d[f]>=0
            maybe&=pos.any(1)
            inside&=pos.all(1)
        outside=~maybe
        border=np.flatnonzero(maybe&~inside)
        cutfaces=[[],[]]
        cutids=[[],[]]
        coords=self.v
        newpts=[]
        newN=[]
        cache={}
        memo={}
        def data(i):
            return tests[:,i] if i<len(coords) else memo[i]
        def split(i,j,axis):
            key=(min(i,j),max(i,j),axis)
            if key not in cache:
                a=data(i)
                b=data(j)
                t=a[axis]/(a[axis]-b[axis])
                p=coords[i] if i<len(coords) else newpts[i-len(coords)]
                q=coords[j] if j<len(coords) else newpts[j-len(coords)]
                k=len(coords)+len(newpts)
                newpts.append(p+(q-p)*t)
                memo[k]=a+(b-a)*t
                if self.N is not None:
                    u=self.N[i] if i<len(coords) else newN[i-len(coords)]
                    v=self.N[j] if j<len(coords) else newN[j-len(coords)]
                    n=u+(v-u)*t
                    newN.append(n/max(1e-12,np.linalg.norm(n)))
                cache[key]=k
            return cache[key]
        for face_id in border:
            poly=f[face_id].tolist()
            def emit(ring,bucket):
                for i in range(1,len(ring)-1):
                    cutfaces[bucket].append((ring[0],ring[i],ring[i+1]))
                    cutids[bucket].append(ids[face_id])
            for axis in range(len(tests)):
                if not poly:break
                neg=[];pos=[]
                for prev,cur in zip(poly[-1:]+poly[:-1],poly):
                    a=data(prev)[axis]>=0
                    b=data(cur)[axis]>=0
                    if a!=b:
                        k=split(prev,cur,axis)
                        pos.append(k);neg.append(k)
                    (pos if b else neg).append(cur)
                emit(neg,0)
                poly=pos
            emit(poly,1)
        if newpts:
            self.v=np.vstack((self.v,newpts))
            if self.N is not None:self.N=np.vstack((self.N,newN))
        def group(mask,side):
            if not cutfaces[side]:return f[mask],ids[mask]
            fs=np.asarray(cutfaces[side],np.int32)
            ii=np.asarray(cutids[side],int)
            xyz=self.v[fs].astype(np.float32)
            q=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
            ok=np.sum(q*q,axis=1)>4e-23
            return np.vstack((f[mask],fs[ok])),np.r_[ids[mask],ii[ok]]
        self.parts[j]=group(outside,0)
        self.parts.append(group(inside,1))
        return len(self.parts)-1

    def choose(self,j,mask):
        f,ids=self.parts[j]
        self.parts[j]=(f[~mask],ids[~mask])
        self.parts.append((f[mask],ids[mask]))
        return len(self.parts)-1

    def centre(self,j=0):
        return self.v[self.parts[j][0]].mean(1).T

    def finish(self,j=0,c=None,name=None,pivot=None):
        f,ids=self.parts[j]
        if not len(f):return None
        keep=np.zeros(len(self.v),bool)
        keep[f]=True
        indices=np.cumsum(keep,dtype=np.int32)-1
        normal=self.N[keep].tolist() if self.N is not None else None
        ob=mesh(name or self.name,self.v[keep],indices[f],c or self.c,
                self.obj.data.materials,self.smooth[ids],self.paint[ids],normals=normal,all_tri=True)
        for layer,uv in self.uv:
            lay=ob.data.uv_layers.new(name=layer)
            lay.data.foreach_set('uv',uv[ids].ravel())
        for key in self.obj.keys():
            if key in ['construction','Painted fasteners']:ob[key]=self.obj[key]
        if 'Painted fasteners' in ob:ob['Painted fasteners']=len(f)//22
        return parent(ob,pivot)


def angles(v,sign):
    # Recover the elliptical angular coordinate of the tail loft. Only
    # sample section() in the two local charts, never the forward hull.
    x,y,z=v.T
    valid=(x>65.)&(x<68.53)
    t=np.zeros(len(x))
    xx,ii=np.unique(x[valid],return_inverse=True)
    w,lo,hi,mid=np.array([section(q) for q in xx])[ii].T
    dz=z[valid]-mid
    t[valid]=np.arctan2(dz/np.where(dz<0,mid-lo,hi-mid),sign*y[valid]/w)
    return t

def box_fields(m,box,s,inset=0.):
    x=m.v[:,0];t=angles(m.v,s)
    cx,ct,w,h,r=box
    a=w/2-r;b=h/2-r
    dx=x-cx;dt=t-ct
    # Keep the chart on its own side. A complete cone-ring mesh
    # crosses both the crown and the atan2 branch cut on the far side.
    return [s*m.v[:,1]-.01]+[abs(i)*a+abs(j)*b+r-inset-i*dx-j*dt for i,j in
            sorted(circle(20),key=lambda p:-max(abs(p[0]),abs(p[1])))]

def gate(v,s=0,inset=0.):
    x,y,z=v.T
    d=[x-F-inset,B-inset-x,head(x)-inset-z]
    if s:d.append(s*y-KEEL)
    return d

def panels(m,s,doors,label,outer=False,relief=None,flap=None):
    """One side of the hull and the original hairline parting strips."""
    j=m.partition(0,gate(m.v))
    leaf=m.partition(j,gate(m.v,s,GAP))
    if outer and s<0:
        ring=m.partition(leaf,box_fields(m,RELIEF,s))
        small=m.partition(ring,box_fields(m,RELIEF,s,.004))
        m.finish(small,doors.c,label+' • 315BL outer face',relief)
    if s>0:
        ring=m.partition(0,box_fields(m,INLET,s))
        little=m.partition(ring,box_fields(m,INLET,s,.005)) if outer else ring
        m.finish(little,flap.c,label+' • Intake '+('face' if outer else 'splice'),flap.pivot)
    m.finish(leaf,doors.c,label+' • '+('Painted outer face' if outer else 'Skin splice'),doors.pivot)
    return m.finish()

def basis(*v):
    return Matrix(v).transposed()

def fixed_frame(x,t,s):
    p=polar(x,t,s,0.)
    a=polar(x+.005,t,s,0)-polar(x-.005,t,s,0)
    b=polar(x,t+.005,s,0)-polar(x,t-.005,s,0)
    # Right-handed, normal toward the interior.
    n=unit(a.cross(b))*s
    u=unit(a)
    return p,u,n.cross(u),n

def screw(b,p,n,r=.0053,m=None,star=False):
    """Flush countersunk head with a recessed cross or a slotted insert."""
    n=unit(n)
    u=unit(n.cross(Y if abs(n.y)<.8 else X))
    v=n.cross(u)
    b.cylinder(p-n*.0007,p+n*.0006,r*1.25,P.ink,10)
    b.cylinder(p+n*.0005,p+n*.0012,r*1.03,m or P.nickel,10,r*.89)
    b.box(p+n*.0012,(r*1.16,r*.25,.00028),P.gasket,rot=basis(u,v,n))
    if star:b.box(p+n*.00122,(r*.23,r*1.14,.0003),P.gasket,rot=basis(u,v,n))

def idplate(b,k,p,u,v):
    n=unit(u.cross(v))
    b.box(p-n*.0017,(u.length+.004,v.length+.004,.003),A.an,.001,
          basis(unit(u),unit(v),n),1)
    plate(b,k,p,u,v)
    for i in [-1,1]:
        for j in [-1,1]:screw(b,p+u*(.462*i)+v*(.423*j),n,.0021)

def shell_mark(b,s,k,x,t,w):
    dt=.005*w/(polar(x,t+.005,s)-polar(x,t-.005,s)).length
    for j in range(4):
        for i in range(6):
            corners=[((i+h)/6,(j+a)/4) for h,a in ((0,0),(1,0),(1,1),(0,1))]
            b.poly([polar(x-s*w*(h-.5),t+dt*(a-.5),s,-.00142) for h,a in corners],
                   A.labels,True,uv=[((k%3+.004+.992*h)/3,1-(k//3+.006+.988*(1-a))/6) for h,a in corners])

def rim(box,extra=0.,pitch=.033):
    x,t,w,h,r=box
    a=rr(x,t,w+extra*2,h+extra*2,r+extra,6)
    return [(mix(u,v,j/n),mix(y,z,j/n)) for (u,y),(v,z) in zip(a,a[1:]+a[:1])
            for n in [1 if abs(v-u)>1e-8 and abs(z-y)>1e-8 else max(1,ceil(hypot(v-u,(z-y)*1.6)/pitch))]
            for j in range(n)]

def edge(s,box,width,d):
    return [polar(x,t,s,d) for x,t in rim(box,width)]

def flange_ring(b,s,box,profile):
    # All four straight lengths stay constant through the section.
    b.grid([edge(s,box,w,d) for w,d,m in profile],lambda i,j:profile[i][2],True,rev=s>0,s=False)

def turnbuckle(c,name,a,p,pivot,m=0):
    """Two rigid, coaxial telescoping parts. Spherical bearings at the two
    endpoints. Each part tracks the other's centre without a constraint cycle.
    """
    goal=parent(empty(c,name+' • Moving eye',p),pivot)
    base=empty(c,name+' • Fixed eye',a)
    distance=(a-p).length
    end=distance*(.72 if not m else .76)
    for moving in (False,True):
        b=Batch()
        if moving:
            turn(b,(0,0,0),Z,[(.011,.016),(.049,.016),(.057,.012),(.073,.0108),
                    (distance*.69,.0108),(distance*.707,.0104)],P.nickel,20)
            b.cylinder(Z*.032,Z*.045,.0173,A.br,8)
            b.ring(Z*.051,Z,.0145,.0017,A.grom,18)
        else:
            turn(b,(0,0,0),Z,[(.012,.017),(.036,.017),(.046,.021),(.065,.021,A.br),
                (.071,.021),(.081,.0185),(end-.068,.0185),(end-.061,.022),
                (end-.020,.022,A.an),(end-.018,.021),(end-.01,.021),(end-.009,.017),
                (end,.017),(end,.0122,A.grom),(end-.005,.0119)],A.ca,24,False)
            for z in (.063,.071,end-.066,end-.019,end-.008):
                b.ring(Z*z,Z,.0203,.00175,A.an if z<.08 else P.nickel,24)
            b.cylinder(Z*(end-.055),Z*(end-.028),.0226,A.yl if not m else A.blue,24)
            for z in (end-.05,end-.033):b.ring(Z*z,Z,.0227,.00098,A.grom,24,5)
            if not m:
                for z in (.121,.145):b.cylinder(Z*z,Z*(z+.010),.0189,A.an,24)
                b.box(Y*.019+Z*(end-.043),(.022,.019,.042),A.yl,.004)
                for z in (end-.054,end-.032):bolt(b,Y*.028+Z*z,Y,.004,A.an)
            else:
                turn(b,(0,0,0),Z,[(.032,.024),(.052,.031),(.14,.031),(.15,.024)],A.an)
                b.ring(Z*.055,Z,.031,.003,A.gold)
                b.box(Y*.028+Z*.091,(.031,.026,.072),P.trim,.005)
        b.ball((0,0,0),(.022,.022,.022),A.an,20,10)
        o=b.finish(name+(' • Chrome rod' if moving else ' • Sleeve'),c)
        o.location=p if moving else a
        if moving:parent(o,pivot)
        elif not m:
            # The door stays point downward throughout their stroke. Starting
            # from positive Z forces a roll through the antipodal singularity
            # as the rod crosses the vertical. Use a downward local rest axis.
            o.rotation_euler.x=pi
        link=o.constraints.new('DAMPED_TRACK')
        link.name='Opposite bearing'
        link.target=base if moving else goal
        link.track_axis='TRACK_Z'

def clevis(b,p,root,axis,side=.038):
    u=unit(axis)
    v=unit(root-p-u*u.dot(root-p))
    w=u.cross(v)
    for k in (-1,1):
        a=p+u*.026*k
        q=root+u*.026*k
        b.beam(a,q,.044,.008,A.ca,.003,hint=u)
        b.cylinder(a-u*.004,a+u*.004,.022,A.ca,20)
        b.cylinder(p+u*.030*k,p+u*.032*k,.0135,A.br,14)
    b.box(root,(.079,side,.010),A.mg,.003,basis(u,w,-v),1)
    b.cylinder(p-u*.033,p+u*.033,.0088,P.nickel,14)
    bolt(b,p+u*.032,u,.008)
    bolt(b,p-u*.032,-u,.008)
    for k in (-1,1):
        for h in (-1,1):bolt(b,root+u*.032*k+w*side*.343*h-v*.005,-v,.0046,P.nickel)


class Door:
    def __init__(self,root,s,drive):
        self.s=s
        self.code='315AL' if s<0 else '315AR'
        self.c=collection('APU doors • '+self.code,root)
        self.origin,self.axis=shaft(s)
        phase='(u-.15)/.80' if s<0 else '(u-.20)/.80'
        self.pivot=hinge(self.c,self.code+' • Hinge axis',self.origin,self.axis,drive,DOOR,
            f'{SWING*s/2:.11f}*(1-cos(pi*min(1,max(0,{phase}))))')
        self.pivot['Door']=self.code
        self.pivot['Axis length (m)']=(B-F)/self.axis.x

    def finish(self,b,label):
        return parent(b.finish(self.code+' • '+label,self.c),self.pivot)

    def at(self,x,q,d=.0):
        return polar(x,-HALF+q*(HALF+sill(x)),self.s,d)

    def surf(self,x,q,d=0.):
        return fixed_frame(x,-HALF+q*(HALF+sill(x)),self.s)

    def side(self,x,q):
        return unit(self.at(x,q+.01)-self.at(x,q-.01))

    def structure(self):
        s=self.s
        fixed=Batch();edgebar=Batch();frame=Batch();skin=Batch()
        # The fixed aperture terminates at the two stepped diaphragms.
        # Roll the metal skin into the gap and fold back a gasket seat.
        for x,e in ((F,1),(B,-1)):
            def station(dx,d,low=0,high=1,n=55):
                return [self.at(x+dx*e,q,d) for q in np.linspace(low,high,n)]
            prof=[(0,-.00015,P.trim),(-.001,.003,A.ca),(-.002,.013,A.ca),(-.020,.022,A.rib),
                  (-.019,.043,A.rib),(-.009,.070,A.ca),(-.007,.095,A.ca),(-.021,.096,None)]
            fixed.grid([station(a,d) for a,d,_ in prof],lambda i,j:prof[i][2],s=False,rev=(e==s))
            fixed.tube(station(-.0009,.006),.0032,A.grom,10)
            fixed.tube(station(-.011,.063),.008,A.seal,10)
            fixed.tube(station(-.024,.083),.010,A.ca,10)
            for q in np.linspace(.035,.96,22):
                p=self.at(x-.01*e,q,.086)
                bolt(fixed,p,X*e,.0057,P.nickel)
            # A scarf in the rear return allows the curved panel to travel
            # aft while it rotates about the convergent hinge line.
            prof=[(.006,-.0002,P.trim),(.0065,.002,P.al),(.008,.005,P.al),(.017,.015,A.ca),
                   (.035,.020,A.ca),(.042,.027,A.ca),(.061,.028,None)]
            edgebar.grid([station(a,d,.003,.994) for a,d,_ in prof],lambda i,j:prof[i][2],s=False,rev=e!=s)
            edgebar.tube(station(.011,.005,.006,.985),.0037,A.grom,10)
            edgebar.tube(station(.031,.018,.009,.981),.0042,A.seal,10)
            edgebar.tube(station(.013,-.0001,.004,.992),.0014,P.rivet,8)
            for q in np.linspace(.046,.967,19):
                a,_,v,n=self.surf(x+e*.023,q)
                screw(edgebar,a-n*.00015,-n,.0048,P.rivet)
            for sign in (-1,1):
                q=.219 if sign<0 else .812
                pt=self.at(x-e*.007,q,.069)
                fixed.box(pt,(.019,.123,.064),A.an,.008,basis(e*X,self.side(x,q),unit((e*X).cross(self.side(x,q)))))
                for a in (-1,1):
                    bolt(fixed,pt+self.side(x,q)*a*.046+e*X*.01,e*X,.0075)
        xs=np.linspace(F,B,85)
        def upper(x,h,d):return polar(x,sill(x)+h/section(x)[0],s,d)
        # Compound-curved header with a support rail inside the bay.
        prof=[(0.,-.00018,P.trim),(.001,.002,A.an),(.002,.012,A.ca),(.009,.051,A.rein),
              (.019,.087,A.ca),(.038,.089,A.ca),(.042,.071,A.rib),(.065,.071,None)]
        fixed.grid([[upper(x,h,d) for x in xs] for h,d,m in prof],lambda i,j:prof[i][2],rev=s<0,s=False)
        fixed.tube([upper(x,.002,.006) for x in xs],.0042,A.grom,10)
        fixed.tube([upper(x,.007,.041) for x in xs],.0056,A.seal,10)
        fixed.tube([upper(x,.045,.089) for x in xs],.0078,A.ca,10)
        for x in np.linspace(F+.027,B-.027,47):
            p,u,v,n=fixed_frame(x,sill(x)+.025,s)
            screw(fixed,p-n*.0003,-n,.0053,P.rivet)
            bolt(fixed,upper(x,.03,.089),n,.0063,P.nickel)
        # Live head member and lower centreline return. Both are closed at
        # their outer edge. Striker sockets occupy the heavier keel member.
        for top in (True,False):
            def bank(x,off,d):
                if top:return upper(x,-off,d)
                return polar(x,-HALF+off/section(x)[0],s,d)
            prof=[(.006 if top else KEEL,-.00016,P.trim),
                  (.0068 if top else KEEL,.003,A.ca),(.008 if top else .003,.016,A.ca),
                  (.013 if top else .004,.047,A.ca),(.022 if top else .005,.059,A.ca),
                  (.057,.058,A.ca),(.064,.049,A.mg),(.064,.023,A.mg),(.092,.022,None)]
            def line(o,d):return [bank(x,o,d) for x in np.linspace(F+.007+max(0,d)*.78,B-.007-max(0,d)*.78,90)]
            edgebar.grid([line(o,d) for o,d,_ in prof],lambda i,j:prof[i][2],rev=(s>0)==top,s=False)
            for o,d,r,m in [(.008,.003,.0034,A.grom),(.018,.048,.005,A.seal),(.045,.058,.0037,A.ca)]:
                edgebar.tube(line(o,d),r,m,8)
            for x in np.linspace(F+.071,B-.071,36):
                t=sill(x)-.038/section(x)[0] if top else -HALF+.043/section(x)[0]
                p,u,v,n=fixed_frame(x,t,s)
                screw(edgebar,p-n*.0002,-n,.0047,P.rivet)
                bolt(edgebar,bank(x,.029,.058),n,.0053,P.nickel)
        fixed.finish(self.code+' • Aperture, returns & seat seals',self.c)
        self.finish(edgebar,'Scarfed edges & centre sill')
        # A continuous liner, trimmed for the forward-hinged pressure panel.
        # Form separate shallow embossed trays between the five hat sections.
        U=(F+.026,*FRAMES,B-.026)
        L=[.036,.18,.34,.50,.66,.82,.962]
        for j,(x0,x1) in enumerate(zip(U,U[1:])):
            for i,(l,h) in enumerate(zip(L,L[1:])):
                xs=np.linspace(x0,x1,17)
                ts=np.linspace(l,h,12)
                rows=[]
                for k,x in enumerate(xs):
                    row=[]
                    for z,q in enumerate(ts):
                        puff=sin(k*pi/(len(xs)-1))*sin(z*pi/(len(ts)-1))
                        d=.018+(.007+.0008*sin(9*q+4*x))*sqrt(max(puff,0))
                        row.append(self.at(x,q,d))
                    rows.append(row)
                skin.grid(rows,A.blanket if (i+j*3)%8 else A.sh,rev=s>0)
                for x in (x0+.025,x1-.025):
                    skin.tube([self.at(x,q,.020) for q in ts],.0023,A.sh,6)
        for x0,x1 in zip(U,U[1:]):
            for k,q in enumerate(L[1:-1]):
                cross=[(-.025,.018),(-.017,.020),(-.010,.041),(.010,.041),(.017,.020),(.025,.018)]
                xs=np.linspace(x0+.017,x1-.017,15)
                frame.grid([[polar(x,mix(-HALF,sill(x),q)+a/section(x)[0],s,d) for a,d in cross]
                           for x in xs],lambda i,j:A.ca if j==2 else A.sh,s=False,rev=s>0)
                for x in (x0+.073,(x1+x0)*.5,x1-.073):
                    p=self.at(x,q,.041)
                    n=self.surf(x,q)[3]
                    bolt(frame,p,n,.0046,P.nickel)
        for i,x in enumerate(FRAMES):
            # Internal transverse frames align to FR113–116 and the knuckles.
            sections=[(.033,.96)] if s>0 or i!=3 else [(.033,.176),(.667,.96)]
            for q0,q1 in sections:
                profile=[(-.046,.023),(-.027,.023),(-.015,.063),(-.026,.067),(-.026,.074),
                         (.026,.074),(.026,.067),(.015,.063),(.027,.023),(.046,.023)]
                rows=[[self.at(x+dx,q,d) for dx,d in profile] for q in np.linspace(q0,q1,39)]
                frame.grid(rows,lambda i,j:A.ca if j in (0,4,8) else A.rib,s=False,rev=s<0)
                for row in [rows[0],rows[-1]]:frame.poly(row,A.rib)
                for q in np.linspace(q0+.019,q1-.019,max(3,round(10*(q1-q0)))):
                    for e in (-1,1):
                        p=self.at(x+e*.014,q,.074)
                        bolt(frame,p,self.surf(x,q)[3],.0049,P.nickel)
                for q in (q0+.044,q1-.044):
                    a=self.at(x,q,.071)
                    for e in (-1,1):
                        p=self.at(x+e*.089,q,.023)
                        frame.beam(a,p,.022,.006,A.ca,.002,hint=self.surf(x,q)[3])
        for batch,name in [(frame,'Frame caps & five stringers'),(skin,'Embossed heat shields')]:
            if s<0:
                # The trim surrounds the pressure panel through the entire
                # thickness of the two lower hat sections and the lining.
                import joints
                def notch(x,y,z):
                    a,b,w,h,r=RELIEF
                    W,lo,hi,mid=section(x)
                    t=atan2((z-mid)/(mid-lo),-y/W)
                    return max(abs(x-a)-w/2,abs(t-b)-h/2)-.018
                joints.trim(batch,notch)
            self.finish(batch,name)

    def pivots(self):
        fixed=Batch();moving=Batch()
        s=self.s
        for j,x in enumerate(FRAMES):
            p=self.origin+self.axis*((x-self.origin.x)/self.axis.x)
            w=self.axis
            n=self.surf(x,1)[3]
            v=self.side(x,1)
            # Fixed fork and moving centre knuckle share the trunnion axis.
            fixed.cylinder(p-.089*w,p+.089*w,.0095,A.br,18)
            for e in (-1,1):
                q=p+w*.061*e
                size=.014 if j==3 else .018
                turn(fixed,q,w,[(-.021,size-.002),(-.019,size),(.019,size),(.021,size-.002)],A.ca,22)
                bolt(fixed,p+w*.086*e,w*e,.0107,P.nickel)
                fixed.ring(p+w*.082*e,w,size-.004,.0024,A.an,18)
                t=sill(x)+.043/section(x)[0]
                r=polar(x+.061*w.x*e,t,s,-.005)
                fixed.beam(q,r,.031,.016,A.ca,.003,hint=n)
                fixed.box(r,(.046,.072,.010),A.sh,.004,basis(w,unit(n.cross(w)),n))
                for d in (-1,1):
                    screw(fixed,r+d*v*.019-n*.005,-n,.0063,P.nickel,True)
            turn(moving,p,w,[(-.038,size-.003),(-.037,size),(-.034,size+.001),(.034,size+.001),
                 (.037,size),(.038,size-.003)],P.trim,28)
            for d in (-1,1):
                moving.cylinder(p+w*.0379*d,p+w*.0394*d,size-.002,A.br,22)
            r=polar(x,sill(x)-.049/section(x)[0],s,-.0048)
            moving.beam(p,r,.061,.018,A.ca,.004,hint=n)
            moving.box(r,(.076,.076,.010),A.ca,.004,basis(w,unit(n.cross(w)),n))
            for e in (-1,1):
                for h in (-1,1):screw(moving,r+w*.027*e+v*.025*h-n*.0049,-n,.0053,P.nickel,True)
            # Folded internal shoes on either side of the interruption.
            for b,d in ((moving,-1),(fixed,1)):
                q=self.at(x,1+d*.062,.073)
                b.beam(q,self.at(x,1+d*.126,.048),.068,.011,A.rib,.003,hint=n)
                for k in (-1,1):
                    a=self.at(x+.081*k,1+d*.037,.057)
                    b.beam(a,self.at(x,1+d*.091,.066),.025,.007,A.ca,.002,hint=n)
                    bolt(b,a+n*.004,n,.0067,A.br)
        fixed.finish(self.code+' • Four hinge forks & cross pins',self.c)
        self.finish(moving,'Knuckles & frame shoes')

    def rods(self):
        body=Batch();door=Batch()
        for x,e in ((F,1),(B,-1)):
            front=e>0
            xt=x+e*(.074 if front else .046)
            # Aft mounts lie between the fourth latch and the end catch.
            foot=x+e*(.295 if front else .245)
            a=self.at(xt,.792,.161)
            pick=.140 if front else .111
            p=self.at(foot,pick,.109)
            # Pick-up plates on the front and rear diaphragms.
            q=self.at(x,.792,.161)
            v=self.side(x,.792)
            n=self.surf(x,.792)[3]
            body.box(q,(.019,.098,.130),A.rib,.005,basis(X,v,X.cross(v)))
            for d in (-1,1):
                r=q+v*d*.071
                body.beam(q,r,.033,.014,A.ca,.004,hint=X)
                bolt(body,r+X*.008*e,e*X,.0075)
            clevis(body,a,q+X*e*.007,unit(v*.42+n*.91),.067)
            # The lug is built into a reinforced transverse end strap.
            tang=self.side(foot,pick)
            r=self.at(foot,pick,.032)
            for k in (-1,1):
                door.beam(r+tang*k*.056,self.at(foot+k*.062,pick,.029),.025,.008,A.ca,.002,hint=n)
            door.beam(self.at(foot,pick-.066,.032),self.at(foot,pick+.065,.032),.096,.016,A.rib,.004,
                      hint=self.surf(foot,pick)[3])
            clevis(door,p,r,X,.063)
            turnbuckle(self.c,self.code+(' • Fwd stay' if front else ' • Aft stay'),a,p,self.pivot)
        body.finish(self.code+' • Stay bulkhead clevises',self.c)
        self.finish(door,'Stay straps & ball lugs')

    def equipment(self,drive):
        s=self.s
        inner=Batch();b=Batch()
        for x,e in ((F+.105,1),(B-.104,-1)):
            for t in (sill(x)-.204,-1.363):
                p,u,v,n=fixed_frame(x,t,s)
                R=basis(u,v,n)
                # Recessed paddle, hinge witness pin and indexing stripe.
                for w,h,d,ma in [(.056,.118,-.0013,A.an),(.049,.111,-.0028,P.al),(.041,.102,-.0042,P.gasket)]:
                    b.box(p+n*d,(w,h,.0024),ma,.0011,R,1)
                b.box(p-n*.006,(.032,.084,.004),P.nickel,.0017,R)
                b.box(p-n*.0082-v*.023,(.026,.018,.0014),P.trim,.0006,R)
                b.box(p-n*.0091-v*.023,(.019,.005,.00055),A.yl,rot=R)
                for d in (-1,1):screw(b,p-n*.008+v*.033*d,-n,.0037,P.al)
                # Inner latch body and receiver barrel. The pin terminates
                # inside the panel's bevel when the doors are folded down.
                r=p+n*.053
                inner.box(r,(.084,.111,.046),A.ca,.009,R)
                inner.box(r+n*.024,(.076,.086,.005),A.sh,.002,R)
                inner.cylinder(r-u*.023*e,r-u*.068*e,.014,A.an,16)
                inner.cylinder(r-u*.053*e,r-u*.072*e,.009,A.br,12)
                for d in (-1,1):
                    for k in (-1,1):bolt(inner,r+u*.026*k+v*.033*d+n*.027,n,.0046,P.nickel)
        # 315AL carries four hook mechanisms. 315AR has four keeper pins.
        for j,x in enumerate((F+.315,F+.993,F+1.706,F+2.35)):
            t=-HALF+.043/section(x)[0]
            p,u,v,n=fixed_frame(x,t,s)
            R=basis(u,v,n);across=v*s
            if s<0:
                for w,h,d,m in [(.126,.059,-.0009,P.gasket),(.12,.054,-.0024,P.trim),(.109,.041,-.0043,A.an)]:
                    b.box(p+n*d,(w,h,.0029),m,.0014,R)
                b.box(p-n*.0066,(.087,.031,.005),P.nickel,.0023,R)
                b.box(p-n*.009-u*.029,(.012,.025,.0012),P.red,.0005,R)
                for d in (-1,1):screw(b,p-n*.004+u*.055*d,-n,.0038,P.rivet)
            a=p+n*.065+across*.024
            inner.box(a,(.126,.076,.015),A.ca,.004,R)
            for k in (-1,1):
                for d in (-1,1):
                    bolt(inner,a+k*.054*u+d*.026*across+n*.009,n,.0053,A.br)
            c=a+n*.028-across*.028
            for k in (-1,1):
                inner.box(c+k*.033*u,(.010,.041,.045),A.mg,.003,R)
            inner.cylinder(c-u*.043,c+u*.043,.0088,A.ca,18)
            for k in (-1,1):bolt(inner,c+u*k*.043,k*u,.008)
            if s<0:
                r=c+n*.007+across*.068
                inner.cylinder(r-u*.022,r+u*.022,.015,P.trim,16)
                for k in (-1,1):
                    inner.beam(c+u*.018*k,r+u*.018*k,.019,.008,A.mg,.002,hint=u)
                # The hook throat spans the actual distance to the mirrored
                # starboard roller. Swing it clear before the two leaves part.
                hook=Batch()
                axis=parent(hinge(self.c,f'315AL • Hook {j+1} axis',c,u,drive,DOOR,
                           '.64*(1-cos(pi*max(0,min(1,(u-.05)*10))))'),self.pivot)
                keeper=V((c.x,-c.y,c.z))
                z=unit(u.cross(Y))
                side=z.cross(u)
                hook.cylinder(c-u*.013,c+u*.013,.0126,P.trim,20)
                for k in (-1,1):
                    h=u*.008*k
                    path=[c+h,c+h+z*.017+side*.013,keeper+h+z*.018-side*.021]
                    path.extend(keeper+h+.018*(z*cos(a)+side*sin(a)) for a in np.linspace(0,1.76,11))
                    hook.tube(bends(path,.007,3),.0049,A.ca,10)
                    hook.ring(c+u*.012*k,u,.012,.0019,A.br,16,6)
                hook.beam(c+side*.021+z*.017,keeper-side*.02+z*.018,.017,.007,A.br,.002,hint=z)
                parent(hook.finish(f'315AL • Hook {j+1} and cheeks',self.c),axis)
            else:
                inner.cylinder(c-u*.024,c+u*.024,.011,P.nickel,18)
        shell_mark(b,s,4 if s<0 else 5,66.01,-.993,.108)
        # Heat warning and zone plate on the visible inner face.
        for i,x,q,w in [(12,66.372,.58,.134),(13,67.011,.252,.117)]:
            p,u,v,n=self.surf(x,q)
            # Keep both plates readable from ground level beneath the open leaf.
            direction=-1. if s<0 else 1.
            idplate(inner,i,p+n*.032,u*w*direction,v*w*.5*direction)
        self.finish(b,'Flush pin catches & identifiers')
        self.finish(inner,'Pin housings & '+('four hooks' if s<0 else 'four keepers'))

    def drain(self):
        # Conical drain receiver in a rib bay, corrugated flexible boot
        # and a turned overboard ferrule with a small stand-off baffle.
        b=Batch()
        p,u,v,n=self.surf(66.275,.109)
        turn(b,p,n,[(-.042,.016),(-.036,.016),(-.032,.018),(-.025,.013),(-.006,.013),
             (-.002,.027),(.002,.027),(.037,.024),(.046,.032),(.073,.035)],A.ca,24,False)
        b.ring(p-.041*n,n,.016,.0018,P.nickel,22)
        b.cylinder(p-n*.040,p-n*.039,.0136,P.gasket,22)
        b.box(p-n*.0335-u*.017,(.003,.049,.043),A.ca,.001,basis(u,v,n),1)
        for k in range(6):
            b.ring(p+n*(.073+.009*k),n,.032+k*.0015,.0052,A.an,24,8)
        turn(b,p,n,[(.115,.037),(.123,.045),(.138,.047),(.139,.041),
              (.13,.039),(.12,.032),(.113,.031)],A.seal,26,False)
        b.cylinder(p+n*.067,p+n*.068,.031,A.an,22)
        for k in (-1,1):
            t=p+u*.064*k+n*.026
            b.beam(t,p+n*.044,.021,.005,A.ca,.002,hint=n)
            bolt(b,t+n*.003,n,.0049)
        self.finish(b,'Scupper, drain shoe & bellows')

    def pressure(self,drive):
        # The inset pressure panel has an actual through-hole and its own
        # forward hinge in the left leaf. It returns flush by the end pose.
        s=-1
        x,t,w,h,r=RELIEF
        x0=x-w/2
        a=polar(x0,t,s,-.009)
        axis=unit(polar(x0,t+.17,s)-polar(x0,t-.17,s))
        p=hinge(self.c,'315BL • Forward pivot',a,axis,drive,DOOR,
                '-.57*(1-cos(pi*min(1,max(0,u*10),max(0,(1-u)*5))))')
        parent(p,self.pivot)
        shell=Batch();b=Batch()
        flange_ring(shell,s,RELIEF,[(.013,-.00015,P.rivet),(.004,-.0013,P.trim),(.0,.0,A.an),
                 (.0,.015,A.ca),(.003,.042,A.ca),(.012,.065,A.sh),(.034,.066,A.ca),(.037,.022,None)])
        for dr,d,r0,m in [(.001,.006,.0032,A.grom),(.018,.064,.0037,A.seal),(.037,.032,.006,A.ca)]:
            shell.tube(edge(s,RELIEF,dr,d),r0,m,10,True)
        for k in (-1,1):
            for xx in np.linspace(x0+.049,x+w/2-.049,8):
                pt,u,v,n=fixed_frame(xx,t+k*(h/2+.011),s)
                screw(shell,pt-n*.00067,-n,.0046,P.rivet)
            for t0 in np.linspace(t-h/2+.039,t+h/2-.039,7):
                xx=x+k*(w/2+.015)
                n=fixed_frame(xx,t0,s)[3]
                bolt(shell,polar(xx,t0,s,.065),n,.0048,P.nickel)
        # Recessed centre and rolled frame on the smaller cover.
        flange_ring(b,s,RELIEF,[(-.004,0,P.trim),(-.005,.004,A.an),(-.008,.016,A.ca),
              (-.015,.026,A.ca),(-.033,.026,P.trim),(-.038,.017,A.sh),(-.041,.014,None)])
        b.grid([[polar(x+u*(xx-x),t+u*(tt-t),s,.014) for xx,tt in rim(RELIEF,-.041)]
                for u in (1.,.87,.74,.61,.48,.35,.22,.11,.015)],A.sh,True,rev=True)
        # Fill the cover in the developed chart to follow the local curvature.
        b.grid([[polar(xx,tt,s,.0125) for tt in np.linspace(t-h/2+.039,t+h/2-.039,18)]
                for xx in np.linspace(x0+.038,x+w/2-.038,12)],A.sh,rev=True)
        b.tube(edge(s,RELIEF,-.006,.001),.0025,A.grom,9,True)
        b.tube(edge(s,RELIEF,-.026,.025),.0026,A.seal,9,True)
        shell_mark(b,s,6,67.511,-1.097,.087)
        for d in (-1,1):
            tt=t+d*.129
            c=a+axis*unit(axis).dot(polar(x0,tt,s)-a)
            shell.cylinder(c-axis*.046,c+axis*.046,.0063,A.br,12)
            b.cylinder(c-axis*.023,c+axis*.023,.011,P.trim,18)
            for k in (-1,1):
                q=c+axis*k*.035
                shell.cylinder(q-axis*.011,q+axis*.011,.010,A.ca,16)
                shell.beam(q,polar(x0-.022,tt+k*.033,s,-.002),.016,.005,A.ca,.001,hint=axis)
            b.beam(c,polar(x0+.029,tt,s,-.002),.037,.005,P.al,.002,hint=axis.cross(X))
            p1,u,v,n=fixed_frame(x+w/2-.051,tt,s)
            b.cylinder(p1+n*.007,p1-n*.002,.019,P.ink,20)
            screw(b,p1-n*.002,-n,.013,P.nickel)
            b.cylinder(p1+n*.015,p1+n*.036,.018,A.ca,18)
            b.box(p1+n*.035,(.062,.018,.012),A.br,.003,basis(u,v,n))
            for xx in (x0+.055,x+w/2-.082):
                bolt(b,polar(xx,tt,s,.014),n,.0044)
            b.tube([polar(xx,tt,s,.017) for xx in np.linspace(x0+.049,x+w/2-.054,13)],.0057,A.ca,8)
        self.finish(shell,'315BL • Framed aperture')
        parent(b.finish('315BL • Pressure panel & slotted catches',self.c),p)
        return p

class Inlet:
    def __init__(self,root,drive):
        self.c=collection('APU doors • Air inlet',root)
        x,t,w,h,r=INLET
        x1=x+w/2
        self.origin=polar(x1,t,1,-.011)
        self.axis=unit(polar(x1,t+.16,1)-polar(x1,t-.16,1))
        self.pivot=hinge(self.c,'APU intake • Aft pivot',self.origin,self.axis,drive,INTAKE,'-.28*(1-cos(pi*u))')

    def make(self):
        x,t,w,h,r=INLET
        x0,x1=x-w/2,x+w/2
        b=Batch();f=Batch()
        # Rolled nose, raised rain gutter, flexible seal and taper into
        # the existing FR111–113 inlet housing.
        flange_ring(f,1,INLET,[(.035,-.00008,P.white2),(.029,-.001,P.rivet),(.027,-.001,P.white2),
             (.006,-.0012,P.al),(.001,-.0006,P.trim),(.0,.005,A.grom),(.0,.025,A.ca),
             (.012,.048,A.an),(.014,.092,A.sl),(.006,.168,A.sl),(-.013,.214,A.an),(-.032,.267,None)])
        for a,d,r0,m in [(.035,-.001,.0026,P.trim),(.002,.003,.004,A.an),(.002,.021,.0034,A.seal),
                          (.009,.155,.0055,A.ca),(-.014,.221,.004,A.an)]:
            f.tube(edge(1,INLET,a,d),r0,m,10,True)
        for k in (-1,1):
            for xx in np.linspace(x0+.044,x1-.044,11):
                p,u,v,n=fixed_frame(xx,t+k*(h/2+.019),1)
                screw(f,p-n*.0014,-n,.0046,P.rivet)
            for tt in np.linspace(t-h/2+.054,t+h/2-.054,9):
                p,u,v,n=fixed_frame(x+k*(w/2+.017),tt,1)
                screw(f,p-n*.0014,-n,.0046,P.rivet)
        # The gutter turns gently down at either end. An interrupted lip
        # casts the shadow of the stationary leading edge across the mouth.
        ts=np.linspace(t-h/2-.069,t+h/2+.069,38)
        f.grid([[polar(x0-.069+.079*((tt-t)/(.5*h+.069))**8+dx,tt,1,d)
                 for dx,d in [(-.019,-.0005),(-.008,-.009),(0,-.015),(.005,-.014),
                              (.005,-.006),(.016,-.002),(.016,.0001)]] for tt in ts],
                 lambda i,j:P.al if j in (2,3) else P.white2,s=False)
        for d in (-1,1):
            tt=t+d*(h/2+.062)
            f.grid([[polar(xx,tt+off,1,-.001-.024*height*sin(pi*i/23)**.32)
                     for off,height in [(-.013,0),(-.003,1),(.002,1),(.013,0)]]
                        for i,xx in enumerate(np.linspace(x0-.012,x1-.169,24))],P.white2,s=False)
        # Fine grille on the aft-facing throat. The original upper elbow
        # remains in place behind this liner.
        for tt in np.linspace(t-h/2+.042,t+h/2-.042,18):
            f.tube([polar(xx,tt,1,.265-.008*sin(j*pi/18)) for j,xx in enumerate(np.linspace(x0+.037,x1-.037,19))],.0032,A.ca,7)
        for xx in np.linspace(x0+.046,x1-.046,12):
            f.tube([polar(xx,tt,1,.262) for tt in np.linspace(t-h/2+.038,t+h/2-.038,19)],.0037,A.an,7)
        # Rigid blade follows the original compound curvature and paint.
        flange_ring(b,1,INLET,[(-.005,.00005,P.trim),(-.006,.006,A.ca),(-.014,.017,P.al),
                              (-.022,.025,A.ca),(-.039,.026,A.sh),(-.042,.016,None)])
        b.grid([[polar(x+a*(xx-x),t+a*(tt-t),1,.016) for xx,tt in rim(INLET,-.042)]
                  for a in np.linspace(.006,1.,19)],A.ca,True,rev=True)
        b.tube(edge(1,INLET,-.033,.026),.0035,A.grom,9,True)
        for k in (-1,0,1):
            tt=t+.142*k
            b.tube([polar(xx,tt,1,.018) for xx in np.linspace(x0+.039,x1-.041,16)],.008,A.ca,9)
            for xx in np.linspace(x0+.06,x1-.06,7):
                n=fixed_frame(xx,tt,1)[3]
                bolt(b,polar(xx,tt,1,.026),n,.0044,P.nickel)
        for k in (-1,1):
            tt=t+.152*k
            v=self.axis
            c=self.origin+v*v.dot(polar(x1,tt,1)-self.origin)
            f.cylinder(c-v*.056,c+v*.056,.008,A.br,14)
            b.cylinder(c-v*.028,c+v*.028,.014,P.trim,22)
            end=polar(x1-.048,tt,1,-.003)
            b.beam(c,end,.046,.007,A.ca,.002,hint=v.cross(X))
            for d in (-1,1):
                q=c+v*(.042*d)
                f.cylinder(q-.012*v,q+.012*v,.012,A.ca,18)
                f.beam(q,polar(x1+.031,tt+d*.029,1,-.001),.02,.007,A.ca,.002,hint=v.cross(X))
                bolt(f,c+v*.057*d,v*d,.0061)
        shell_mark(b,1,10,65.907,1.036,.143)
        # Motor sleeve and ram have independent ball joints at each end.
        rod_t=t-.142
        a=polar(x1-.199,rod_t,1,.173)
        p=polar(x0+.165,rod_t,1,.055)
        v=self.axis
        shoe=polar(x1-.199,rod_t,1,.221)
        f.beam(shoe,polar(x1-.199,t-h/2+.011,1,.207),.071,.029,A.ca,.006,hint=X)
        clevis(f,a,shoe,v,.059)
        clevis(b,p,polar(x0+.165,rod_t,1,.019),v,.061)
        turnbuckle(self.c,'APU intake • Electric ram',a,p,self.pivot,1)
        f.finish('APU intake • Gutter, fence, throat & grille',self.c)
        parent(b.finish('APU intake • Flap lining & lug',self.c),self.pivot)

def hardware(root,source,doors,inlet,relief):
    fixed={}
    def sheet(key,tag):
        return Cut(source[key],root,'APU doors • '+tag)
    for s,where in ((-1,'Port'),(1,'Starboard')):
        door=doors[s]
        label=door.code
        # The source mapping retains original identifiers even if a previous
        # assembly has already opened an aperture elsewhere on this surface.
        skin=where+' • Cut skin'
        m=sheet(skin,where+' cut skin')
        fixed[skin]=panels(m,s,door,label,True,relief,inlet)
        seams='Air data probes • bonding strips • access panels'+('.001' if s>0 else '')
        m=sheet(seams,where+' probes, strips & panels')
        fixed[seams]=panels(m,s,door,label,flap=inlet)
        key=where+' • Tail cone and APU shroud rivets'
        m=sheet(key,where+' aft fasteners')
        # Preserve every flush head as a unit, including its painted bevel.
        f=m.parts[0][0]
        groups=np.arange(len(m.v))
        for _ in range(12):
            owner=groups[f].min(1)
            if np.all(owner[:,None]==groups[f]):break
            for v in f.T:np.minimum.at(groups,v,owner)
            groups=groups[groups]
        assert np.all(groups[f]==groups[f[:,:1]])
        g=groups[f[:,0]]
        x,y,z=m.v[g].T
        j=m.choose(0,(x>F)&(x<B)&(z<head(x)))
        m.finish(j,door.c,label+' • Painted fasteners',door.pivot)
        if s>0:
            f=m.parts[0][0]
            where_in=groups[f[:,0]]
            j=m.choose(0,np.minimum.reduce(box_fields(m,INLET,1))[where_in]>=0)
            m.finish(j,inlet.c,'APU intake • Painted fasteners',inlet.pivot)
        fixed[key]=m.finish()
        for suffix,tag in [('Cone ribs, hinge rails & door reinforcement','Upper frames'),
                           ('Fire-resistant lining & access leaves','Upper lining')]:
            key=where+' • '+suffix
            m=sheet(key,where+' '+tag)
            margin=.033 if tag=='Upper frames' else -.016
            x,y,z=m.v.T
            m.partition(0,[x-F+margin,B+margin-x,head(x)+.068-z])
            fixed[key]=m.finish()
        key=where+' • Flush APU access lines, latches & stencils'
        m=sheet(key,where+' fixed panel marks')
        x,y,z=m.centre()
        m.choose(0,(x>F-.016)&(x<B+.017)|(z>8.36))
        fixed[key]=m.finish()
    # The tailcone hairline rings share one object with the nozzle and rear
    # position light. Split the rings where they cross either aperture.
    key='Tailcone • APU tailpipe and position light'
    m=sheet(key,'Tailcone, exhaust & position light')
    j=m.partition(0,gate(m.v))
    for s,door in doors.items():
        a=m.partition(j,gate(m.v,s,GAP))
        m.finish(a,door.c,door.code+' • Cone joints',door.pivot)
    ring=m.partition(0,box_fields(m,INLET,1))
    little=m.partition(ring,box_fields(m,INLET,1,.005))
    m.finish(little,inlet.c,'APU intake • Cone joint',inlet.pivot)
    fixed[key]=m.finish()

    # Open the blind top and elbow mouth as complete polygons. A triangle
    # centroid test would leave wedges from the curved housing end caps.
    key='FR111–115 • Starboard air inlet, actuator & transition duct'
    m=sheet(key,'Intake shell and transition')
    caps=[p.index for p in source[key].data.polygons
          if p.loop_total>24 and p.center.x<66.15 and p.center.z>9.02]
    assert len(caps)==2
    ids=read(source[key].data.loop_triangles,'polygon_index',np.int32,1)
    m.choose(0,np.isin(ids,caps))
    fixed[key]=m.finish()
    return fixed


def task_lights(c):
    # Small fixtures and their matching area sources are part of the bay.
    b=Batch()
    lamp=mat('APU doors • Quartz lens','fff0cd',.30,.09,emit=5)
    panel=mat('APU doors • Diode lens','e6f4ff',.24,.04,emit=3)
    p,u,v,n=fixed_frame(66.941,-.197,1)
    c0=p+n*.112
    R=basis(u,v,n)
    for e in (-1,1):
        a=c0+u*.098*e
        b.beam(a,a-n*.070,.028,.027,A.rib,.004,hint=u)
        bolt(b,a+n*.024,n,.0076)
    b.box(c0,(.237,.121,.046),A.an,.014,R)
    b.box(c0+n*.021,(.178,.097,.016),A.ca,.007,R)
    b.box(c0+n*.029,(.162,.078,.016),lamp,.007,R)
    for dx in np.linspace(-.073,.073,7):
        a=c0+u*dx+n*.027
        b.tube([a+v*y+n*d for y,d in ((-.049,0),(-.040,.018),(.040,.018),(.049,0))],.0024,A.ca,7)
    a=c0+u*.102
    b.tube(bends([a,a+u*.068,a+u*.112+v*.035,a+u*.158+v*.138,a+u*.256+v*.149],.039),.009,A.grom,9)
    area('APU doors • Compartment lamp',c0+n*.052,(66.66,-.16,7.81),.222,34,c,(1.,.876,.69),.105)
    # Soft return from the forward reflective firewall for the inspection view.
    area('APU doors • Reflected fill',(65.672,-.32,6.897),(66.821,-.04,7.77),
         .435,18,c,(.83,.919,1.),.317)
    x,t=65.943,1.249
    p=polar(x,t,1,.143)
    u=unit(polar(x+.01,t,1,.143)-p)
    w=unit(polar(x,t,1,.148)-p)
    d=u.cross(w)
    b.box(p,(.146,.035,.038),A.an,.008,basis(u,w,d))
    b.box(p+d*.019,(.129,.018,.007),panel,.003,basis(u,w,d))
    for k in (-1,1):bolt(b,p+d*.019+u*(.066*k),d,.0046,P.nickel)
    area('APU intake • LED',p+d*.026,polar(65.627,1.013,1,.175),.122,1.45,c,(.79,.895,1),.018)
    b.finish('APU doors • Work lights & protective cage',c)


def build(scene,root,source,drive):
    if not hasattr(P,'al'):paint()
    palette()
    fixed=collection('APU doors • Recut shells and access lines',root)
    doors={s:Door(root,s,drive) for s in (-1,1)}
    inlet=Inlet(root,drive)
    relief=doors[-1].pressure(drive)
    replacements=hardware(fixed,source,doors,inlet,relief)
    for door in doors.values():
        door.structure()
        door.pivots()
        door.rods()
        door.equipment(drive)
    doors[1].drain()
    inlet.make()
    task_lights(fixed)
    return replacements
