"""Angular reflections on the 21 rotating rows and the gaps between their platforms.

The blade shape is parameterized as in trent.py. Match each cell against
the triangulated .geo to find the exported diagonal, then place the sampling
points on the real surface. All phases use the full engine for occlusion.
"""
from pathlib import Path
import ast,os,argparse,json,zlib,math
from math import pi,tau
import numpy as np
from scipy.spatial import cKDTree
import studies as st
from web_light import publish

def rows():
    src=ast.parse(Path('src/trent.py').read_text())
    mods=next(it for it in src.body if isinstance(it,ast.Assign) and getattr(it.targets[0],'id',None)=='mods')
    for mod in mods.value.elts:
        spool=mod.args[2].id
        hot=ast.literal_eval(mod.args[3])
        x,inside,outside,counts,guides=map(ast.literal_eval,mod.args[4:9])
        for i in range(len(counts)):
            for moving in (True,False):
                width=x[i+1]-x[i]
                length=.397 if moving else .349
                chord=width*length
                station=(.721 if moving else .229) if hot else (.253 if moving else .756)
                mid=x[i]+station*width
                dr=inside[i+1]-inside[i]
                dR=outside[i+1]-outside[i]
                r=inside[i]+station*dr+(-.0021 if moving else .0033)
                R=outside[i]+station*dR+(-.0027 if moving else .0015)
                count=(counts if moving else guides)[i]
                n,m=(9 if hot else 8),(9 if hot or i<4 else 6)
                hand=(-1 if spool=='HP' else 1)*(1 if moving else -1)
                name=spool+('T' if hot else 'C')+f' {i+1:02} • '+('Rotor blades' if moving else 'Guide vanes')
                slope=pi*(r+R)/count/chord*(.45 if hot else .54)
                rough=(.27 if moving else .46) if hot else (.245 if moving else .362)
                yield dict(name=name,profile=[mid,chord,r,R],taper=[dr*length,dR*length,tau/count,hand],
                    moving=moving,count=count,hot=hot,rough=rough,n=n,m=m,slope=slope)

