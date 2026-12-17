"""Intersect the outer fairings with the barrel and relieve the wing-body joint.
A signed field is positive on the side of the surface that will be kept.
Edge IDs are shared across adjacent trimmed faces to retain smooth normals.
"""
from section import section,surface
from foils import chord,wing
from math import sqrt

def dorsal(x,y,z):
    return z-surface(x,y)+.0038 if z<10.85 else 1.

def ventral(x,y,z):
    if abs(y)>=section(x)[0]:return abs(y)-section(x)[0]+max(0,section(x)[3]-z)
    return surface(x,y,False)+.004-z

def roots(x,y,z,clearance=.026):
    y=abs(y)
    if x<16 or x>37 or z>5.6 or y<1.6:return 1.
    a,c=chord(y)
    # Account for the elliptical lip radius between the liner tessellation
    # stations. Keep a small, deliberate skin lap around the outside joint.
    xp=x+max(0.,min(.144,(a+.54-x)*.31)) if clearance>0 else x
    return max(2.49-y,a-x,x-a-c,z-wing(xp,y,True),wing(xp,y,False)-z)-clearance

def trim(b,fn,normals=None):
    """Piecewise-linear trim. Use before UV layout, on convex polygon cells."""
    assert not b.uvs
    field=[fn(*p) for p in b.v]
    if min(field,default=0)>=0:return normals
    keep=[d>=0 for d in field];edges={}
    # IDs of retained vertices and of new section intersections.
    remap=[None]*len(b.v);nv=[];nf=[];ns=[];ni=[];nn=[]
    for i,k in enumerate(keep):
        if k:
            remap[i]=len(nv);nv.append(b.v[i])
            if normals is not None:nn.append(normals[i])
    for face,mid,sm in zip(b.f,b.i,b.s):
        poly=[]
        for j,q in enumerate(face):
            p=face[j-1]
            if keep[p]!=keep[q]:
                edge=(min(p,q),max(p,q))
                if edge not in edges:
                    t=field[p]/(field[p]-field[q])
                    if t<1.e-7:edges[edge]=remap[p]
                    elif t>1-1.e-7:edges[edge]=remap[q]
                    else:
                        edges[edge]=len(nv)
                        nv.append(tuple(a+(d-a)*t for a,d in zip(b.v[p],b.v[q])))
                        if normals is not None:
                            m=tuple(a+(d-a)*t for a,d in zip(normals[p],normals[q]))
                            r=sqrt(sum(v*v for v in m))
                            nn.append(tuple(v/r for v in m))
                k=edges[edge]
                if k is not None:poly.append(k)
            if keep[q]:poly.append(remap[q])
        if len(poly)>len(face) or len(poly)<len(face) or any(not keep[q] for q in face):
            poly=list(dict.fromkeys(poly))
        if len(poly)>=3:
            nf.append(tuple(poly));ns.append(sm);ni.append(mid)
    b.v,b.f,b.i,b.s=nv,nf,ni,ns
    return nn

