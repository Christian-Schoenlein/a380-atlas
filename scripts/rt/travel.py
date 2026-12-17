"""Light the landing gear at successive measured poses, with one common set of surface addresses.

Generate the reference stream with node viewer/cabin-geometry.mjs --study=43 --gear.
Positions and geometric normals are transformed before ray tracing. The browser
interpolates irradiance on the moving part rather than in empty cabin space.
"""
from pathlib import Path
import argparse,sys,os,json,shutil,zlib
import numpy as np
from scipy.spatial.transform import Rotation
import studies as st

work=st.work
out=work/'travel'
lo=np.array([.50,-10.,-1.])
hi=np.array([42.50,10.,6.50])
source=work/'gear.geo'

def setup():
    sky=st.source.meta['stages']['43']
    sun=next(st.source.meta['lamps'][a] for a in sky['lights']if st.source.meta['lamps'][a]['type']=='SUN')
    world=st.source.meta['sky'][sky['world']]
    assert st.source.meta['stages']['50']['world']==sky['world']
    h=st.cv2.imread(str(st.source.data/world['file']),-1)
    h=st.cv2.resize(h,(1024,512),interpolation=st.cv2.INTER_AREA)[:,:,::-1]
    h=np.concatenate([h,np.ones((512,1024,1),'f')],axis=2).astype('<f2')
    rig=np.array([[*sun['z'],sun['angle']],[*(np.array(sun['rgb'])*sun['power']),sun['power']],
        [world.get('r',[0,0,0])[2],world['strength'],0,0],[1,1,1,0],[0,0,0,1],
        [0]*4,[12,0,0,0],[0]*4],'<f4')
    # Both flights have only direct sun and the cloud dome outside.
    # There is no studio area source in the undercarriage.
    cells=np.zeros((1,24,4),'<f4')
    cells[:,:,2]=1.
    return rig,np.zeros((1,6,4),'<f4'),cells,h

def skin(geo,links,delta):
    shutil.copyfile(source,geo)
    data=np.memmap(geo,mode='r+')
    n,t,c,m=np.frombuffer(data,'<u4',4).tolist()
    assert c==len(links)
    offset=16
    for link in links:
        nv,ni=np.frombuffer(data,'<u4',2,offset).tolist()
        offset+=8
        if link>=0:
            points=np.frombuffer(data,'<f4',nv*6,offset).reshape(-1,6)[:,:3]
            points[:]=points@delta[link,:3,:3].T+delta[link,:3,3]
        offset+=24*nv+4*ni
    assert offset+m*64==len(data)
    data.flush()

def matrices(track,reference,f):
    sample=track[:,f-1]
    m=np.empty_like(reference)
    m[:,:3,:3]=Rotation.from_quat(sample[:,3:7]).as_matrix()*sample[:,None,7:]
    m[:,:3,3]=sample[:,:3]
    m[:,3]=[0.,0.,0.,1.]
    return m@np.linalg.inv(reference)

def ride(pts,ids,delta):
    result=pts.copy()
    # Four actuators telescope. Transform the normal by the inverse
    # transpose and keep the launch offset constant in metres.
    normals=np.linalg.inv(delta[:,:3,:3]).transpose(0,2,1)
    # Grouping by track bounds the temporary memory even for a long axle.
    for i in range(0,len(ids),160000):
        links=ids[i:i+160000]
        block=result[i:i+len(links)]
        active=links>=0
        change=delta[links[active]]
        anchor=block[active,:3]-.00044*block[active,4:7]
        normal=np.einsum('ijk,ik->ij',normals[links[active]],block[active,4:7])
        unit=normal/np.linalg.norm(normal,axis=1)[:,None]
        block[active,4:7]=unit
        block[active,:3]=np.einsum('ijk,ik->ij',change[:,:3,:3],anchor)+change[:,:3,3]+.00044*unit
    return result

def project(rate,links,dims):
    raw=out/f'{rate}.raw'
    st.raster(source,raw,lo,dims,rate,True)
    data=np.fromfile(raw,'<f4').reshape(-1,8)
    x,y,z=data[:,:3].T
    ids=links[data[:,7].astype('i')]
    mask=(ids>=0)|((x<10)&(abs(y)<2.05)&(z<5.1))|((x>26.2)&(abs(y)<8.8)&(z<5.95))
    points=data[mask].copy()
    print('Corridors',len(data),'sites retained',len(points),'driven',sum(ids>=0),flush=True)
    raw.unlink()
    return points,ids[mask]

