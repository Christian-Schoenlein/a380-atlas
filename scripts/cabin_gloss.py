"""Pack radial captures as a single texture with GGX-filtered roughness levels."""
from cabin_reflections import *
from scipy.sparse import csr_array
from functools import lru_cache

N=112
width=3956
tilew=172
tileh=114
tiles=width//tilew
roughness=(.075,.20,.34,.48,.62)

def pad(a):
    b=np.pad(a,((0,0),(1,1),(1,1),(0,0)),mode='edge')
    b[:,0,1:-1]=a[:,0,::-1]
    b[:,-1,1:-1]=a[:,-1,::-1]
    b[:,1:-1,0]=a[:,::-1,0]
    b[:,1:-1,-1]=a[:,::-1,-1]
    b[:,0,0]=a[:,-1,-1];b[:,0,-1]=a[:,-1,0]
    b[:,-1,0]=a[:,0,-1];b[:,-1,-1]=a[:,0,0]
    return b

@lru_cache(maxsize=6)
def convolve(index):
    """Integrate GGX using a stratified sequence of half vectors. The
    sparse operator is independent of the scene and shared by every probe."""
    rough=roughness[index]
    dim=N>>index
    n=oct_direction(dim).reshape(-1,1,3)
    x=normalize(np.cross(n,np.where(abs(n[:,:,2:])<.9,[0.,0.,1.],[0.,1.,0.]).astype('f')))
    y=np.cross(n,x)
    count=[0,224,512,1024,2048][index]
    k=np.arange(count,dtype='f')[None,:,None]+.5
    a=k/(count*(1.+rough**4))
    cosine=np.sqrt((1-a)/(1-a+a*rough**4))
    sine=np.sqrt(np.clip(1-cosine**2,0,1))
    az=(k*.61803398875+np.arange(len(n),dtype='f')[:,None,None]*.29437151)*(2*math.pi)
    z=2.*cosine**2-1.
    direction=n*z+(x*np.cos(az)+y*np.sin(az))*(2*cosine*sine)
    weight=np.tile((z/z.sum()).reshape(-1),len(n))
    uv=oct_coords(direction).reshape(-1,2)*N-.5
    uv=np.clip(uv,0,N-1.0001)
    u=uv.astype('i')
    base=u[:,1]*N+u[:,0]
    ix,iy=(uv-u).astype('f').T
    values=np.stack([weight*(1-ix)*(1-iy),weight*ix*(1-iy),weight*(1-ix)*iy,weight*ix*iy],axis=-1)
    cols=base[:,None]+np.array([0,1,N,N+1],dtype='i')
    mat=csr_array((values.ravel(),cols.ravel(),np.arange(0,len(base)*4+1,count*4,dtype='i')),shape=(len(n),N*N))
    mat.sum_duplicates()
    return mat

