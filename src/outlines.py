"""Fuselage openings. The local parameter t is the angle in the sheared frame."""
import math
from math import *
from section import *
import numpy as np

def box_contour(x,z,w,h,rx,rz=None,n=9,pitch=.065):
    if rz is None:rz=rx
    poly=[]
    for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        ox=x+a*(w*.5-rx);oz=z+b*(h*.5-rz)
        for j in range(n+1):
            t=(i+j/n)*pi/2
            poly.append((ox+rx*cos(t),oz+rz*sin(t)))
        length=(w-2*rx) if i%2==0 else (h-2*rz)
        m=ceil(length/pitch)
        x0,z0=poly[-1]
        for j in range(1,m):
            poly.append((x0-(a*j*length/m if i%2==0 else 0),z0-(b*j*length/m if i%2 else 0)))
    return np.array(poly)

def rounded(corners,cut=.08,n=9,pitch=.04):
    c=np.array(corners,dtype=float)
    out=[]
    for k,b in enumerate(c):
        a,c1,c2=c[k-1],c[(k+1)%len(c)],c[(k+2)%len(c)]
        short=lambda p,q,r: min(cut,np.linalg.norm(p-q)*.42,np.linalg.norm(r-q)*.42)
        d=short(a,b,c1)
        p0=b+(a-b)*d/np.linalg.norm(b-a);p2=b+(c1-b)*d/np.linalg.norm(c1-b)
        for t in np.linspace(0,1,n+1):out.append((1-t)**2*p0+2*t*(1-t)*b+t*t*p2)
        d2=short(b,c1,c2)
        p3=c1+(b-c1)*d2/np.linalg.norm(c1-b)
        for t in np.linspace(0,1,ceil(np.linalg.norm(p3-p2)/pitch)+1)[1:-1]:out.append(p2+(p3-p2)*t)
    return np.array(out)

# Matching landmarks across three independent CAD elevations. The last two
# panels tuck behind the A-post, and are deliberately not continuations of No 1.
PANES=[
[(1.845,.045,6.886),(2.245,.849,6.903),(2.337,.925,6.942),(2.717,.768,7.387),(2.232,.045,7.304)],
[(2.444,1.051,6.931),(2.735,1.4,6.775),(3.116,1.628,6.715),(3.116,1.145,7.434),(2.804,.822,7.434)],
[(3.216,1.704,6.696),(3.752,1.935,6.79),(3.752,1.568,7.434),(3.218,1.223,7.434)]]
def canopy(k):
    return rounded(PANES[k],[.073,.115,.126][k],12,.031)
MD=[6.32,16.495,32.675,44.74,53.63]
UD=[20.94,40.295,49.185]
CARGO=[(11.73,3.10,3.17,1.985),(48.07,3.10,2.85,1.92),(51.09,3.257,1.145,.555)]
# The aft hatch follows the upsweep in the starboard profile (DWG paths
# 7279–81 and 7310–13). The dimension on AC sheet 2-7-0/8 is along the
# curved shell, not its height as seen in the side elevation.
BULK_SLOPE=.126
def hatch_height(x):
    return BULK_SLOPE*(x-CARGO[2][0])

def windows(deck):
    xs=[7.9225+.635*i for i in range(23)]
    xs+=[22.5275+.6604*i for i in range(12)]
    xs+=[30.452+.635*i for i in range(37)]
    # Placements in the interrupted runs follow the Lufthansa seating chart.
    if deck=='M':
        return [round(x,4) for x in xs if x<52.11 and all(abs(x-d)>1.24 for d in MD)]
    return [round(x,4) for x in xs if x>12.86 and all(abs(x-d)>1.24 for d in UD)]
def door(deck,num):
    x=(MD if deck=='M' else UD)[num]
    h=2.141 if deck=='M' else 2.101
    w=1.237 if num!=0 or deck!='M' else 1.18
    z=(5.132 if deck=='M' else 7.885)+h*.5
    return x,z,w,h
def to_domain(xz):
    return np.array([(x,angle(x,z)) for x,z in xz])
def pane_domain(p):
    return np.array([(x,acos(clamp(y/section(x)[0],-1,1))) for x,y,z in p])
def openings(s):
    out=[]
    for k in range(3):out.append(('wind',k,pane_domain(canopy(k))))
    for deck,ds,z in [('M',MD,6.187),('U',UD,8.951)]:
        for i,x in enumerate(windows(deck)):
            out.append((deck+' window',i,to_domain(box_contour(x,z,.284,.395 if deck=='M' else .369,.135,.145,10,.032))))
        for i,d in enumerate(ds):
            x,zc,w,h=door(deck,i)
            out.append((deck+' exit',i,to_domain(box_contour(x,zc,w,h,.148,.194,10))))
    if s==1:
        for i,(x,lo,w,h) in enumerate(CARGO):
            frame=box_contour(x,lo+h*.5,w,h,.18 if i<2 else .126,.145 if i<2 else .074,10,.042 if i==2 else .062)
            if i==2:frame[:,1]+=hatch_height(frame[:,0])
            out.append(('hold',i,to_domain(frame)))
    return out

