"""Filter the subpixel joint geometry from the full-size aircraft.

Panel outlines in the Blender source are tubes with a radius as small as
1.7 mm. A conventional polygon reducer collapses those to broken triangles.
Project the original triangles onto the moving panels at 12x resolution and
integrate coverage before generating the display mip chain. The result is a
scalar material mask, independent of the lighting and viewing direction.
"""
from pathlib import Path
import argparse
import zlib

import cv2
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from source import dest, tmp, geometry, items, flying, matrix

def find(query, starts=None):
    return [k for k in flying if query in items[k]['name'] and
            (starts is None or items[k]['name'].startswith(starts))]

def one(query, starts=None):
    k, = find(query,starts)
    return k

def tris(k, masks, local=False):
    for p, n, f, ao, ix, alpha, tex, uv in geometry(k, True):
        if tex>=0:
            continue
        if local:
            m = matrix(k)
            p = (p-m[:3,3]) @ m[:3,:3]
        for code, intensity in masks.items():
            subset = ix[f[ix[:,0]]==code]
            if len(subset):
                yield p[subset], intensity

def span(points):
    x,y,z = points.T
    y = np.abs(y)
    return (y-2.)/38.5, (x-17.35-.722*y)/(20.65-.36*y)

def stabilizer(points):
    x,y,z = points.T
    y = np.abs(y)
    return y/15.5,(x-56.5-.74*y)/(11.5-.34*y)

def engine(points):
    x,y,z = points.T
    return (x+.18)/6.58, .5+np.arctan2(z,np.abs(y))/3.20

def fuselage(points):
    x,y,z = points.T
    level = 6.35+np.clip((x-51.)/19.,0.,1.)*1.86
    return (x+.5)/72., .5+np.arctan2(z-level,np.abs(y))/3.20

def canoe(points):
    x,y,z = points.T
    return (x-15.)/33., np.arctan2(np.abs(y),5.64-z)/1.69

def fin(points):
    x,y,z = points.T
    return (x-53.-.802*(z-10.))/(17.56-.70*(z-10.)), (z-9.4)/15.23

def marks():
    # Recover the long tubes by connectivity from the *flexed* surface.
    # Their centre lines also bound the corrosion-resistant field.
    p, _, f, _, ix, *_ = next(geometry(one('Field, seams','R '),True))
    def rails(code):
        faces = ix[f[ix[:,0]]==code]
        graph = coo_matrix((np.ones(faces.size,'B'),(faces.ravel(),np.roll(faces,-1,1).ravel())),
                           shape=(len(p),len(p)))
        _,label = connected_components(graph,directed=False)
        index = label[faces[:,0]]
        long = []
        for i in np.unique(index):
            vertices = p[np.unique(faces[index==i])]
            if np.ptp(vertices[:,1])<28. or vertices[:,2].min()<4.:
                continue
            # The six vertices of a ring sort together at each station.
            line = vertices[np.argsort(vertices[:,1])].reshape(-1,6,3).mean(axis=1)
            assert np.diff(line[:,1]).min()>.05
            long.append(line)
        return sorted(long,key=lambda row:row[0,0])
    low, high = rails(13)
    a, b, c = rails(10)
    station = np.linspace(4.4,37.36,512)
    paths = [np.interp(station,line[:,1],line[:,0]) for line in (a,b,c,low,high)]
    # At .78 mm maximum rounding, the returned edges are narrower than
    # either the thin joints or the edges of the walkway.
    return np.rint(np.stack(paths,axis=1)*1024.).astype('<u2')

def wing(upper):
    # The upper and lower access panels use the same material. Find which
    # cover a joint lies on from the master airfoil, not a flat Z threshold.
    sides = []
    for query in ('fixed wing upper cover','fixed wing lower cover'):
        p = next(geometry(one(query,'Starboard'),True))[0]
        sides.append(cKDTree(p))
    for parts, tone in tris(one('Field, seams','R '),{2:79,4:130,5:187,9:98,10:139,13:210,28:24,29:76}):
        p = parts.mean(1)
        top, bottom = (s.query(p)[0] for s in sides)
        yield parts[(top<=bottom)==upper],tone
    if upper:
        for k in find('Movement caution','R '):
            yield from tris(k,{13:224})

