"""Visual joint paths for the parked model, in aircraft axes and radians.
The stations and end reaches reference the public airport planning drawings.
Travel between them is an illustration, not service or engineering data.
"""
from math import atan2,pi,sin,cos
from section import half,at_z
from outlines import door,CARGO

def leaf(key):
    # Every channel has its own travel interval through the opening cycle.
    if not key.startswith('C'):
        s=-1 if key[2]=='L' else 1
        x,z,w,h=door(key[0],int(key[1])-1)
        k=key[0]=='U'
        front=x<10;rear=x>50
        dx=-1.265 if not front else -1.23
        dy=s*(.785 if k else .694 if rear else .673 if not front else .499)
        dz=.08 if k else .05
        yaw=(.048 if front else -.035 if rear else 0)*s
        return dict(pivot=tuple(at_z(x,z,s)),axis=2,travel=[(dx,.43,1.),(dy,0,.49),(dz,.338,.571),(yaw,.46,1.)])
    k=int(key[1])-1
    x,lo,w,h=CARGO[k]
    z=lo+h
    y=half(x,z)
    if k==2:
        # The small baggage hatch tilts inwards and is raised under the ceiling.
        return dict(pivot=(x,y-.049,z),axis=0,travel=[(0,0,1),(-.107,0,.275),(.788,0,1.),(-.585,.699,1.)])
    y0=half(x,lo)
    reach=(6.34,6.42)[k]
    alpha=atan2(y-y0,h)+pi/2+.055
    dy=reach-y-(y0-y)*cos(alpha)-h*sin(alpha)
    dz=.122-(y0-y)*sin(alpha)+h*cos(alpha)
    return dict(pivot=(x,y,z),axis=0,travel=[(0,0,1),(dy,0,.26),(dz,.24,1.),(alpha,.19,1.)])

def sample(joint,t):
    return [d*min(1.,max(0.,(t-a)/(b-a))) for d,a,b in joint['travel']]

def transform(key,t):
    from mathutils import Matrix,Vector
    spec=leaf(key)
    p=Vector(spec['pivot'])
    x,y,z,r=sample(spec,t)
    return Matrix.Translation(p+Vector((x,y,z)))@Matrix.Rotation(r,4,'XYZ'[spec['axis']])@Matrix.Translation(-p)
