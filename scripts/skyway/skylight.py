"""Filter the twilight exterior radiance on the moving skins.

Decode the three orthogonal stacks of surface samples from A380 Light.
Localise each sample in the aircraft, then gather incident diffuse light
for the physical panel at each chart position. A facing test and narrow
depth filter separate neighbouring parallel sheets. Camera-dependent
reflections, sunlight and the engine assemblies remain dynamic.
"""
import argparse
from pathlib import Path
import zlib
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

import aircraft
import panels
from source import dest, tmp, matrix, read_part, items, flying


def samples():
    start = np.frombuffer(read_part('gloss-25'),'<f4',3)
    packed = read_part('panels-25')
    rate, x, y, z, columns, count, _, _ = np.frombuffer(packed,'<i4',8)
    dims = [x,y,z]
    buf = zlib.decompress(packed[32:])
    length = np.frombuffer(buf,'<u2',columns)
    field = np.frombuffer(buf,'B',offset=columns*2).reshape(7,count)
    lookup = np.repeat(np.arange(columns,dtype='i'),length)
    assert len(lookup)==count
    x = np.empty((count,3),'f')
    n = np.empty_like(x)
    a = left = 0
    for axis in range(3):
        u,v = (axis+1)%3,(axis+2)%3
        b = a+dims[u]*dims[v]
        right = np.searchsorted(lookup,b)
        sl = slice(left,right)
        label = lookup[sl]-a
        low,high,first,second = field[:4,sl].astype('i')
        x[sl,axis] = start[axis]+(low+256*high+65536*(first&1))/1024.
        x[sl,u] = start[u]+(label%dims[u]+.5)/rate
        x[sl,v] = start[v]+(label//dims[u]+.5)/rate
        n[sl,u] = ((first>>2)+(second&1)*64-64)/79.
        n[sl,v] = ((second>>1)-64)/79.
        n[sl,axis] = ((first&2)-1)*np.sqrt(np.maximum(0.,1-n[sl,u]**2-n[sl,v]**2))
        a,left = b,right
    assert a==columns and left==count
    r,g,b = field[4:]
    colour = np.column_stack([r+g,g,b+g]).astype('f')
    return x,n,(np.exp2(colour*(12./255.))-1)/512.


def raster(pos,normal,tri,uv,size):
    """Emit barycentric world positions and normals at chart sample centres."""
    for start in range(0,len(tri),18000):
        ix = tri[start:start+18000]
        t = uv[ix]*size-.5
        a,b,c = t.transpose(1,2,0)
        x1,y1 = b-a
        x2,y2 = c-a
        det = x1*y2-x2*y1
        lo = np.maximum(0,np.ceil(t.min(1)).astype('i'))
        d = np.maximum(0,np.minimum(size,np.floor(t.max(1)).astype('i')+1)-lo)
        spans = d[:,0]*d[:,1]
        spans[(np.abs(det)<.001)|(np.ptp(uv[ix],axis=1)>.25).any(1)] = 0
        active = np.repeat(np.arange(len(ix)),spans)
        if not len(active):
            continue
        i = np.arange(len(active))-(np.cumsum(spans)-spans)[active]
        pixel = lo[active]+np.column_stack([i%d[active,0],i//d[active,0]])
        x,y = pixel.T-a[:,active]
        u = (x*y2[active]-y*x2[active])/det[active]
        v = (y*x1[active]-x*y1[active])/det[active]
        keep = (u>=0)&(v>=0)&(u+v<=1)
        w = np.column_stack([1-u-v,u,v])[keep].astype('f')
        faces = ix[active[keep]]
        where = np.einsum('ijk,ij->ik',pos[faces],w)
        direction = np.einsum('ijk,ij->ik',normal[faces],w)
        direction /= np.maximum(1e-5,np.linalg.norm(direction,axis=1,keepdims=True))
        yield pixel[keep],where,direction


def chart(name,points,normals,engine):
    x,y,z = points.T
    if name.startswith(('wing','cap','tail')):
        chart_func = panels.stabilizer if name.startswith('tail') else panels.span
        return chart_func(points), z, normals[:,2]
    if name.startswith('cowl'):
        p = points @ engine[:3,:3].T+engine[:3,3]
        n = normals @ engine[:3,:3].T
        radius = np.linalg.norm(p[:,1:3],axis=1)
        cosine = np.einsum('ij,ij->i',p[:,1:3],n[:,1:3])/np.maximum(.001,radius)
        return panels.engine(p),p[:,1],cosine
    if name.startswith('skin'):
        level = 6.35+np.clip((x-51.)/19.,0.,1.)*1.86
        radius = np.hypot(y,z-level)
        cosine = (normals[:,1]*y+normals[:,2]*(z-level))/np.maximum(.001,radius)
        return panels.fuselage(points),radius,cosine
    if name.startswith('keel'):
        radius = np.hypot(y,z-5.64)
        cosine = (normals[:,1]*y+normals[:,2]*(z-5.64))/np.maximum(.001,radius)
        return panels.canoe(points),radius,cosine
    assert name=='fin'
    return panels.fin(points),y,normals[:,1]


def layouts():
    for s,side in enumerate(('R','L')):
        yield ['skin'+side], [0,1], 0, (0,s*192,1024,192), None
        yield ['keel'+side], [0,11], 0, (s*512,848,512,96), None
        yield ['fin'], [1], 1-2*s, (s*192,944,192,208),None
        for face in range(2):
            yield ['wing'+side,'cap'+side], [28,29,31], 1-2*face, (s*512,384+176*face,512,176), None
            yield ['tail'+side], [7,28,29], 1-2*face, ((s*2+face)*256,736,256,112), None
    for i in range(4):
        axis = np.linalg.inv(matrix(panels.one('Fan cowls','E'+str(i+1))))
        for face in range(2):
            yield ['cowl'+str(i+1)], [50,52,59], 1-2*face, (384+160*i,944+104*face,160,104), axis


def gather_surface(groups,codes,side,rect,pod,parts):
    width,height=rect[2:]
    size=np.array([width,height],'i')
    exposed=np.full((height,width),-np.inf,'f')
    points=np.zeros((height,width,6),'f')
    for group in groups:
        for k in parts[group]:
            name=items[k]['name']
            if 'Flap track fairing' in name or 'vortex chine' in name:
                continue
            for p,n,f,_,ix,alpha,tex,_ in aircraft.physical_meshes(k,group,True):
                if tex>=0:
                    continue
                chosen=ix[np.isin(f[ix[:,0]],codes)]
                if not len(chosen):
                    continue
                uv,_,_=chart(group,p,n,pod)
                for pixel,pos,direction in raster(p,n,chosen,np.column_stack(uv),size):
                    _,level,cosine=chart(group,pos,direction,pod)
                    score=level*(side or 1)
                    if group.startswith('cowl'):
                        keep=(cosine>.42)&(score>0)
                    else:
                        keep=cosine*(side or 1)>.22
                    x,y=pixel[keep].T
                    np.maximum.at(exposed,(y,x),score[keep])
                    use=exposed[y,x]==score[keep]
                    points[y[use],x[use],:3]=pos[keep][use]
                    points[y[use],x[use],3:]=direction[keep][use]
    return points,np.isfinite(exposed)

def illuminate(points,surface,cloud):
    pos,normal,energy,tree=cloud
    p=points[surface,:3]
    face=points[surface,3:]
    rgb=np.zeros(points.shape[:2]+(3,),'f')
    view=rgb[surface]
    confidence=np.zeros_like(surface,dtype='f')
    weight=confidence[surface]
    for start in range(0,len(p),45000):
        sl=slice(start,start+45000)
        q=p[sl]
        n=face[sl]
        d,index=tree.query(np.column_stack([q,n*.16]),k=13,workers=6)
        height=np.einsum('ijk,ik->ij',pos[index]-q[:,None],n)
        agreement=np.einsum('ijk,ik->ij',normal[index],n)
        w=np.exp(-.5*((d/.051)**2+(height/.009)**2+((1-agreement)/.055)**2))
        total=w.sum(1)
        weight[sl]=total
        view[sl]=np.einsum('ij,ijk->ik',w,energy[index])/np.maximum(total,1e-8)[:,None]
    rgb[surface]=view
    confidence[surface]=weight
    # The chart bridges the wing and hull where one passes inside the
    # other. Extrapolate the last exposed point across closed cavities,
    # or the filter gives a perfectly sealed lap a dark outline.
    known=(confidence>.03)&(rgb[:,:,1]>.017)
    delta,offset=ndimage.distance_transform_edt(~known,return_indices=True)
    print(f'{len(p)} surface, {known.sum()} valid, {(surface&(delta>3)).sum()} extrapolated',flush=True)
    assert known.sum()>.08*known.size
    field=rgb[tuple(offset)]
    # Retain soft contact shadows and remove isolated fireflies at screw
    # heads. The logarithm keeps the interpolation smooth in deep shade.
    log=np.log2(1+field*256.)*32.
    central=ndimage.median_filter(log,size=(3,3,1),mode='nearest')
    log=np.clip(log,central-5.,central+5.)
    return ndimage.gaussian_filter(log,sigma=(.83,.83,0),mode='nearest')


def sunlight(sites,count):
    import sight
    import subprocess
    from source import lights
    base=tmp/'solar'
    program=tmp/'solar-ray'
    other=sight.tracer
    try:
        sight.tracer=program
        sight.program('skylight.comp')
    finally:
        sight.tracer=other
    vertex_count=index_count=chunks=0
    geo=base.with_suffix('.geo')
    with geo.open('wb') as file:
        file.write(bytes(16))
        for k in flying:
            desc=aircraft.describe(k)
            if not desc or desc[2]:
                continue
            for p,n,f,_,ix,alpha,tex,_ in aircraft.physical_meshes(k,desc[0],True):
                if tex>=0:
                    continue
                np.array([len(p),ix.size],'<u4').tofile(file)
                np.column_stack([p,n]).astype('<f4').tofile(file)
                (ix+np.uint32(vertex_count)).astype('<u4').tofile(file)
                chunks+=1
                vertex_count+=len(p)
                index_count+=ix.size
        file.write(bytes(128))
        file.seek(0)
        np.array([vertex_count,index_count//3,chunks,2],'<u4').tofile(file)
    sun=lights['stages']['25']['sun']
    rim=np.tan(.5*sun['angle'])
    first=np.concatenate([q[m] for q,m in sites])
    with base.with_suffix('.rig').open('wb') as file:
        np.array([len(first),1,1,24,count,1,0,3],'<u4').tofile(file)
        np.array([*sun['z'],rim,*sun['x'],0,*sun['y'],0],'<f4').tofile(file)
        file.write(bytes(80+96+384+1024*512*8))
        shape=np.zeros((len(first),8),'<f4')
        shape[:,:3]=first[:,:3]
        shape[:,4:7]=first[:,3:6]
        shape.tofile(file)
    subprocess.run([program,geo,tmp/'plain.bin',base],check=True)
    data=np.fromfile(base.with_suffix('.samples'),'<f4').reshape(-1,20)[:,0]
    assert len(data)==len(first) and data.min()>=0 and data.max()<=1
    print('Sites with a partial shadow',np.count_nonzero((data>0)&(data<1)))
    out=np.ones((1152,1024),'f')
    first=0
    for (q,m),(_,_,_,(x,y,w,h),_) in zip(sites,layouts()):
        patch=out[y:y+h,x:x+w]
        last=first+m.sum()
        patch[m]=data[first:last]
        fill=ndimage.distance_transform_edt(~m,return_distances=False,return_indices=True)
        patch[:]=ndimage.gaussian_filter(patch[tuple(fill)],.54)
        first=last
    return out


def header():
    import sys
    sys.path.insert(0,'src')
    from section import section
    # Pressure hull half beam, aspect ratio and centre every 500 mm.
    profile=[]
    for x in np.linspace(0,71.5,144):
        r,lo,hi,mid=section(x)
        profile.append([r if x<=70.5 else 0., 2*r/max(.001,hi-lo) if x>0 else 1.,(hi+lo)/2])
    return np.rint(np.array(profile)*4096).astype('<u2').tobytes()


def build(output,quality,proof,count):
    pos,normal,energy=samples()
    print(len(pos),'measurements',np.percentile(energy,[0,1,50,99,100]),flush=True)
    cloud=pos,normal,energy,cKDTree(np.column_stack([pos,normal*.16]),leafsize=28)
    parts={}
    for k in flying:
        desc=aircraft.describe(k)
        if desc and not desc[2]:
            parts.setdefault(desc[0],[]).append(k)
    total=np.zeros((1152,1024,3),'f')
    sites=[]
    for layout in layouts():
        group,_,side,(x,y,w,h),_=layout
        print(group,side,end=' ',flush=True)
        surface=gather_surface(*layout,parts)
        sites.append(surface)
        total[y:y+h,x:x+w]=illuminate(*surface,cloud)
    shadow=sunlight(sites,count)
    rgba=np.dstack((total,128.+127.*shadow))
    box=Image.fromarray(np.uint8(np.clip(rgba+.5,0,255)))
    if proof:
        box.save(tmp/'skylight.png')
        np.save(tmp/'skylight.npy',total)
    from io import BytesIO
    colour=BytesIO()
    box.save(colour,format='WEBP',quality=quality,method=6,lossless=quality>99)
    output.write_bytes(header()+colour.getvalue())
    print(output,output.stat().st_size,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=dest/'wash.bin')
    p.add_argument('--quality',type=int,default=94)
    p.add_argument('--proof',action='store_true')
    p.add_argument('--samples',type=int,default=128)
    opt=p.parse_args()
    build(opt.output,opt.quality,opt.proof,opt.samples)