def blendgrid(centers,radii,step=.16):
    # For every piece of furniture find the two best locations that
    # actually see it. Use radial distance from the tracer to reject points
    # beyond walls, and favour captures on this same floor.
    low=np.maximum((1.,-3.54,2.25),centers.min(0)-[2.4,1.1,1.65])
    high=np.minimum((58.4,3.54,10.75),centers.max(0)+[2.4,1.1,1.65])
    shape=np.ceil((high-low)/step).astype('i')
    low+=step*.5
    n=int(np.prod(shape))
    table=np.zeros((n,4),dtype='B')
    view=maximum_filter(radii,(1,3,3))
    tree=cKDTree(centers)
    for begin in range(0,n,65536):
        pts=np.asarray(np.unravel_index(np.arange(begin,min(begin+65536,n)),tuple(shape[::-1]))[::-1]).T
        p=(low+pts*step).astype('f')
        dist,neighbors=tree.query(p,k=8,workers=4)
        delta=p[:,None]-centers[neighbors]
        uv=np.clip((oct_coords(delta)*N).astype('i'),0,N-1)
        v=view[neighbors,uv[:,:,1],uv[:,:,0]]
        invisible=np.clip((dist-v-.075)/.29,0,1)
        error=.1+dist**2+.46*delta[:,:,2]**2+invisible*(1.9+1.6*dist)
        ids=np.argpartition(error,2,axis=1)[:,:3]
        rows=np.arange(len(ids))[:,None]
        order=np.argsort(error[rows,ids],axis=1)
        chosen=ids[rows,order]
        a,b,c=error[rows,chosen].T
        first,second,other=neighbors[rows,chosen].T
        strength=(1/b-1/c)/(1/a+1/b-2/c+1e-6)
        table[begin:begin+len(p)]=np.stack([first%256,second%256,first//256+4*(second//256),np.rint(strength*255.)],axis=-1)
    return dict(shape=shape.tolist(),step=step,origin=low.tolist()),table

def atlas(name,save_as=None,quality=94,light=0.,radius=1.,folder=None,registry='reflection.json'):
    cfg,points,val=raw_atlas(name)
    size=cfg['size']
    assert size==N and len(points)<1024
    scene=save_as or cfg['scene']
    n=len(points)
    h=((n+tiles-1)//tiles)*tileh
    rgb=np.zeros((h,width,3),dtype='B')
    radii=val[...,4].copy()
    # Direct emitter visibility belongs to the receiver, not the probe.
    # The viewer integrates visible luminaires at the real shading point.
    raw=np.clip(val[...,:3]-(1.-light)*val[...,8:11],0.,46.)
    # Small spatial denoiser for the finest octave, preserving the much
    # stronger highlights from a lamp or a sliver of sky.
    raw=np.ascontiguousarray(raw)
    for im in raw:
        l=im@rec709
        mean=cv2.GaussianBlur(l,(5,5),.93)
        cap=np.maximum(.35,mean*4.4)
        im*=np.minimum(1,cap/np.maximum(l,.001))[...,None]
        im[:]=cv2.GaussianBlur(im,(3,3),.58)
    samples=np.ascontiguousarray(raw.transpose(1,2,0,3)).reshape(N*N,n*3)
    yoff=0
    for i,r in enumerate(roughness):
        size=N>>i
        if not i:f=raw
        else:f=(convolve(i)@samples).reshape(size,size,n,3).transpose(2,0,1,3)
        layer=pad(np.clip(np.log2(f*512.+1.)*(255./14.)+.5,0,255).astype('B'))
        for j in range(n):
            x=(j%tiles)*tilew+(N+2 if i else 0)
            y=(j//tiles)*tileh+yoff
            rgb[y:y+size+2,x:x+size+2]=layer[j]
        if i:yoff+=size+2
    assert yoff<=tileh
    buf=io.BytesIO()
    Image.fromarray(rgb).save(buf,format='WEBP',quality=quality,method=4)
    tex=buf.getvalue()
    print(name,'gloss',len(tex),flush=True)
    # Store a continuous depth estimate at half resolution, on the second
    # tile. The same ray distances inform the visibility table below.
    range_maps=np.stack([cv2.resize(d,(N//2,N//2),interpolation=cv2.INTER_AREA)for d in radii])
    depth=pad(np.uint8(np.clip(np.log2(1+range_maps*radius)*54.0+.5,0,255))[...,None])
    depth=(depth>>2).astype('B')
    grid,table=blendgrid(points,radii)
    pos=np.rint(points*np.array([1024,35,22])+np.array([0,128,0])).astype('i')
    locs=np.stack([pos[:,0]%256,pos[:,0]//256,pos[:,1],pos[:,2]],axis=-1).astype('B')
    extra=locs.tobytes()+table.T.tobytes()+depth.tobytes()
    compressed=zlib.compress(extra,5)
    print(name,'field',len(compressed),len(table),'grid cells',flush=True)
    payload=struct.pack('<I',len(compressed))+compressed+tex
    output=Path(folder) if folder else work/'Atlas'
    output.mkdir(exist_ok=True,parents=True)
    desc=publish(output,'cabin-reflect-'+scene,payload)
    desc.update(grid,n=len(points),w=width,h=h,tiles=tiles)
    index=data/registry
    registry=json.loads(index.read_bytes()) if index.exists() else {}
    registry[scene]=desc
    index.write_text(json.dumps(registry,indent=2))
    print(name,'%.2f MiB compressed'%(len(payload)/1048576),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('keys',nargs='+')
    p.add_argument('--light',type=float,default=0.)
    p.add_argument('--quality',type=int,default=94)
    p.add_argument('--folder')
    p.add_argument('--registry',default='reflection.json')
    o=p.parse_args()
    for key in o.keys:
        scene=key.split('-')[-1]
        atlas(key,'bed'+scene if 'bed'in key and scene in ('24','25') else scene,o.quality,o.light,folder=o.folder,registry=o.registry)
