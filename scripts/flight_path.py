"""Path of the formation cameras, expressed in the airframe datum.

Each camera travels along an arc. Screen direction is kept independent of
the changes in wing slope. Only the shot, pitch and bank are choreographed.
No change is made to the underlying model or its master timeline.
"""
from pathlib import Path
import math
import numpy as np

# First frame, reference lens, change in azimuth, change of elevation,
# start & end distances, final framing offset, change in roll.
CUTS=(
 (1,1,18.,2.8,1.10,.963,(0,0,.93),-4.3),
 (81,2,9.,1.24,1.10,.878,(-.54,-1,.21),1.02),
 (119,3,13.,-4.2,1.065,.932,(.55,0,.86),-2.95),
 (158,4,-16.,4.2,1.10,.956,(-1.,-.51,.74),3.7),
 (224,5,14.,6.,1.052,.851,(-.09,.22,.59),-.91),
 (272,7,-17.,3.,1.056,.842,(1.27,-1.47,.36),-3.46),
 (344,9,0.,0.,1.,1.,(5.2,-1.02,.16),2.71),
 (416,13,16.,8.,.862,1.037,(0,0,.3),4.21),
 (489,14,20.,-3.,.918,1.09,(0,0,1.15),-4.22))
LENGTH=576

def ranges():
    for i,cut in enumerate(CUTS):
        yield cut[0],(CUTS[i+1][0]if i+1<len(CUTS)else LENGTH+1),cut

def view(cut,t,source):
    from mathutils import Quaternion,Vector as V
    _,num,yaw,elev,r0,r1,delta,bank=cut
    _,label,eye,target,lens,roll,ev=source[num-1]
    eye=V(eye);target=V(target)
    h=t-.5
    arm=eye-target
    # Fixed-speed tracking platform with slight fore-aft easing.
    u=t+.022*math.sin(math.tau*(.5-t))
    around=Quaternion((0,0,1),math.radians(yaw*h))
    pitch=Quaternion(arm.cross(V((0,0,1))).normalized(),math.radians(elev*h))
    target+=V(delta)*h
    neweye=target+(around@pitch@arm)*(r0+(r1-r0)*u)
    if num==9:
        # Keep the camera just outside the upper-deck skin as it tracks
        # along the windows. The approach arc would pass through a frame.
        neweye=eye+V((3.21*h,-.23+.14*h,.18*h))
    q=(target-neweye).to_track_quat('-Z','Y')@Quaternion((0,0,1),roll+math.radians(bank*h))
    return neweye,q,lens,ev

def frames():
    return [f for lo,hi,c in ranges()for f in (lo,(lo+hi)//2,hi-1)]

def hull(s):
    # The envelope includes short-lived extremes, so the lens does not
    # breathe with a wheel, a blade or an aileron.
    pts=[(0.,0.,5.46),(72.73,0.,10.4),(65.9,0.,24.1)]
    for f in (1,43,162,315,LENGTH):
        s.frame_set(f)
        for o in s.objects:
            if o.type!='MESH' or o.hide_render:continue
            if 'Engine source'in o and o.get('Spool'):continue
            if not (o.get('Bent from') or o.get('Engine source') or o.get('Flight gear')
                or o.get('Lift source') or any(t in o.name.lower()for t in
                ('cut skin','rudder','crane','fin •','tail','elevator','tip','radome'))):continue
            m=np.array(o.matrix_world)
            pts.extend(np.array(o.bound_box)@m[:3,:3].T+m[:3,3])
    return np.array(pts)

def path(cut,lo,hi,source,points):
    values=[];optic=[]
    for f in range(lo-1,hi+1):
        p,q,lens,ev=view(cut,(f-lo)/(hi-lo-1),source)
        if lens:
            optic.append([lens,0.,0.])
        else:
            local=(points-np.asarray(p))@np.asarray(q.to_matrix())
            assert local[:,2].max()<-1.
            slope=local[:,:2]/(-local[:,2:])
            l=slope.min(0);h=slope.max(0)
            zoom=.867/max(h[0]-l[0],(h[1]-l[1])/.575)
            optic.append([36*zoom,(l[0]+h[0])*.5*zoom,(l[1]+h[1])*.5*zoom])
        values.append([f,p,q,ev])
    raw=np.array(optic)
    # Smooth any change of the active silhouette constraint while retaining
    # a five percent safety margin on all four sides.
    size=8.
    idx=np.arange(len(optic))
    weights=np.exp(-.5*((idx[:,None]-idx[None])/size)**2)
    result=weights@raw/weights.sum(1,keepdims=True)
    for (f,p,q,ev),(lens,sx,sy)in zip(values,result):
        yield f,p,q,float(lens),float(sx),float(sy),ev