def encode(points,ids,dims,rows,frames,opt):
    x,y,z=dims.tolist()
    columns=y*z+z*x+x*y
    n=len(points)
    col=np.rint(points[:,3]).astype('i')
    axis=np.searchsorted([y*z,y*z+z*x],col,side='right')
    function=np.arange(n)
    normal=points[:,4:7]
    side=(normal[function,axis]>0.).astype('i')
    counts=np.bincount(2*col+side,minlength=columns*2)
    assert counts.size==columns*2 and counts.max()<65536 and counts.sum()==n
    order=np.argsort(2*col+side,kind='stable')
    data=np.zeros((n,6),'B')
    depth=(points[function,axis]-normal[function,axis]*.00044-lo[axis])*opt.rate/dims[axis]
    assert depth.min()>0 and depth.max()<1
    data[:,:2]=np.rint(depth*65535).astype('<u2').view('B').reshape(-1,2)
    xy=normal[function[:,None],(axis[:,None]+np.arange(1,3))%3]
    data[:,2:4]=np.rint(xy*147+128).astype('B')
    data[:,4:6]=(ids+1).astype('<u2').view('B').reshape(-1,2)
    countbytes=1 if counts.max()<256 else 2
    raw=[counts.astype('B' if countbytes==1 else '<u2').tobytes(),data[order].T.tobytes()]
    for path in rows:
        layer=np.fromfile(path,'B').reshape(-1,4)
        assert len(layer)==n
        raw.append(layer[order].T.tobytes())
    pixels=columns+n*(1+(len(rows)+1)//2)
    print('Texture',pixels,'texels at',opt.rate,'samples per metre',flush=True)
    target=Path(opt.folder)
    target.mkdir(exist_ok=True,parents=True)
    file=st.publish(target,'travel-light',zlib.compress(b''.join(raw),5))
    info=dict(countBytes=countbytes,grid=dims.tolist(),origin=lo.tolist(),rate=opt.rate,n=n,
        frames=frames,samples=opt.samples,bounces=opt.bounces,reference=101,**file)
    (st.source.data/opt.registry).write_text(json.dumps(info,indent=2)+'\n')
    print('Travel lighting',info,flush=True)

def build(opt):
    out.mkdir(exist_ok=True,parents=True)
    os.environ['A380_LIGHT_TRANSPORT']='study'
    meta=json.loads((work/'gear.motion').read_text())
    reference=np.array(meta['rails']).reshape(-1,4,4).transpose(0,2,1)
    tracks=json.loads(Path('build/web/manifest.json').read_text())['travel']['tracks']
    # The kneeling and steering mechanisms have 2x and 8x denser rails.
    # Every integer stop is present on every rail.
    assert all((len(t)//10-1)%240==0 for t in tracks)
    tracks=np.stack([np.asarray(t).reshape(-1,10)[::(len(t)//10-1)//240] for t in tracks])
    assert meta['reference']==101 and len(reference)==len(tracks)
    assert np.abs(matrices(tracks,reference,101)-np.eye(4)).max()<1.e-6
    links=np.array(meta['tracking'],dtype='i')
    dims=np.ceil((hi-lo)*opt.rate).astype('i')
    frames=list(map(int,opt.frames.split(',')))
    assert frames==sorted(set(frames)) and frames[0]==1 and frames[-1]==241
    points,ids=project(opt.rate,links,dims)
    settings=setup()
    # A small visibility pass rejects sealed surfaces. Always retain both
    # sides of a door and every mechanism with its own rail.
    scout=out/f'visibility-{opt.rate}.npy'
    if not scout.exists() or opt.fresh:
        visibility=st.calculate(source,out/f'visibility-{opt.rate}',points,settings,[64,1,0,3])
        mask=(ids>=0)|(visibility[:,0]>=.015)|(visibility[:,1]>=.06)|(visibility[:,2]>=.036)
        np.save(scout,mask)
    mask=np.load(scout)
    points=points[mask]
    ids=ids[mask]
    print('Witness points',len(points),'columns',np.dot(dims,np.roll(dims,1)),flush=True)
    rows=[]
    for f in frames:
        base=out/f'track-{opt.rate}-{opt.samples}-{opt.bounces}-{f}'
        file=base.with_suffix('.rgb')
        if not file.exists() or file.stat().st_size!=4*len(points) or opt.fresh:
            delta=matrices(tracks,reference,f)
            det=np.linalg.det(delta[:,:3,:3])
            assert min(det)>.6 and max(det)<1.3
            moved=ride(points,ids,delta)
            geo=base.with_suffix('.geo')
            skin(geo,links,delta)
            value=st.calculate(geo,base,moved,settings,[opt.samples,opt.bounces,32,6])
            assert len(value)==len(points)
            geo.unlink()
            encoded=np.empty((len(value),4),dtype='B')
            encoded[:,:3]=np.clip(np.rint(np.log2(np.maximum(0,value[:,4:7])*2048.+1.)*(255./15)),0,255)
            encoded[:,0]-=encoded[:,1];encoded[:,2]-=encoded[:,1]
            encoded[:,3]=np.rint(np.clip(value[:,18],0.,1.)*255)
            encoded.tofile(file)
        rows.append(file)
    encode(points,ids,dims,rows,frames,opt)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--rate',type=int,default=24)
    args.add_argument('--frames',default='1,21,41,61,81,101,121,141,161,181,201,221,241')
    args.add_argument('--samples',type=int,default=1536)
    args.add_argument('--bounces',type=int,default=5)
    args.add_argument('--folder',default='build/travel-light/Atlas')
    args.add_argument('--registry',default='travel-light.json')
    args.add_argument('--fresh',action='store_true')
    build(args.parse_args())
