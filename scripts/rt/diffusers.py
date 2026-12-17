"""Shape and visibility of the luminous cabin trim in the final geometry.

The direct lamp grid models the light rig. Narrow highlights also come from
actual luminous solids such as a moulded strip along a cabinet. Resolve the
visible profile of these pieces separately from the ambient reflection.
"""
import argparse,json,math,os,sys,zlib
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.ndimage import maximum_filter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cabin_light import work, data, grid, trace, source
from web_light import publish

def assemblies(path):
    raw=np.memmap(path,mode='r',dtype='u1')
    n,t,c,m=map(int,np.frombuffer(raw,'<u4',4))
    # Material rows contain the two separate emission colours and the
    # indices of any image texture. LCD surfaces have their own reflections.
    mat=np.frombuffer(raw,'<f4',m*16,len(raw)-m*64).reshape(-1,16)
    bright=(mat[:,4:7].max(1)>1.)&(mat[:,12]<0)&(mat[:,15]>0)
    ptr=16
    offset=0
    for _ in range(c):
        nv,ni=map(int,np.frombuffer(raw,'<u4',2,ptr))
        ptr+=8
        v=np.frombuffer(raw,'<f4',nv*6,ptr).reshape(-1,6)
        ptr+=nv*24
        tri=np.frombuffer(raw,'<u4',ni,ptr).reshape(-1,3)
        ptr+=ni*4
        start=offset
        offset+=nv
        finish=v[:,3].view('<u4')
        if not np.any(bright[finish]):continue
        material=finish[tri[:,0]-start]
        for j in np.unique(material[bright[material]]):
            faces=tri[material==j]-start
            points=v[faces,:3]
            # Rejoin the normal and UV splits on a hard edge. The data in
            # this stream was already quantized by the geometry encoder.
            _,pos,ids=np.unique(points.reshape(-1,3),axis=0,return_index=True,return_inverse=True)
            xyz=points.reshape(-1,3)[pos]
            edges=ids.reshape(-1,3)
            row=edges.ravel()
            column=np.roll(edges,-1,axis=1).ravel()
            graph=coo_matrix((np.ones(len(row),'B'),(row,column)),shape=(len(xyz),)*2)
            count,groups=connected_components(graph,directed=False)
            for k in range(count):
                p=xyz[groups==k]
                if len(p)<3:continue
                if len(p)>90 and np.ptp(p[:,0])>2.6:
                    # Each valance follows the overhead line. Fit sections
                    # that share end profiles instead of bridging a bend.
                    x=np.unique(p[:,0])
                    end=np.rint(np.linspace(0,len(x)-1,1+math.ceil(np.ptp(x)/1.92))).astype(int)
                    for a,b in zip(end,end[1:]):
                        if b>a:yield p[(p[:,0]>=x[a])&(p[:,0]<=x[b])],int(j),mat[j]
                else:yield p,int(j),mat[j]
    assert offset==n and ptr==len(raw)-m*64

def shapes(path):
    lights=[]
    for p,j,material in assemblies(path):
        centre=p.mean(0)
        _,_,axes=np.linalg.svd(p-centre,full_matrices=False)
        local=(p-centre)@axes.T
        span=np.ptp(local,axis=0)
        order=np.argsort(-span)
        u,v,w=span[order]
        if u<.060 or u*v<.001 or v<.004 or w>1.:continue
        pos=centre+(.5*(local.max(0)+local.min(0)))@axes
        day=material[4:7]
        night=material[8:11]
        rows=[[*pos,j],[*axes[order[0]],u],[*axes[order[1]],v],[*axes[order[2]],w],[*day,1],[*night,1]]
        lights.append(rows)
    return np.array(lights,'<f4')

def describe(lights):
    print(len(lights),'diffusers',flush=True)
    for n in np.unique(lights[:,0,3]):
        q=lights[lights[:,0,3]==n]
        print(int(n),len(q),'sizes',np.median(q[:,1:4,3],0).round(3),'max',q[:,1:4,3].max(0).round(3),
              'day/night',q[0,4,:3].round(2),q[0,5,:3].round(2))

