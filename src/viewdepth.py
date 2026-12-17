"""Allocate depth precision where the aircraft is, including the ground plane.
Close lenses, moving eyes and orthographic plates retain their original range.
"""
from mathutils import Vector
from math import *
from collections import Counter
import bpy

# Deck separation, engine benches, travelling gear and full-width exploded
# drawings have different envelopes. Use broad bounds for the auxiliary sets.
def envelope(k):
    if k==45:return (-45,-86,-45),(119,86,66)
    if k in (4,20):return (-30,-80,-30),(120,80,54)
    if k in (37,38,39,40):return (-4,-6,-5),(11,6,6)
    return (-5.25,-41.50,-1.72),(74,41.50,25.32)

def near(cam,s,k):
    lo,hi=envelope(k)
    eye=cam.matrix_world.translation
    f=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    # Distance along the optical axis to the nearest supporting plane.
    d=sum(((a if q>0 else b)-p)*q for a,b,q,p in zip(lo,hi,f,eye))
    if d<.12:return .018
    # In a parked perspective the apron can be closer than the aircraft.
    if k in {1,19,22,23,28,29,33,42,46,48} and eye.z>.01:
        drop=max(-((cam.matrix_world.to_quaternion()@q).z)/abs(q.z)for q in cam.data.view_frame(scene=s))
        if drop>.0001:d=min(d,(eye.z-.007)/drop)
    return min(87.,max(.018,d*.62))

def configure(sc):
    candidates={}
    for k,s in sc.items():
        for cam in s.objects:
            if cam.type!='CAMERA' or cam.data.type!='PERSP':continue
            val=.018 if cam.parent or cam.animation_data or cam.constraints else near(cam,s,k)
            candidates.setdefault(cam.data,[]).append(val)
    changed=Counter()
    for lens,safe in candidates.items():
        if min(safe)>lens.clip_start+.001:
            lens.clip_start=min(safe)
            changed[round(log10(min(safe)))]+=1
    print('Depth precision',sum(changed.values()),'cameras, distribution',dict(changed),
          'primary near plane',round(sc[1].camera.data.clip_start,3),flush=True)
