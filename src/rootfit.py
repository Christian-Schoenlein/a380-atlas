"""Detailed inboard flap fitting for the combined departure study.

The individual high-lift exhibit has no open wing-wheel passage. On the
combined aircraft the upper skin over the trunnion must stay with the
wing. Carry the original trimmed nose on a stationary, ribbed shelf and
re-loft the moving surfaces from the aft end of that shelf. The underside
linkage is rebuilt at each of the original motion stations.
"""
import math
import bpy,bmesh,numpy as np
from mathutils import Vector as V,Matrix
from studio import Batch,P
from foils import wing,chord,foil
from section import trans,mix
from wings import trailing
from lift_cycle import contours

SHELF=34.274
START=SHELF+.014
LO=4.29
HI=12.41

def fixed(original,group):
    # Work in the same aircraft frame as the retractable gear. Preserve the
    # already machined lower skin, the roof of the channel and the wheel lips.
    xform=original.matrix_world.copy()
    mesh=original.data.copy()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.transform(xform)
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
         plane_co=(SHELF,0,0),plane_no=(1,0,0),dist=.000001,clear_outer=True)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    side='L' if original['Panel name'].startswith('Port')else 'R'
    sign=-1. if side=='L' else 1.
    ledge=bpy.data.objects.new('Flight • '+side+' • Wing wheel pocket crown',mesh)
    group.objects.link(ledge)
    ledge.matrix_world=Matrix.Identity(4)
    ledge['Lift source']=original['Panel name']+' / fixed crown'
    # Close off the cut on the exposed inboard cove, with a folded return,
    # stringer lands, a torque tube and riveted vertical stiffeners.
    a,b=7.,8.
    for _ in range(24):
        y=(a+b)*.5
        le,c=chord(y)
        if le+trailing(y)*c+.0055<SHELF:a=y
        else:b=y
    end=a-.012
    batch=Batch()
    def point(y,v,d=0.):
        return V((SHELF+d,sign*y,mix(wing(SHELF,y),wing(SHELF,y,True),v)))
    stations=np.linspace(LO+.01,end,64)
    batch.grid([[point(y,h,d)for h,d in ((.002,-.009),(.007,0.),(.027,.001),
        (.965,.001),(.994,0.),(1.,-.009))]for y in stations],P.stringer,rev=sign<0)
    for h in (.113,.904):
        batch.tube([point(y,h,.003)for y in stations],.0042,P.al,9)
    for y in np.linspace(LO+.039,end-.027,15):
        batch.beam(point(y,.032,.003),point(y,.959,.003),.011,.005,P.trim,hint=(0,1,0))
        for h in (.086,.257,.493,.731,.938):
            batch.ball(point(y,h,.006),(.0024,.0042,.0042),P.rivet,8,4)
    back=batch.finish('Flight • '+side+' • Wing wheel cove web',group)
    back['Lift source']=original['Panel name']+' / aft closeout'
    return ledge,back

def smoothmax(d):
    # Round off the end of the shelf, matching slopes at the outboard end.
    if d<=-.093:return 0.
    if d>=.093:return d
    return (d+.093)**2/(4*.093)

def profile(t):
    from deployed import flap as full
    old=contours(t)[3]
    def flap(y,u,v):
        x,z=old(y,u,v)
        if y>7.93:return x,z
        a,c=chord(y);r=trailing(y)
        at=a+c*r+.0055
        diff=smoothmax(START-at)
        # Keep a generous radius on the return behind the wheel recess even
        # while the full-length outboard flap extends on its normal track.
        dx=mix(diff,smoothmax(34.575-full(y,0,.473)[0]),t)
        x+=(1-u)*dx
        if diff>0:
            baseline=mix(at,a+c,u)
            q=.473+(v-.473)*trans(0,.039,u)
            def z0(x):
                return mix(wing(x,y),wing(x,y,True),q)
            z+=(1-t)*(z0(baseline+diff*(1-u))-z0(baseline))
        return x,z
    return flap

def root_travel(point,t):
    # The Airbus aft elevation (AC 2-3-0, sheet 5) shows a gap between the
    # body fairing and the inner end of the fully extended flap. Allow for
    # the extra lateral travel of the model's cam-mounted gear doors.
    x,y,z=point
    turn=trans(.035,.548,t)*trans(34.59,36.726,x)*trans(7.096,LO,abs(y))
    return V((x,y+math.copysign(1.039*turn,y),z))

def panel(t,s):
    from deployed import cover,at,detail
    flap=profile(t)
    sample=flap
    b=cover(Batch(),sample,s,LO+.009,HI-.009,lambda i,j:P.al if j<6 else P.wing3,P.wing)
    detail(b,sample,s,LO+.016,HI-.016,[.102,.818])
    for y in np.linspace(LO+.096,HI-.096,2+round((HI-LO)/1.31)):
        b.tube([at(sample,y,s,u,1,.002)for u in np.linspace(.016,.984,29)],.0037,P.seam,6)
        for u in [.108,.806,.883]:
            b.ball(at(sample,y,s,u,1,.001),(.008,.008,.003),P.al,8,4)
    # Behind the wing passage the leaf twists outward as the aft lower
    # edge approaches the arc of the body-gear doors. Carry the paint too.
    for i,pt in enumerate(b.v):
        if abs(pt[1])<7.096:b.v[i]=root_travel(pt,t)
    return b

def support(t,s):
    from deployed import pin,ram,at
    b=Batch();y=5.015
    front=V((34.411,s*y,wing(34.411,y)-.037))
    aft=root_travel(at(profile(t),y,s,.391,.183),t)
    ankle=V((34.723+.376*t,mix(s*y,aft.y,.34),2.526-.28*t))
    tab=V((34.405,s*y,3.575))
    for sign in (-1,1):
        q=V((0,.112*sign,0))
        for a,z,mat in [(front,ankle,P.trim),(ankle,aft,P.al),(front,tab,P.trim)]:
            b.beam(a+q,z+q,.058,.109,mat,.011,hint=(0,1,0))
        for p in (front,ankle,aft,tab):pin(b,p+q,.088,.061)
    b.cylinder(tab-V((0,.183,0)),tab+V((0,.183,0)),.048,P.satin,24)
    ram(b,tab,ankle,.773)
    return b

def replacement(original,dest):
    """Use exactly matching topology for every key of the rebuilt component."""
    label=original.name
    s=-1 if label.startswith('L')else 1
    make=panel if 'Inner flap extended'in label else support
    base=make(1.,s)
    ob=base.finish('Flight • '+label,dest)
    ob['Lift source']=label
    for field in ('High lift device','Span stations'):
        if field in original:ob[field]=original[field]
    ob.shape_key_add(name='Extended',from_mix=False)
    for j in range(6):
        b=make(max(.0005,j/6),s)
        assert len(b.v)==len(base.v)and b.f==base.f,(label,j,len(b.v),len(base.v))
        key=ob.shape_key_add(name='Travel %02d   /   06'%j,from_mix=False)
        key.data.foreach_set('co',np.asarray(b.v,dtype='f').ravel())
    return ob