def neighbours(lights,reach):
    # Cull very small, distant trim at voxel scale. Visit the closest point
    # on the emitter axis rather than its centre (up to 7.5 metres away).
    low=np.array((0.,-3.6,2.),'f')
    dims=(150,18,23)
    step=.4
    origin=np.indices(dims[::-1],dtype='f')[::-1].reshape(3,-1).T
    pos=low+step*(.5+origin)
    neighbours=np.zeros((len(pos),24,4),'<f4')
    p,u,v,w,day,night=lights.transpose(1,0,2)
    power=day[:,:3].max(1)*np.minimum(u[:,3],2.)*v[:,3]
    for start in range(0,len(pos),1024):
        rows=pos[start:start+1024]
        q=p[None,:,:3]-rows[:,None,:]
        s=np.einsum('ijk,jk->ij',q,u[:,:3])
        q-=u[None,:,:3]*np.clip(s,-.5*u[:,3],.5*u[:,3])[:,:,None]
        dist=np.einsum('ijk,ijk->ij',q,q)
        energy=power[None,:]/(.06+dist)
        energy[(dist>(reach+.35)**2)|(energy<.001)]=0
        count=min(len(lights),24)
        idx=np.argpartition(-energy,count-1,axis=1)[:,:count]
        weights=np.take_along_axis(energy,idx,axis=1)
        order=np.argsort(-weights,axis=1)
        cells=neighbours[start:start+len(rows),:count]
        cells[:,:,0]=np.take_along_axis(idx,order,axis=1)
        cells[:,:,3]=(np.take_along_axis(weights,order,axis=1)>0)
    return neighbours,[*dims,0],[*low,1/step]

def capture(opt,part):
    cfg,points=grid('beds' if part=='beds' else 'cabin',opt.step)
    geo=source(beds=part=='beds',boarding=part=='boarding')
    lights=shapes(geo)
    if opt.inspect:describe(lights)
    assert 0<len(lights)<1024
    base=f'emission-{part}-{round(10000*opt.step)}-{opt.samples}-{round(100*opt.reach)}'
    if opt.test:
        base+='-test'
        points=points[(points[:,0]<6)|((points[:,0]>19.)&(points[:,0]<23.))]
    folder=work/(base+'.samples')
    if opt.fresh or not folder.exists() or folder.stat().st_mtime<geo.stat().st_mtime:
        if not sys.platform.startswith('linux'):raise RuntimeError('The fixture baker requires Vulkan on Linux')
        cells,shape,low=neighbours(lights,opt.reach)
        field=np.zeros((8,4),'<f4')
        field[3]=shape
        field[4]=low
        sky=np.zeros((512,1024,4),'<f2')
        with (work/(base+'.rig')).open('wb')as f:
            np.array([len(points),len(lights),len(cells),24,opt.samples,0,0,11],'<u4').tofile(f)
            for x in [field,lights,cells,sky,points]:x.tofile(f)
        os.environ['A380_LIGHT_TRANSPORT']='shared'
        trace(geo,[base])
    sample=np.memmap(folder,mode='r',dtype='<f4').reshape(len(points),20)
    assert np.isfinite(sample).all() and sample[:,4:8].max()<=1.00001
    print(part,len(lights),'trim shapes at',len(points),'sites.',
          np.bincount((sample[:,:4]>0).sum(axis=1)),'visible',flush=True)
    return lights,cfg,points,sample,base

def fixture_table(lights):
    # Reuse the surface-lamp 8-texel entries. Width and depth are stored
    # as two perpendicular half-vectors and a signed-independent thickness.
    tex=np.zeros((len(lights),8,4),'B')
    def split(slot,x):
        words=np.clip(np.rint(x),0,65535).astype('u2')
        tex[:,slot,:3]=words&255
        tex[:,slot+1,:3]=words>>8
    split(0,(lights[:,0,:3]+[0.,5.,0.])*1024.)
    for j in (1,2):
        split(2*j,32768+4096*lights[:,j,:3]*lights[:,j,3:4])
    tex[:,0,3]=np.clip(np.rint(lights[:,3,3]*1024),0,255).astype('B')
    for j in (0,1):
        col=np.log2(1+64.*lights[:,4+j,:3])*(255./16.)
        tex[:,6+j,:3]=np.clip(np.rint(col),0,255).astype('B')
    return tex

