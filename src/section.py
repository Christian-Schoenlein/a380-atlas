"""A380-800 loft. +X aft from nose, +Y starboard, +Z above pavement. Metres."""
from math import sin,cos,pi,sqrt,acos,atan2,exp,asin
from functools import lru_cache
from bisect import bisect_right

def clamp(x,a=0,b=1):return a if x<a else b if x>b else x
def mix(a,b,t):return a+(b-a)*t
def trans(a,b,x):
    t=clamp((x-a)/(b-a))
    return t*t*(3-2*t)

class Spline:
    """Shape-preserving cubic Hermite interpolation on a non-uniform knot vector."""
    def __init__(self,x,y):
        self.x=x;self.y=y
        h=[b-a for a,b in zip(x,x[1:])]
        d=[(b-a)/delta for a,b,delta in zip(y,y[1:],h)]
        m=[d[0]]
        for k in range(1,len(x)-1):
            a,b=d[k-1],d[k]
            if a*b<=0:m.append(0)
            else:
                u,v=2*h[k]+h[k-1],h[k]+2*h[k-1]
                m.append((u+v)/(u/a+v/b))
        m.append(d[-1])
        self.coeff=[(u,a*dt,3*(v-u)-(2*a+b)*dt,2*(u-v)+(a+b)*dt)
                    for u,v,dt,a,b in zip(y,y[1:],h,m,m[1:])]
    def __call__(self,t):
        x=self.x
        if t<=x[0]:return self.y[0]
        if t>=x[-1]:return self.y[-1]
        i=bisect_right(x,t)-1
        u=(t-x[i])/(x[i+1]-x[i]); a,b,c,d=self.coeff[i]
        return a+u*(b+u*(c+u*d))

# X, half breadth, keel, crown, widest waterline. The separate belly canoe
# begins near X18 and isn't part of the passenger pressure shell.
HULL=[
(.06,.34192,4.44325,5.12559,4.78442),(.10,.4364,4.3493,5.2259,4.785),
(.15,.5285,4.2587,5.3335,4.785),(.2,.6052,4.1837,5.429,4.785),
(.50,.9322,3.8675,5.8755,4.79),(.8,1.173,3.648,6.206,4.798),
(1.15,1.3924,3.4528,6.512,4.814),(1.35,1.4998,3.3613,6.651,4.82),
(1.6,1.634,3.2626,6.794,4.83),(1.82,1.7432,3.188,6.895,4.841),
(1.92,1.7893,3.157,6.992,4.85),(2.2,1.91,3.08,7.272,4.873),
(2.4,1.99,3.032,7.47,4.893),(2.65,2.084,2.979,7.709,4.92),
(3,2.2038,2.9145,8.0191,4.964),(3.5,2.3556,2.836,8.407,5.03),
(4,2.4895,2.7674,8.743,5.122),(4.5,2.606,2.7078,9.033,5.254),
(5,2.718,2.658,9.283,5.395),(5.5,2.816,2.615,9.497,5.52),
(6,2.909,2.579,9.68,5.645),(7,3.074,2.5214,9.975,5.86),
(8,3.21,2.4793,10.2015,6.042),(9,3.323,2.449,10.3813,6.188),
(10,3.414,2.428,10.525,6.305),(11,3.484,2.414,10.638,6.396),
(12,3.532,2.405,10.7212,6.46),(13,3.56,2.4,10.7766,6.496),
(13.925,3.57,2.3991,10.803,6.51),(14.56,3.57,2.3991,10.8091,6.51),
(43.2,3.57,2.3991,10.8091,6.51),(45,3.57,2.401,10.8091,6.51),
(46.5,3.57,2.423,10.8091,6.515),(48.574,3.57,2.596,10.8091,6.55),
(49.85,3.564,2.799,10.8091,6.62),(51,3.536,2.991,10.783,6.728),
(52,3.473,3.166,10.759,6.83),(53,3.383,3.346,10.737,6.93),
(54,3.274,3.536,10.686,7.014),(55,3.154,3.737,10.594,7.093),
(56,3.018,3.946,10.488,7.168),(57,2.797,4.162,10.373,7.25),
(58,2.547,4.379,10.253,7.327),(59,2.284,4.595,10.134,7.398),
(60,2.102,4.812,10.015,7.458),(61,1.958,5.036,9.9,7.528),
(62,1.852,5.271,9.854,7.623),(63,1.787,5.505,9.775,7.703),
(64,1.735,5.74,9.689,7.768),(65,1.559,5.992,9.598,7.823),
(66,1.355,6.284,9.493,7.89),(67,1.133,6.576,9.382,7.974),
(68,.923,6.871,9.271,8.055),(69,.717,7.166,9.195,8.17),
(69.7,.58,7.373,9.186,8.28),(70.357,.467,7.567,9.164,8.363)]
_columns=list(zip(*HULL))
_curves=[Spline(_columns[0],ys) for ys in _columns[1:]]
@lru_cache(maxsize=16384)
def section(x):
    if x<.06:
        r=sqrt(max(0,x*(2.-x)))
        return r,4.78442-r,4.78442+r,4.78442
    return tuple(s(x) for s in _curves)

