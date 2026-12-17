"""Reduce the original octahedral reflection probes for the live flight path.

Visibility to the sky depends on both origin and reflected direction. Keep it
directional by factoring the matrix of occupied cells against the sampled
sphere. The renderer interpolates spatial weights and angular factors on GPU.
"""
import zlib
import struct
import numpy as np
from source import read_part, dest, qa, json_bytes
from irradiance import Bounce

def decode():
    b=read_part("gloss-25")
    h=np.frombuffer(b,"f",12)
    start=h[:3]; rate=h[3]
    x,y,z,offset,width,layers,side,row=h[4:].astype(int)
    table=np.frombuffer(zlib.decompress(b[48:]),"B").reshape(4,-1)
    head=table[:,:x*y*z].astype("i")
    ids=head[0]+head[1]*256+(head[2]&3)*65536
    active=np.flatnonzero(ids>0)
    coord=np.column_stack(np.unravel_index(active,(z,y,x)))[:,::-1]
    uv=np.column_stack((head[2,active]>>2,head[3,active]))*[2/63,2/255]-1
    n=np.column_stack((uv,1-np.abs(uv).sum(1)))
    n[:,:2]-=np.sign(uv)*np.maximum(0,-n[:,2,None])
    n/=np.linalg.norm(n,axis=1,keepdims=True)
    pixels=table[:,width**2*offset:].T.copy().reshape((layers-offset,width,width,4))
    pixels[:,:,:,0]+=pixels[:,:,:,1]
    pixels[:,:,:,2]+=pixels[:,:,:,1]
    stride=side+2
    grid=pixels[:,:row*stride,:row*stride].reshape(-1,row,stride,row,stride,4).transpose(0,1,3,2,4,5)
    patch=grid.reshape(-1,stride,stride,4)[ids[active],1:-1,1:-1].reshape(len(active),-1,4).astype("f")/255
    patch[:,:,:3]=(np.exp2(patch[:,:,:3]*11)-1)/256.
    return (start,rate,(x,y,z),side,coord,n.astype("f"),patch)

def report(v):
    return np.percentile(v,[1,5,50,95,99],axis=0).round(3)

def exterior(start, rate, coord, normals, field):
    # Probes are on both sides of the metal. In a thin wing a hardware
    # trilinear footprint can touch ribs or the sealed tank. Do not mix
    # those unrelated samples into the sky visible on the outer face.
    from scipy.spatial import cKDTree
    outside = (1.-field[:,:,3].mean(1)) > .03
    coord, normals, field = coord[outside], normals[outside], field[outside]
    points = coord/rate+start
    distance, nearby = cKDTree(points).query(points,k=24)
    delta = points[nearby]-points[:,None,:]
    height = np.sum(normals[:,None,:]*delta,axis=-1)
    cosine = np.sum(normals[nearby]*normals[:,None,:],axis=-1)
    # A bilateral filter in the tangent plane removes quantization along
    # the curved upper surface but preserves steep changes of normal.
    var = (distance/.46)**2+(height/.29)**2+((cosine-1)/.11)**2
    weight = np.exp(-.5*var).astype('f')
    weight /= weight.sum(axis=1,keepdims=True)
    smoothed = np.zeros_like(field)
    for k in range(weight.shape[1]):
        smoothed += field[nearby[:,k]]*weight[:,k,None,None]
    return coord,normals,smoothed

def write():
    start,rate,dims,side,coord,n,t=decode()
    coord,n,t=exterior(start,rate,coord,n,t)
    mask=t[:,:,3]
    rgb=t[:,:,:3]
    lum=np.einsum("ijk,k->ij",rgb,[.2126,.7152,.0722])
    print("Sky occlusion",report(mask.mean(1)),"incident light",report(lum.mean(1)),flush=True)
    # Project both the blocked fraction and returning light. The latter is
    # square-rooted before the fit so glints cannot wash out dark crevices.
    A=np.concatenate([mask,1.3*np.sqrt(np.minimum(rgb,.75)).reshape(len(mask),-1)],axis=1).astype("f")
    cov=A.T@A
    S,U=np.linalg.eigh(cov)
    basis=U[:,-7:][:,::-1]
    scores=A@basis
    scales=np.maximum(np.max(np.abs(scores),axis=0),.001)
    basis=(basis*scales).T
    signed=np.clip(scores/scales,-1,1)
    test=signed@basis
    print("Energy retained",S[-7:].sum()/np.sum(S),"coverage error",report(np.abs(A[:,:side*side]-test[:,:side*side]).mean(1)))
    weights=np.zeros((*dims[::-1],8),"B")
    entry=tuple(coord.T[::-1])
    weights[entry]=np.column_stack((np.rint((signed+1)*127),np.full(len(coord),255))).astype("B")
    # Adjacent borders preserve interpolation at the folds of the octahedron.
    a=basis[:,:side*side].reshape(7,side,side,1)
    colors=basis[:,side*side:].reshape(7,side,side,3)/1.3
    data=np.concatenate((colors,a),axis=3)
    u=np.pad(data,((0,0),(1,1),(1,1),(0,0)),mode="edge")
    u[:,0,1:-1]=data[:,0,::-1]; u[:,-1,1:-1]=data[:,-1,::-1]
    u[:,1:-1,0]=data[:,::-1,0]; u[:,1:-1,-1]=data[:,::-1,-1]
    u[:,0,0]=data[:,-1,-1];u[:,0,-1]=data[:,-1,0]
    u[:,-1,0]=data[:,0,-1];u[:,-1,-1]=data[:,0,0]
    bounce=Bounce()
    points=(coord/rate+start).astype("f")
    e=bounce.evaluate(points-n*(.60/rate),n)
    relative=e/np.maximum(.05,bounce.sky_colour(n))
    print("Lighting relative to open sky",report(relative))
    diffuse=np.zeros((*dims[::-1],4),"B")
    diffuse[entry]=np.column_stack([np.rint(np.clip(relative*.5,0,1)*255),np.full(len(coord),255)]).astype("B")
    raw=struct.pack("<4f4i",*start,rate,*dims,side)
    raw+=u.astype("<f2").tobytes()+weights[:,:,:,:4].tobytes()+weights[:,:,:,4:].tobytes()+diffuse.tobytes()
    f=dest/"return.bin"
    from probes import pack
    f.write_bytes(pack(raw))
    print("Reflection field",len(raw),"→",f.stat().st_size)
if __name__=="__main__":
    write()