def encode(opt,part,lights,cfg,points,measure,tag):
    from rt.luminaires import assign
    import base64,hashlib
    name='cabin-strips-'+part
    original=json.loads((data/opt.sources).read_text())[part]
    assert all(original[k]==cfg[k] for k in ('origin','step','size'))
    x,y,z=original['size']
    assert 8+math.ceil(len(lights)/32)<=y and x>=256
    packet=base64.b64decode((opt.input/(name+'.js')).read_bytes().split(b'"')[3],validate=True)
    assert hashlib.sha256(packet).hexdigest()==original['sha256']
    raw=np.frombuffer(zlib.decompress(packet),dtype='B').reshape(2*z+1,y,x,4)
    full=np.zeros((4*z+1,y,x,4),dtype='B')
    full[:2*z]=raw[:2*z]
    full[-1]=raw[-1]
    ids=measure[:,:4].astype('i')
    energy=measure[:,8:12]
    colors=assign(ids,energy,len(lights),3)[ids]
    valid=np.flatnonzero(ids[:,0])
    where=points[valid,3].astype('i')
    label=full[2*z:3*z]
    weight=full[3*z:4*z].reshape(-1,4)
    visible=0.
    for slot in range(3):
        choice=(colors[valid]==slot)
        keep=choice.any(1)
        row=valid[keep]
        first=choice[keep].argmax(1)
        v=np.zeros(x*y*z,dtype='u2')
        v[where[keep]]=ids[row,first]
        visible+=np.minimum(energy[row,first],6.).sum()
        # A common colour channel denotes a single emitter throughout a
        # neighbourhood. Extend the ID by one cell, never the light itself.
        v=v.reshape(z,y,x)
        rim=maximum_filter(v,size=3)
        v[v==0]=rim[v==0]
        label[:,:,:,slot]=v&255
        label[:,:,:,3]|=((v>>8)<<(slot*2)).astype('B')
        weight[where[keep],slot]=np.rint(np.sqrt(measure[row,4+first])*255).astype('B')
    table=fixture_table(lights)
    for i,a in enumerate(table):full[-1,8+i//32,(i%32)*8:(i%32+1)*8]=a
    rate=visible/np.minimum(energy,6.).sum()
    assert 0<rate<1.0001
    opt.folder.mkdir(exist_ok=True,parents=True)
    result=dict(original,**publish(opt.folder,name,zlib.compress(full.tobytes(),6)))
    result.update(diffusers=len(lights),profiles=tag)
    file=data/opt.registry
    registry=json.loads(file.read_text()) if file.is_file() else {}
    registry[part]=result
    file.write_text(json.dumps(registry,indent=2))
    print(part,result['bytes'],'bytes, retained',round(rate,4),flush=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--parts',nargs='+',default=['cabin','boarding','beds'])
    args.add_argument('--step',type=float,default=.1)
    args.add_argument('--samples',type=int,default=384)
    args.add_argument('--reach',type=float,default=2.2)
    args.add_argument('--input',type=Path,default=work/'Atlas')
    args.add_argument('--folder',type=Path,default=Path('build/diffusers/Atlas'))
    args.add_argument('--sources',default='luminaires.json')
    args.add_argument('--registry',default='diffusers.json')
    args.add_argument('--fresh',action='store_true')
    args.add_argument('--inspect',action='store_true')
    args.add_argument('--test',action='store_true',help='Only trace the forward rooms and a section of Economy')
    opt=args.parse_args()
    if opt.sources==opt.registry or opt.input.resolve()==opt.folder.resolve():raise ValueError('Keep the original lamp grids in a separate folder and registry.')
    for part in opt.parts:
        result=capture(opt,part)
        if not opt.test:encode(opt,part,*result)