def geometry(file):
    with file.open('rb') as f:
        n,t,c,m=map(int,np.fromfile(f,'<u4',4))
        v=np.empty((n,3),'f')
        tris=np.empty((t,3),'i')
        a=b=0
        for i in range(c):
            nv,ni=map(int,np.fromfile(f,'<u4',2))
            v[a:a+nv]=np.fromfile(f,'<f4',nv*6).reshape(nv,6)[:,:3]
            tris[b:b+ni//3]=np.fromfile(f,'<u4',ni).reshape(-1,3)
            a+=nv;b+=ni//3
    assert a==n and b==t
    faces=v[tris]
    return faces,cKDTree(faces.mean(axis=1))

def grid(row,side):
    x,chord,r,R=row['profile']
    dr,dR,step,hand=row['taper']
    hot=row['hot']
    u=.5-.5*np.cos(np.linspace(0,pi,row['n']+1))
    v=.5-.5*np.cos(np.linspace(0,pi,row['m']+1))
    a=-pi/2+.5*step
    U,V=np.meshgrid(u,v)
    cut=1-(.161 if hot else .273)*V+.048*np.sin(pi*V)
    t=(U-.5)*cut+(.049 if hot else .078)*(V*V-.32)+.03*np.sin(pi*V)
    radius=(1-V)*(r+dr*t)+V*(R+dR*t)
    slope=.46-.112*V if hot else .335+.275*V
    bow=(.31 if hot else .132)*(1-.28*V)
    off=hand*((U-.5)*slope+bow*np.sin(pi*U)+(.06 if hot else -.049)*np.sin(2*pi*V))
    thick=np.minimum(chord*.089,step*radius*(.073 if hot else .056))*(1-.5*V)
    skin=2.597*np.sqrt(U)*(1.-U)*side*thick
    angle=a+step*off+skin/radius
    return np.stack((x+t*chord-skin*hand*.44,radius*np.cos(angle),radius*np.sin(angle)),2),u,v

def attach(row,side,geo,U,V):
    # Test the two diagonals. The matching triangle centres identify both
    # their surface normal and the barycentric frame for interpolation.
    faces,tree=geo
    pos,u,v=grid(row,side)
    corners=np.stack((pos[:-1,:-1],pos[:-1,1:],pos[1:,:-1],pos[1:,1:]),axis=2)
    shapes=np.array([(0,1,2),(3,2,1),(0,1,3),(0,3,2)])
    triangles=corners[:,:,shapes]
    dist,ids=tree.query(triangles.mean(axis=3))
    err=dist.reshape(*dist.shape[:2],2,2).max(3)
    assert err.min(2).max()<.00004,(row['name'],side,err.min(2).max())
    flip=err.argmin(2)
    def cell(q,n):
        s=np.linspace(.048,.952,n)
        i=q.searchsorted(s)-1
        return i,(s-q[i])/(q[i+1]-q[i])
    i,a=cell(u,U)
    j,b=cell(v,V)
    a,b=np.meshgrid(a,b)
    i,j=np.meshgrid(i,j)
    k=np.where(flip[j,i],2+(b>a).astype(int),(a+b>1).astype(int))
    points=triangles[j,i,k]
    p=points[:,:,0]
    dx=points[:,:,1]-p
    dy=points[:,:,2]-p
    sa=np.choose(k,(a,1-a,a-b,a))
    sb=np.choose(k,(b,1-b,b,b-a))
    surface=p+dx*sa[:,:,None]+dy*sb[:,:,None]
    normal=np.cross(dx,dy)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    sense=normal[:,:,2]*surface[:,:,1]-normal[:,:,1]*surface[:,:,2]
    normal*=np.sign(sense*side)[:,:,None]
    # Check the analytical point against the real triangle plane.
    actual=faces[ids[j,i,k],0]
    offset=((actual-surface)*normal).sum(-1)
    assert abs(offset).max()<.00004
    return surface+normal*(offset+.00039)[:,:,None],normal

if __name__=='__main__' and '--check' in __import__('sys').argv:
    geo=geometry(st.geometry('37')[0])
    for row in rows():
        for hand in (-1,1):
            attach(row,hand,geo,7,9)
        print(row['name'],'ok')
    raise SystemExit

def drum(row,opt):
    # The outer drum rotates with the platforms. Resolve the tight shading
    # either side of the attachment in blade pitch, and interpolate the
    # response to the stationary light rig separately, around the full ring.
    U,V,N,A=opt.chord,opt.span,opt.width,opt.phases
    hot,hand=row['hot'],row['taper'][3]
    x,chord,r,R=row['profile']
    dr,_,step,_=row['taper']
    station=.721 if hot else .253
    t=np.linspace(.048,.952,U)
    v=np.linspace(.096,.904,V)
    du=(t-station)/.397
    u=np.clip(.5+du+.32*(.049 if hot else .078),0.,1.)
    bend=hand*((u-.5)*(.46 if hot else .335)+(.31 if hot else .132)*np.sin(pi*u))
    # Pick the actual upper envelope of the platform, seal lands and
    # pressed drum. Use the same dimensions as disk() in trent.py.
    h=np.where(abs(t-station)<.222,0.,-.013)
    for k in ((.05,.133,.226) if hot else (.593,.736,.914)):
        h=np.where(abs(t-k+.007)<.019,-.0055,h)
    r0=r+.0021+dr*du+h
    tilt=dr/chord
    angles=np.floor((np.arange(A)+.5)*row['count']/A)
    theta=-pi/2+step*(.5+angles[:,None,None]+v[None,:,None]+bend)
    y,z=np.cos(theta),np.sin(theta)
    axial=np.zeros_like(y)+x+du*chord
    p=np.stack((axial,y*(r0+.00049),z*(r0+.00049)),-1)
    n=np.stack((np.full_like(y,-tilt),y,z),-1)/math.hypot(tilt,1.)
    tangent=np.stack((np.zeros_like(y),-z,y),-1)
    frame=np.stack((np.cross(tangent,n),tangent,n),-2)
    ray=directions(N)
    sites=lit_directions(p,n,frame,ray,((.34 if hot else .30)*opt.spread)**2)
    return sites.reshape(-1,8)

def lit_directions(p,normal,frame,ray,alpha):
    sites=np.empty(p.shape[:3]+(*ray.shape[:2],8),'<f4')
    sites[...,:3]=p[:,:,:,None,None,:]
    az=np.rint(np.arctan2(normal[...,2],normal[...,1])*(4096./tau))%4096
    nx=np.rint((normal[...,0]+1.)*2047.5)
    sites[...,3]=(nx*4096.+az)[:,:,:,None,None]
    sites[...,4:7]=np.einsum('hwk,ijukd->ijuhwd',ray,frame)
    sites[...,7]=alpha
    return sites

def directions(N):
    q=(np.arange(N)+.5)*2/N-1
    x,y=np.meshgrid(q,q)
    a=.5*(x+y);b=.5*(y-x)
    ray=np.stack((a,b,1.-abs(a)-abs(b)),2)
    ray/=np.linalg.norm(ray,axis=2,keepdims=True)
    # A small tilt margin covers the leading edge and changes of twist.
    pad=.31
    z=ray[:,:,2]
    ray*=(pad*z+np.sqrt(1.-pad*pad*(1-z*z)))[:,:,None]
    ray[:,:,2]-=pad
    return ray

def probes(row,geo,opt):
    U,V,N=opt.chord,opt.span,opt.width
    A=opt.phases if row['moving'] else opt.phases//2
    n=row['count'] if row['moving'] else row['count']//2
    panels=np.floor((np.arange(A)+.5)*n/A)
    angle=panels*row['taper'][2]
    c,s=np.cos(angle)[:,None,None],np.sin(angle)[:,None,None]
    def turn(p):
        x,y,z=p.transpose(2,0,1)
        return np.stack((x+np.zeros_like(c),y*c-z*s,z*c+y*s),-1)
    ray=directions(N)
    scans=[]
    for side in (-1,1):
        p,normal=map(turn,attach(row,side,geo,U,V))
        radius=p.copy()
        radius[:,:,:,0]=0.
        radius/=np.linalg.norm(radius,axis=-1,keepdims=True)
        axis=np.cross([1,0,0],radius)
        axis[:,:,:,0]=-row['taper'][3]*row['slope']
        axis*=side/math.hypot(row['slope'],1.)
        frame=np.stack((np.cross(radius,axis),radius,axis),-2)
        sites=lit_directions(p,normal,frame,ray,(row["rough"]*opt.spread)**2)
        scans.append(sites)
    return np.stack(scans).reshape(-1,8)

def solve(opt):
    geo=st.geometry('37')[0]
    surface=None if opt.drum else geometry(geo)
    scene=st.setup('37')
    assert len(scene[1])==6
    U,V,A,N=opt.chord,opt.span,opt.phases,opt.width
    assert A%2==0 and A<=30 and U>=2 and V>=2
    table={}
    total=0
    queue=[]
    for j,row in enumerate(rows()):
        if not row['moving']:continue
        if opt.pilot and not row['name'].startswith(('IPC','HPC')):continue
        name=row['name']
        if opt.drum:name=name.replace('Rotor blades','Disc, dovetails and seal lands')
        table[name]=[row['profile'],row['taper'],[total,A,row['slope'],float(row['hot'])]]
        row['entry']=name
        total+=(1 if opt.drum else 2)*A*V
        queue.append(row)
    tiles=256//N
    depth=math.ceil(total/(tiles*tiles))*U
    print('Texture',tiles*N,tiles*N,depth,'live sites',total*U,'directions',N*N,flush=True)
    assert depth<=256
    env='test' if opt.pilot else 'all'
    mode='drum' if opt.drum else 'foil'
    folder=st.work/mode/f'{env}-{U}-{V}-{A}-{N}-{opt.samples}-{opt.direct}-{opt.bounces}-{opt.spread}'
    folder.mkdir(exist_ok=True,parents=True)
    jobs=[]
    for i,row in enumerate(queue):
        path=folder/f'field-{i}'
        if path.with_suffix('.samples').exists() and not opt.fresh:continue
        points=drum(row,opt) if opt.drum else probes(row,surface,opt)
        with path.with_suffix('.rig').open('wb') as f:
            np.array([len(points),len(scene[1]),len(scene[2]),24,opt.samples,opt.bounces,opt.direct,9],'<u4').tofile(f)
            for arr in (*scene,points):arr.tofile(f)
        jobs.append(str(path.relative_to(st.work)))
    if jobs:st.source.trace(geo,jobs)
    atlas=np.zeros((depth,tiles*N,tiles*N,3),np.uint8)
    for i,row in enumerate(queue):
        path=folder/f'field-{i}.samples'
        data=np.fromfile(path,'<f4').reshape(-1,20)
        normalizer=data[:,7:8]
        assert np.isfinite(data).all() and (normalizer>.08).all(),(i,normalizer.min())
        L=(data[:,:3]+data[:,8:11])/normalizer
        # The source energy may exceed daylight white. Interpolate in log
        # space and store two opponent channels for warm and cool metal.
        m=L.mean(1)
        colour=L/(m[:,None]+.00001)
        encoded=np.zeros_like(L,'B')
        encoded[:,0]=np.clip(np.rint(np.log2(1+m*32)*26),0,255)
        encoded[:,1]=np.clip(64+np.rint((colour[:,0]-colour[:,2])*41),0,255)
        encoded[:,2]=np.clip(64+np.rint((colour[:,1]-1)*92),0,255)
        block=encoded.reshape(-1,U,N,N,3)
        start=table[row['entry']][-1][0]
        for q,pixels in enumerate(block):
            k=q+start
            x,y,z=k%tiles*N,(k//tiles%tiles)*N,k//(tiles*tiles)*U
            atlas[z:z+U,y:y+N,x:x+N,:]=pixels
    raw=atlas.transpose(3,0,1,2).copy()
    raw[:,:,:,1:]-=raw[:,:,:,:-1]
    out=Path(opt.folder)
    out.mkdir(exist_ok=True,parents=True)
    packed=publish(out,'exhibit-'+mode+'-37',zlib.compress(raw.tobytes(),6))
    packed.update(chord=U,span=V,width=N,tiles=tiles,depth=depth,rows=table,
                  samples=opt.samples,direct=opt.direct,bounces=opt.bounces,spread=opt.spread)
    (st.source.data/opt.registry).write_text(json.dumps(packed,indent=2)+'\n')
    print('Packed',len(table),'rows',packed['bytes'],'bytes',flush=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--chord',type=int,default=6)
    args.add_argument('--span',type=int,default=7)
    args.add_argument('--phases',type=int,default=18)
    args.add_argument('--width',type=int,default=18)
    args.add_argument('--samples',type=int,default=384)
    args.add_argument('--direct',type=int,default=128)
    args.add_argument('--bounces',type=int,default=5)
    args.add_argument('--spread',type=float,default=.85)
    args.add_argument('--pilot',action='store_true')
    args.add_argument('--drum',action='store_true')
    args.add_argument('--folder',default='build/exhibit-light/Atlas')
    args.add_argument('--registry')
    args.add_argument('--fresh',action='store_true')
    os.environ['A380_LIGHT_TRANSPORT']='study'
    opt=args.parse_args()
    if not opt.registry:opt.registry='drums.json' if opt.drum else 'foils.json'
    solve(opt)
