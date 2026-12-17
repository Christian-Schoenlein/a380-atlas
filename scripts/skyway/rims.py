"""Loft continuous passenger window rims from the same A380-800 contours.

A one-piece gasket prevents disconnected scraps of metal surviving the
simplifier when the projected width of a physical seal is under a pixel.
"""
import sys
import numpy as np
from source import items,repo
sys.path.insert(0,str(repo/'src'))
from outlines import windows,box_contour,to_domain
from section import point
sys.path.pop(0)

def loft(k,group,count=6):
    sign=1 if group=='skinR' else -1
    deck=items[k]['name'][0]
    height=6.187 if deck=='M' else 8.951
    glass='Pressure panes' in items[k]['name']
    blocks=[]
    offset=0
    def add(p,n,f,ao,ix):
        nonlocal offset
        blocks.append((p.astype('f'),n.astype('f'),np.full(len(p),f,'<u2'),
            np.full((len(p),2),ao,'u1'),np.asarray(ix,'u4')+offset))
        offset+=len(p)
    # Same deck stations, inaccessible window plugs and physical lip
    # dimensions as src/outlines.py and src/skin.py.
    for x in windows(deck):
        plug=(16.71<x<20 or 22.50<x<22.6) if deck=='U' else 17.86<x<19.76
        if glass and plug:
            continue
        contour=box_contour(x,height,.284,.395 if deck=='M' else .369,.135,.145,count,.18)
        uv=to_domain(contour)
        pivot=np.mean(uv,axis=0)
        size=len(uv)
        def band(scale,depth):
            p=np.array([point(float(a),float(b),sign) for a,b in pivot+scale*(uv-pivot)])
            p[:,1]-=sign*depth
            return p
        i=np.arange(size,dtype='u4')
        j=(i+1)%size
        outer=band(1.068,-.0017)
        a,b,_=np.linalg.lstsq(np.c_[outer[:,0]-x,outer[:,2]-height,np.ones(size)],outer[:,1],rcond=None)[0]
        axis=np.array([-a,1.,-b])*sign
        axis/=np.linalg.norm(axis)
        along=np.tile(axis,(size,1))
        if not glass:
            def ring(start,end,code,ao,tilt):
                inside=end-start
                normal=np.cross(inside,(np.roll(start,-1,axis=0)-np.roll(start,1,axis=0)))
                normal=normal*sign/np.linalg.norm(normal,axis=1)[:,None]
                n=normal*tilt+along*(1.-tilt)
                n/=np.linalg.norm(n,axis=1)[:,None]
                idx=np.concatenate([np.c_[i,j,i+size],np.c_[i+size,j,j+size]])
                add(np.r_[start,end],np.r_[n,n],code,ao,idx[:,::-1] if sign>0 else idx)
            lip=band(.989,-.002)
            ring(outer,lip,10 if not plug else 17,222,.23)
            ring(lip,band(.889,.026),3 if not plug else 4,189,.65)
        if glass or plug:
            inner=band(.924,.019 if glass else .011)
            center=band(0.,.019 if glass else .011)[:1]
            idx=np.c_[i,j,np.full(size,size)]
            add(np.r_[inner,center],np.r_[along,along[:1]],12 if glass else 0,255 if glass else 241,idx[:,::-1] if sign>0 else idx)
    p,n,f,a,i=map(np.concatenate,zip(*blocks))
    yield p,n,f,a,i,2 if glass else 0,-1,None
