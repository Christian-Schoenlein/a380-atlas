"""Reduce sampled Blender transformations into rigid local animation tracks.
Verify the compressed keys on independent sensor readings and mixed inputs.
"""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
import json,os,math

def channels(x):
    basis=x[:,:3,:3]
    scale=np.linalg.norm(basis,axis=1)
    assert np.min(scale)>1.e-7
    scale[np.linalg.det(basis)<0,0]*=-1.
    r=basis/scale[:,None,:]
    rot=Rotation.from_matrix(r)
    delta=np.abs(rot.as_matrix()*scale[:,None,:]-basis).max()
    assert delta<.00005,('Non-rigid basis',delta)
    q=rot.as_quat()
    neg=(q[1:]*q[:-1]).sum(1)<0
    q[1:]*=(1.-2.*(np.cumsum(neg)%2))[:,None]
    return np.column_stack((x[:,:3,3],q,scale))

def curve(a,b,u):
    a,b,u=np.broadcast_arrays(a,b,np.asarray(u)[...,None])
    result=a+(b-a)*u
    x=a[...,3:7];y=b[...,3:7]
    dp=(x*y).sum(-1,keepdims=True)
    y=np.where(dp<0,-y,y)
    ang=np.arccos(np.clip(np.abs(dp),0,1.))
    t=u[...,0:1]
    result[...,3:7]=x*(1.-t)*np.sinc((1.-t)*ang/np.pi)+y*t*np.sinc(t*ang/np.pi)
    z=result[...,3:7]
    z/=np.linalg.norm(z,axis=-1,keepdims=True)
    return result

def simplify(t,data,tolerance=.000004):
    # Split at the worst scaled discrepancy until all measured poses fit.
    keep={0,len(t)-1}
    def split(i,j):
        if j<=i+1:return
        u=(t[i+1:j]-t[i])/(t[j]-t[i])
        x=curve(data[i],data[j],u)
        y=data[i+1:j]
        d=x-y
        d[:,3:7]=np.where((x[:,3:7]*y[:,3:7]).sum(1)[:,None]<0,x[:,3:7]+y[:,3:7],d[:,3:7])
        d[:,3:7]*=3.
        e=np.max(abs(d),axis=1);k=np.argmax(e)
        if e[k]<tolerance:return
        m=i+1+int(k)
        keep.add(m)
        split(i,m);split(m,j)
    split(0,len(t)-1)
    indices=sorted(keep)
    return np.column_stack((t[indices],data[indices])).round(9).reshape(-1).tolist()

def evaluate(track,params):
    v=np.asarray(track).reshape(-1,11)
    i=np.clip(np.searchsorted(v[:,0],params)-1,0,len(v)-2)
    lo=v[i];hi=v[i+1]
    u=(params-lo[:,0])/(hi[:,0]-lo[:,0])
    x=curve(lo[:,1:],hi[:,1:],u)
    out=np.tile(np.eye(4),(len(u),1,1))
    out[:,:3,3]=x[:,:3]
    out[:,:3,:3]=Rotation.from_quat(x[:,3:7]).as_matrix()*x[:,None,7:]
    return out

def reproduce(meta,inputs):
    # Inputs may differ on each mechanism at each sample. Parent transforms
    # are multiplied first, matching Blender's nested radar support gimbals.
    n=len(inputs)
    poses=np.empty((n,len(meta['nodes']),4,4))
    off=np.zeros(poses.shape[:2],dtype='bool')
    for i,rec in enumerate(meta['nodes']):
        if 'key'in rec:
            u=inputs[:,rec['key']]
            local=evaluate(rec['track'],u)
            if 'switches'in rec:
                for t,value in rec['switches']:off[u>=t-1.e-10,i]=bool(value)
        else:
            local=np.array(rec['local']).reshape((4,4)).T
            if 'off'in rec:off[:,i]=True
        p=rec['parent']
        poses[:,i]=local if p<0 else poses[:,p]@local
    return poses,off

def process(path):
    meta=json.loads(Path(path+'-raw.json').read_text())
    full=np.load(path+'-raw.npz')
    t=full['u'];p=full['matrix']
    count=0
    for i,r in enumerate(meta['nodes']):
        if 'key' in r:
            # A hinge may have a child expressed relative to the aircraft's
            # datum, 67 m from the pivot. Reduce angular error proportionally
            # so the child's matrix stays precise even in this distant frame.
            reach=max((np.linalg.norm(p[0,j,:3,3]) for j,v in enumerate(meta['nodes'])
                       if v['parent']==i),default=0.)
            tolerance=min(4.e-6,5.0e-5/max(reach,1.))
            r['track']=simplify(t,channels(p[:,i]),tolerance)
            count+=len(r['track'])//11
        parent=r['parent']
        if 'track'in r or (parent>=0 and meta['nodes'][parent].get('move')):
            r['move']=True
    args=full['arguments']
    world,off=reproduce(meta,args)
    want=full['actual'];hidden=full['hidden']
    rows=np.array([item['node']for item in meta['items']])
    def result(err):
        m=np.abs(err[:,rows,:3]).max((2,3))
        i,j=np.unravel_index(m.argmax(),m.shape)
        return float(m[i,j]),meta['nodes'][int(rows[j])]['name'],int(i)
    delta,part,frame=result(world-want)
    invisible=np.argwhere(off[:,rows]!=hidden[:,rows])
    print(count,'retained keys;',len(rows)*len(args),'full mechanism tests. Worst',delta,part,frame,'visibility differences',len(invisible),flush=True)
    if len(invisible):
        for i,j in invisible[:5]:
            x=meta['nodes'][rows[j]]
            print('Discrepancy',x['name'],x.get('switches'),args[i,x.get('key',0)])
    summary=dict(mechanisms=len(meta['channels']),placements=len(rows),total=meta['placed'],
        moving_meshes=sum(bool(meta['nodes'][j].get('move'))for j in rows),
        drives=sum('track'in o for o in meta['nodes']),keys=count,poses=len(args),
        comparisons=len(rows)*len(args),largest_component_error=delta,worst=part,
        visibility_errors=len(invisible))
    Path(path+'-audit.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
    assert delta<.00015 and not len(invisible),(delta,part,frame)
    Path(path+'.json').write_text(json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    # Column-major reference matrices match Matrix4.elements in Three.js. This
    # fixture is deliberately written from the native samples, before compression.
    tape=np.column_stack([args,hidden.astype(float),want.swapaxes(-1,-2).reshape(len(args),-1)])
    tape.astype('<f8').tofile(path+'-truth.bin')
    return meta
if __name__=='__main__':process(os.getenv('SHOP_DATA','build/workshop'))
