"""One-time surface sampling, window apertures, painted markings. Run from repository root."""
import sys
sys.path.insert(0,"src")
from outlines import *
import section as unused
import importlib,os,json
se=importlib.import_module("section")
import triangle
from scipy.interpolate import RBFInterpolator
import shapely
from shapely import Polygon
from pathlib import Path
root=Path("assets/formed")
root.mkdir(parents=True,exist_ok=True)

def fair():
    # Match the angular panels from three orthographic views. A smooth residual
    # field fades out at both ends of the flight deck glazing.
    ctrls=[];dz=[]
    for k in range(3):
        curve=canopy(k)
        ring=curve[::3]
        mid=np.mean(curve,axis=0)
        for amt in [1,.5,.1]:
            for x,y,z in mid+(ring-mid)*amt:
                w=section(float(x))[0]
                u=sqrt(max(0,1-(y/w)**2))
                ctrls.append([x,y])
                dz.append(z-base(x,u))
    for x in np.linspace(1.05,4.2,38):
        ctrls.append([x,0.0]);dz.append(0.)
        ctrls.append([x,section(x)[0]*.928]);dz.append(0.)
    rbf=RBFInterpolator(np.array(ctrls),np.array(dz),kernel="gaussian",epsilon=3.25,smoothing=.033)
    X,Y=np.meshgrid(np.linspace(1.,4.7,371),np.linspace(0,2.7,271),indexing='ij')
    samples=np.column_stack([X.ravel(),Y.ravel()])
    h=rbf(samples).reshape(X.shape)
    h*=np.clip(Y/.115,0,1)**.7
    soften=np.array([trans(1.18,1.8,x)*trans(4.5,3.8,x) for x in X[:,0]])
    h*=soften[:,None]
    print('Windshield correction',np.min(h),np.max(h))
    np.save(root/'fair.npy',h.astype('f'))
    json.dump(PANES,open("qa/cockpit_glass.json","w"),indent=2)

def edge(a,b,n,excl=True):
    return [tuple(x) for x in np.linspace(a,b,n+1)[:(-1 if excl else None)]]
def triangulate(bound,holes,pts):
    verts=[];segments=[];h=[]
    for i,loop in enumerate([bound]+holes):
        off=len(verts); verts.extend(loop)
        segments.extend((off+j,off+(j+1)%len(loop)) for j in range(len(loop)))
        if i:
            point=Polygon(loop).representative_point()
            h.append([point.x,point.y])
    poly=Polygon(bound,holes=holes)
    if not poly.is_valid:raise ValueError(shapely.is_valid_reason(poly))
    if len(pts):
        g=poly.buffer(-.012)
        shapely.prepare(g)
        mask=shapely.contains_xy(g,pts[:,0],pts[:,1])
        verts.extend(pts[mask])
    v=dict(vertices=verts,segments=segments)
    if h:v['holes']=h
    result=triangle.triangulate(v,'pQ')
    return result['vertices'],result['triangles']

def buildskin(sign):
    scale=np.array([1.,3.60])
    holes=[p*scale for nm,i,p in openings(sign)]
    # Uniformly sampled stations on shared top and bottom seam. Tighter over
    # doubly-curved areas at the nose and under the windshields.
    xx=np.concatenate([np.linspace(.045,1.56,48,endpoint=False),np.linspace(1.56,4.5,102,endpoint=False),
                     np.linspace(4.5,14.56,85,endpoint=False),np.linspace(14.56,49.85,179,endpoint=False),
                     np.linspace(49.85,59,86,endpoint=False),np.linspace(59,70.357,115)])
    t0=pi*.5*scale[1]
    yy=np.linspace(-t0,t0,165)
    contour=[(x,-t0) for x in xx]+[(xx[-1],t) for t in yy[1:-1]]+[(x,t0) for x in xx[::-1]]+[(xx[0],t) for t in yy[-2:0:-1]]
    pts=np.array([(x,t) for x in xx[1:-1] for t in yy[1:-1]]+[(x,t) for x in xx if 1.53<x<4.2 for t in (yy[1:]+yy[:-1])*.5 if t>1.3])
    uv,faces=triangulate(contour,holes,pts)
    uv/=scale
    xyz=np.array([point(float(x),float(t),sign) for x,t in uv])
    norms=[]
    for x,t in uv:
        x,t=float(x),float(t)
        x1,y1,z1=point(x-.00035,t,sign)
        x2,y2,z2=point(x+.00035,t,sign)
        u1,v1,w1=point(x,t-.00035,sign)
        u2,v2,w2=point(x,t+.00035,sign)
        a,b,c=(y2-y1)*(w2-w1)-(z2-z1)*(v2-v1),-(x2-x1)*(w2-w1),(x2-x1)*(v2-v1)
        l=-sign/sqrt(max(a*a+b*b+c*c,1e-30))
        norms.append([a*l,b*l,c*l])
    n=np.array(norms)
    # Force exact mirror-tangent continuity at bilateral seams.
    cut=np.abs(np.abs(uv[:,1])-pi*.5)<1.e-6
    n[cut,1]=0
    n/=np.linalg.norm(n,axis=1)[:,None]
    if sign>0:faces=faces[:,::-1]
    print('Shell',sign,len(holes),'cutouts',len(xyz),'samples',len(faces),'triangles')
    np.savez_compressed(root/('shell%d.npz'%sign),verts=xyz.astype('f'),normals=n.astype('f'),domain=uv.astype('f'),faces=faces.astype('I'))

if __name__=='__main__':
    fair()
    importlib.reload(se)
    for sign in (-1,1):
        buildskin(sign)

