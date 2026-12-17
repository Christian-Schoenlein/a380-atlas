"""A diffuse/visibility fallback for features smaller than a surface-grid tap.

Splat the *same* observations into six cardinal lobes around each spatial
cell. The broad estimate is only used when the projected high-detail grid
misses a point. Empty space is addressed through two levels of 4^3 bricks.
"""
import argparse,json,zlib
from pathlib import Path
import numpy as np
from studies import out,geometry,source,publish


def encode(name,step,dest):
    v=np.load(out/(name+'.npy'),mmap_mode='r')
    key=name.removeprefix('strip-').rsplit('-',4)[0]
    _,lo,hi=geometry(key)
    start=(np.floor(lo/step)-2)*step
    block=np.ceil((hi+2*step-start)/(4*step)).astype('i')
    size=4*block
    xyz=(v[:,:3]-start.astype('f'))/step
    corner=np.floor(xyz).astype('i')
    delta=xyz-corner.astype('f')
    assert corner.min()>=0 and np.all(corner+1<size)
    stride=np.array([1,size[0],size[0]*size[1]],'i')
    flat=corner@stride
    offsets=np.indices((2,2,2)).reshape(3,-1).T.astype('i')
    active=np.zeros(int(np.prod(size)),bool)
    for shift in offsets:active[flat+int(shift@stride)]=True
    cells=np.flatnonzero(active)
    n=len(cells)
    index=np.zeros(len(active),'i')
    index[cells]=np.arange(n,dtype='i')
    # Positions, normals and the four-quadrant coverage all come from the
    # ray integration. There is no material colour in this transfer field.
    normal=v[:,4:7]
    radiance=np.column_stack([v[:,8:11],v[:,12:15]@np.array([.2126,.7152,.0722],'f')])
    flux=np.zeros((n,6,5),'f')
    boxes=np.rint(v[:,20:23]).astype('u4')
    fraction=np.column_stack([v[:,26],sum((boxes>>i)&15 for i in [0,4,8,12])/60.]).astype('f')
    reach=np.zeros((n,5),'f')
    for shift in offsets:
        nearby=index[flat+int(shift@stride)]
        w=np.prod(np.where(shift,delta,1.-delta),axis=1)
        def scatter(x):
            return np.bincount(nearby,x,minlength=n)
        reach[:,0]+=scatter(w)
        for k in range(4):reach[:,1+k]+=scatter(w*fraction[:,k])
        for k in range(6):
            axis=normal[:,k//2]*(1 if k%2==0 else -1)
            weight=w*(.022+np.maximum(0.,axis)**3)
            flux[:,k,0]+=scatter(weight)
            for i in range(4):flux[:,k,1+i]+=scatter(weight*radiance[:,i])
    flux=flux[:,:,1:]/np.maximum(flux[:,:,:1],1e-10)
    fraction=reach[:,1:]/np.maximum(reach[:,:1],1e-10)
    # A pixel is a page address or one log-coded lobe. Keep every address
    # within 24 bits for exact access through ordinary RGBA8 textures.
    xyz=np.column_stack(np.unravel_index(cells,tuple(size[::-1])))[:,::-1]
    addr=np.ravel_multi_index(tuple((xyz[:,::-1]//4).T),tuple(block[::-1]))
    pages,inverse=np.unique(addr,return_inverse=True)
    table=int(np.prod(block))
    records=table+64*len(pages)
    length=records+7*n
    assert length<4096*4096
    data=np.zeros((length,4),'B')
    def put(ids,pointer):
        data[ids,:3]=np.asarray(pointer,'<u4').view('B').reshape(-1,4)[:,:3]
    put(pages,table+64*np.arange(len(pages)))
    put(table+64*inverse+((xyz%4)@np.array([1,4,16])),records+7*np.arange(n))
    body=data[records:].reshape(n,7,4)
    body[:,0]=np.clip(.5+255*fraction,0,255)
    body[:,1:]=np.clip(.5+17*np.log2(1.+2048*flux),0,255)
    dest.mkdir(exist_ok=True,parents=True)
    info=publish(dest,'exhibit-scatter-'+key,zlib.compress(data.tobytes(),6))
    return key,dict(origin=start.tolist(),step=step,shape=block.tolist(),n=n,length=length,**info)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jobs',required=True)
    p.add_argument('--step',type=float,default=.215)
    p.add_argument('--folder',type=Path,default=Path('build/exhibit-light/Atlas'))
    p.add_argument('--registry',default='scatter.json')
    opt=p.parse_args()
    fields={}
    for name in opt.jobs.split(','):
        key,info=encode(name,opt.step,opt.folder)
        print(key,info,flush=True)
        fields[key]=info
    (source.data/opt.registry).write_text(json.dumps(fields,indent=2))