def nacelle():
    for k in [one('Fan cowls','E4'), one('Latches','E4')]:
        yield from tris(k,{51:149,56:163,61:212,62:89,63:204},True)

def barrel(sign):
    found = find('Air data probes')
    k, = [i for i in found if np.sign(next(geometry(i,True))[0][:,1].mean())==sign]
    yield from tris(k,{17:86,18:66,10:112})

def tail():
    for p,v in tris(one('Hinge detailing','Starboard'),{10:126,4:171}):
        yield p[p[:,:,1].mean(1)>1.57],v

def project(mask, rect, chart, sources, factor):
    x,y,w,h = rect
    size = np.array([w,h])*factor
    image = np.zeros((h*factor,w*factor),'u1')
    written = 0
    for parts,tone in sorted(sources,key=lambda item:item[1]):
        if not len(parts):
            continue
        uv = np.column_stack(chart(parts.reshape(-1,3))).reshape(-1,3,2)
        good = ((uv>=0)&(uv<=1)).all((1,2))
        good &= (np.ptp(uv,axis=1)<.25).all(1)
        pos = np.rint(uv[good]*size-.5).astype('i')
        written += len(pos)
        for tri in pos:
            cv2.fillConvexPoly(image,tri,int(tone))
    chart_data = cv2.resize(image,(w,h),interpolation=cv2.INTER_AREA)
    mask[y:y+h,x:x+w] = chart_data
    print(chart.__name__,written,'source faces',np.count_nonzero(chart_data),'covered',flush=True)

def build(out, factor, proof):
    # Keep tile positions matched to the UVs in the flight vertex shader.
    image = np.zeros((3072,4096),'u1')
    project(image,(0,0,3072,640),span,wing(True),factor)
    project(image,(0,640,3072,640),span,wing(False),factor)
    project(image,(3072,0,1024,640),stabilizer,tail(),factor)
    project(image,(3072,640,768,640),engine,nacelle(),factor)
    project(image,(0,1280,4096,640),fuselage,barrel(1),factor)
    project(image,(0,1920,4096,640),fuselage,barrel(-1),factor)
    project(image,(0,2560,2640,512),canoe,
            tris(one('Pack outlets, saddle','Starboard'),{10:142,17:101,4:140,9:93}),factor)
    project(image,(2640,2560,1456,512),fin,
            tris(one('Vertical • bonding'),{4:94,5:149,18:83}),factor)
    if proof:
        cv2.imwrite(str(tmp/'coverage.png'),255-image)
    axes = np.stack([np.linalg.inv(matrix(one('Fan cowls','E'+str(i)))) for i in range(1,5)])
    # Quantize the mask at less than the intensity of an individual pixel
    # on the graded white paint. All positions are still unquantized.
    coverage = ((image.astype('u2')+2)//4*4).clip(0,255).astype('u1').ravel()
    present = coverage>0
    # Sparse scanline runs. A zero anchor every 65535 samples bounds
    # the delta even for a long uninterrupted length of unmarked enamel.
    present[65534::65535] = True
    index = np.flatnonzero(present)
    distance = np.diff(index,prepend=-1).astype('<u2')
    assert np.all(distance) and np.array_equal(distance.cumsum()-1,index)
    packed = zlib.compress(marks().tobytes()+distance.tobytes()+coverage[index].tobytes(),9)
    out.write_bytes(axes.transpose(0,2,1).astype('<f4').tobytes()+packed)
    print(out,len(packed)+256,flush=True)

if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=dest/'panels.bin')
    p.add_argument('--factor',type=int,default=12)
    p.add_argument('--proof',action='store_true')
    opt = p.parse_args()
    build(opt.output,opt.factor,opt.proof)