# Section samples from the A380 front drawing (radome, flight deck & full barrel).
_s=[sin(i*pi/24) for i in range(13)]
def ratio(samples):
    return Spline(_s,[(v-samples[0])/(samples[-1]-samples[0]) for v in samples])
_r=ratio([4.8108,4.942,5.0935,5.2634,5.4478,5.6399,5.8314,6.0129,6.1758,6.3129,6.4178,6.485,6.5088])
_f=ratio([5.1187,5.4239,5.7637,6.1336,6.5267,6.93,7.3231,7.6801,8.0114,8.309,8.541,8.6875,8.7397])
_fl=ratio([5.1187,4.7323,4.3683,4.0355,3.7402,3.4856,3.2729,3.1014,2.9692,2.8732,2.8098,2.7749,2.7642])
_b=ratio([6.51,7.0906,7.649,8.1866,8.7066,9.199,9.631,9.989,10.2813,10.5098,10.6739,10.7728,10.8059])
_bl=ratio([6.51,5.9506,5.3952,4.8554,4.331,3.84,3.423,3.10,2.838,2.641,2.505,2.425,2.396])

def base(x,s):
    w,lo,hi,mid=section(x)
    a=abs(s)
    cabin=_b(a) if s>=0 else _bl(a)
    if x<14:
        v=_f(a) if s>=0 else _fl(a)
        if x<4:
            n=_r(a) if s>=0 else a
            v=mix(mix(a,n,trans(.065,1.15,x)),v,trans(1.15,4,x))
        v=mix(v,cabin,trans(4,13.8,x))
    elif x>51:v=mix(cabin,a,trans(51,62,x))
    else:v=cabin
    return mid+(hi-mid if s>=0 else lo-mid)*v

# Smooth nose fairing correction, generated from the six pane tracing.
from pathlib import Path
import numpy as np
_data=Path(__file__).resolve().parents[1]/'assets/formed/fair.npy'
_fair=np.load(_data).astype(float).tolist() if _data.exists() else None
def z_of(x,s):
    z=base(x,s)
    if 1.01<x<4.69 and s>.25 and _fair is not None:
        y=section(x)[0]*sqrt(max(0,1-s*s))
        if y>=2.69:return z
        u=(x-1)*100;v=y*100;i=int(u);j=int(v)
        r=_fair[i];q=_fair[i+1]
        z+=mix(mix(r[j],r[j+1],v-j),mix(q[j],q[j+1],v-j),u-i)*trans(.25,.55,s)
    return z
def point(x,t,sign=1,dy=0):
    w,lo,hi,mid=section(x)
    return (x,sign*(w*cos(t)+dy),z_of(x,sin(t)))

def angle(x,z):
    w,lo,hi,mid=section(x)
    if z>=hi:return pi/2
    if z<=lo:return -pi/2
    a,b=(0.,1.) if z>=mid else (-1.,0.)
    for _ in range(19):
        h=(a+b)*.5
        if z_of(x,h)<z:a=h
        else:b=h
    return asin((a+b)*.5)

def half(x,z):
    return max(0,section(x)[0]*cos(angle(x,z)))

def surface(x,y,upper=True):
    w=section(x)[0]
    return z_of(x,sqrt(max(0,1-(y/max(1e-8,w))**2))*(1 if upper else -1))

def at_z(x,z,sign=1,offset=0):
    return x,sign*(half(x,z)+offset),z

