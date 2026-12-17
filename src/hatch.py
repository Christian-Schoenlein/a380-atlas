"""The small starboard bulk door follows the steep upsweep behind the last hold."""
from studio import *
from outlines import CARGO,hatch_height,angle
from skin import lpos,lining
from section import half

x0,floor,width,rise=CARGO[2]

def shell(x,t,d):
    z=floor+t*rise+hatch_height(x)
    return Vector(lpos(x,angle(x,z),1,d))

def gear(col,H):
    # All parts follow the inner skin to keep the bundle on the moving leaf.
    b=Batch()
    for x in np.linspace(x0-.429,x0+.429,5):
        stations=np.linspace(.074,.924,26)
        rows=[]
        for t in stations:
            rows.append([shell(x+dx,t,d) for dx,d in [(-.019,.15),(.019,.15),(.019,.165),(.008,.165),(.008,.184),(-.008,.184),(-.008,.165),(-.019,.165)]])
        b.grid(rows,P.al,True,s=False,rev=False,cap=True)
        for t in [.14,.27,.39,.66,.77,.89]:
            p=shell(x,t,.184);q=shell(x,t,.191)
            b.cylinder(p,q,.0054,P.trim,8)
    for t in (.102,.88):
        b.tube([shell(x,t,.179) for x in np.linspace(x0-.471,x0+.471,41)],.014,P.nickel,10)
    for off in (-.406,.406):
        x=x0+off
        q=shell(x,.881,.178)
        b.box(q,(.101,.054,.052),H.ash,.008)
        b.cylinder(q-Vector((.064,0,0)),q+Vector((.064,0,0)),.019,P.satin,12)
        a=shell(x,.213,.165)
        b.box(a,(.087,.041,.039),P.trim,.006)
        b.cylinder(a-Vector((.064,0,0)),a+Vector((.064,0,0)),.014,H.copper,12)
        a=shell(x,.366,.166);q=shell(x,.663,.166)
        b.tube([a,a+Vector((0,-.044,.051)),q+Vector((0,-.044,.051)),q],.012,P.trim,10)
    a=shell(x0,.484,.194)
    b.cylinder(a-Vector((0,-.026,.026)),a+Vector((0,-.021,.021)),.051,P.trim,20)
    b.cylinder(a+Vector((0,-.02,.02)),a+Vector((0,-.026,.026)),.042,P.al,20)
    b.beam(a+Vector((-.131,-.036,.036)),a+Vector((.02,-.036,.036)),.023,.021,P.red,.006)
    ob=b.finish('BULK • inner cargo door fittings',col)
    ob['leaf_id']='C3'

def returns(wall,col,H,profile,zlev,edge):
    """Precisely trim the vinyl side panel and replace the edges with folded returns."""
    import bmesh
    bm=bmesh.new();bm.from_mesh(wall.data)
    k=width*.5+.054
    for d in (-1,1):
        geom=bm.verts[:]+bm.edges[:]+bm.faces[:]
        bmesh.ops.bisect_plane(bm,geom=geom,plane_co=(x0+d*k,0,0),plane_no=(d,0,0),dist=1.e-6)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if abs(f.calc_center_median().x-x0)<k-.00001],context='FACES')
    bm.to_mesh(wall.data);bm.free();wall.data.update()
    b=Batch()
    def inside(x,h):
        lo,hi=-pi*.5,0.
        for j in range(25):
            mid=(lo+hi)*.5
            if lining(x,mid,1)[2]<h:lo=mid
            else:hi=mid
        return lining(x,hi,1)[1]
    def sill(x,f):
        a=Vector((x,edge(3,x)-.002,zlev(3,x)))
        q=shell(x,.0,.182)+Vector((0,-.041,-.005))
        return a.lerp(q,f)
    xx=np.linspace(x0-k,x0+k,57)
    for sign in (-1,1):
        x=x0+k*sign
        side=[Vector(q) for q in profile(3,x,1)]
        def v(t):
            i=min(3,int(t))
            return side[i].lerp(side[i+1],t-i)
        def ret(t):
            q=v(t)
            q.y=inside(x,q.z)-(.146 if 3.63<q.z<4.255 else .086)
            return q
        ns=[*np.linspace(0,4,43)]
        b.grid([[v(t),ret(t)] for t in ns],P.wall,s=False,rev=sign<0)
        b.tube([v(t) for t in ns],.012,P.al,8)
        b.tube([ret(t) for t in ns],.018,P.trim,8)
        for y in (.644,.956,1.42,1.84,2.4,2.92,3.575):
            p=v(y).lerp(ret(y),.612)
            b.cylinder(p,p+Vector((-.006*sign,0,0)),.008,P.trim,8)
        for t in [1.73,2.26,2.89]:
            p=ret(t)
            b.box(p,(.042,.058,.084),H.ash,.005)
            b.cylinder(p-Vector((.038,0,0)),p+Vector((.038,0,0)),.018,P.nickel,12)
    b.grid([[sill(x,0),sill(x,1)] for x in xx],P.sill)
    b.tube([sill(x,.91) for x in xx],.009,H.ash,10)
    b.tube([sill(x,.07) for x in xx],.009,P.nickel,10)
    for x in np.linspace(x0-k+.047,x0+k-.047,22):
        b.cylinder(sill(x,.15)+Vector((0,0,.002)),sill(x,.82)+Vector((0,0,.002)),.003,P.trim,7)
    # Accommodate the door folded inside the sloping roof.
    b.grid([[(x,profile(3,x,1)[-1][1],4.936),(x,half(x,4.935)-.249,4.936)] for x in xx],H.resin)
    def wallpoint(x,h):
        return Vector((x,inside(x,h)-.068,h))
    b.grid([[wallpoint(x0+t,h+hatch_height(x0+t)) for h in np.linspace(4.083,4.835,15)] for t in np.linspace(-k,k,36)],H.resin)
    for h in [4.101,4.568,4.799]:
        b.tube([wallpoint(x,h+hatch_height(x)) for x in xx],.0145,P.al,9)
    b.finish('BULK • threshold & hatch returns',col)

def marker():
    # Nominal line about which the door folds toward the ceiling.
    return shell(x0,1.,.049)

def pivots(off,mat):
    xx=x0+off
    a=shell(xx,1.,.207)+Vector((0,-.021,.243))
    q=mat@shell(xx,.881,.178)
    f=mat@shell(xx,.213,.165)
    b=a+Vector((0,-.052,.279))
    return a,b,q,f

def linkage(b,mat):
    u=Vector((.039,0,0))
    for off in (-.406,.406):
        a,b0,q,f=pivots(off,mat)
        b.beam(a,b0,.048,.036,P.trim,.005,hint=(1,0,0))
        b.beam(b0,q,.041,.046,P.al,.007,hint=(1,0,0))
        b.cylinder(a,a.lerp(f,.614),.018,P.trim,14)
        b.cylinder(a.lerp(f,.59),f,.012,P.nickel,14)
        for t in (.056,.577):b.ring(a.lerp(f,t),f-a,.018,.0028,P.al,13,6)
        for p in (a,b0,q,f):
            b.cylinder(p-u,p+u,.026,P.trim,16)
            for s in (-1,1):
                b.cylinder(p+s*u,p+s*1.082*u,.021,P.nickel,18)
                b.cylinder(p+s*1.082*u,p+s*1.16*u,.013,P.al,6)
