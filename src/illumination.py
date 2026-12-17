"""Reading spots, individual seat lights and the missing under-stair PSU.
The caller supplies the original 4 x 4 seat and overhead unit matrices.
All coordinates are in aircraft metres.
"""
from math import *
from collections import defaultdict
import numpy as np
from itertools import product

def point(m,x,y,z):return m[:3,:3]@np.array((x,y,z))+m[:3,3]

def stair_mount(sign):
    a0,z0=7.226,5.187
    angle=atan((7.9-.192-z0)/(10.946-a0))
    c,s=cos(angle),sin(angle)
    # Centre of the head, measured perpendicular to the underside skin.
    x=10.172
    z=z0+(x-a0)*tan(angle)
    basis=np.array([[sign*c,0,-s,x],[0,sign,0,sign*.357],[sign*s,0,c,z],[0,0,0,1.]])
    basis[:3,3]-=basis[:3,2]*(.0455+.07325)
    return basis
def lamps(seats,psu):
    banks=defaultdict(list);points={}
    for code,(m,cabin) in seats.items():
        x,y,z=m[:3,3]
        if cabin=='First':
            side=-1 if y<0 else 1;outer=abs(y)>1.3
            a=np.array([13.66 if code[0]=='1' else 15.747,side*(1.838 if outer else .334),7.9+(1.683 if outer else 2.197)-.036])
            points[code]=(a,point(m,-.392,0,.812),'F • Sculpted pelmets, call keys & reading lamps')
            continue
        key=('M' if z<6 else 'U')+('L' if y<0 else 'R')+('O' if abs(y)>1.3 else 'C')+' • Services %02d'%int(code[:-1])
        banks[key].append(code)
    # Seat E on the centreline of the last row is served by the inner
    # port lamp, as on the offset two-plus-one ceiling assembly.
    banks['URC • Services 99'].remove('99E')
    banks['ULC • Services 99'].append('99E')
    for s,k in [(-1,'MLC'),(1,'MRC')]:psu[k+' • Services 52']=stair_mount(s)
    assert set(banks)==set(psu),(banks.keys()-psu.keys(),psu.keys()-banks.keys())
    for name,codes in banks.items():
        m=psu[name];n=len(codes)
        for i,k in enumerate(sorted(codes,key=lambda t:abs(seats[t][0][1,3]),reverse=True)):
            x=-.04+(i-(n-1)*.5)*.123
            origin=point(m,x,.052,-.0392)
            loc,cabin=seats[k]
            # Aim slightly forward of the lower torso, towards a book or
            # meal tray. The diagonal Business rows follow their seats.
            length={'Economy':.35,'Premium Economy':.382,'Business':.407}[cabin]
            # Closely spaced bulkhead rows use a shorter cone. The light
            # stays on the reader's lap instead of reaching the partition.
            if k[:-1]=='76' and k[-1] in 'DEFG':length=.235
            if k[:-1] in ('50','88'):length=.284
            if k[:-1] in ('60','95','96','97'):length=.323
            lateral=(.048 if k[-1] in 'ACD' else -.048) if cabin=='Business' else 0
            points[k]=(origin,point(loc,-length,lateral,.776),name)
    assert set(points)==set(seats) and len(points)==509
    return points

def accents(seats):
    extra={}
    for k,(m,cabin) in seats.items():
        if cabin!='First':continue
        s=-1 if k[-1] in 'AG' else 1
        extra[k+' • Rose']=(point(m,-1.103,.413*s,1.211),point(m,-1.155,.411*s,.927),k)
        extra[k+' • Wall lamp']=(point(m,.110,.378*s,1.124),point(m,-.325,.028*s,.79),k)
    return extra
