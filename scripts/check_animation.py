"""Compare every driven component in the binary glTF to saved native poses."""
from pathlib import Path
import numpy as np,json,os
from collections import Counter
from functools import lru_cache
from scipy.spatial.transform import Rotation
from gltf_read import File
os.chdir(Path(__file__).resolve().parents[1])
a=File(os.getenv('ANIMATED','output/Portable/A380-841 animated.glb'))
motion=json.load(open('build/motion.json'))
c=json.load(open('build/catalogue.json'))
truth=np.load('build/poses.npz')
assert list(truth['names'])==[o['name'] for o in motion['items']]
world,show,wt=truth['world'],truth['show'],truth['weights']
query=(truth['frames']-1).astype('f')/24
nodes=a.doc['nodes']
par={i:j for j,n in enumerate(nodes) for i in n.get('children',[])}
mesh=[i for i,n in enumerate(nodes) if 'mesh' in n]
names=truth['names']
if os.getenv('RIG_DATA'):
    study=json.loads(Path(os.environ['RIG_DATA']+'.json').read_text())
    keep=set(study['carry'])
    assert len(mesh)==len(keep)+study['added'] and len(a.doc['animations'])==19
    which={nodes[i]['name']:i for i in mesh if nodes[i]['name'] in keep}
    assert len(keep)==len(which)
    cols=np.flatnonzero([key in keep for key in names])
    names=names[cols];index=[which[k]for k in names]
    world,show,wt=world[:,cols],show[:,cols],wt[:,cols]
else:
    assert len(mesh)==6098
    bad=set(motion['exclude'])
    live=[n for n in c['scenes']['01']['items'] if n not in bad]
    base=dict(zip(live,mesh));new=iter(mesh[len(live):])
    index=[next(new) if 'mesh' in e else base[e['base']] for e in motion['items']]
    assert all(nodes[i]['name']==o['name'] for i,o in zip(index,motion['items']))
    assert len(a.doc['animations'])==14
A=a.doc['animations'][0]
maps={}
for d in A['channels']:
    tar=d['target'];maps[(tar['node'],tar['path'])]=d['sampler']
@lru_cache(maxsize=None)
def curve(j):
    samp=A['samplers'][j]
    time=a.get(samp['input'])
    value=a.get(samp['output']).reshape((len(time),-1))
    idx=np.clip(np.searchsorted(time,query,side='right')-1,0,len(time)-1)
    if samp.get('interpolation')=='STEP':return value[idx]
    b=np.minimum(len(time)-1,idx+1)
    t=np.clip((query-time[idx])/np.maximum(1.e-10,time[b]-time[idx]),0,1)
    return value[idx]*(1-t[:,None])+value[b]*t[:,None]
def values(i,key,default):
    j=maps.get((i,key))
    if j is not None:return curve(j)
    return np.repeat(np.array([nodes[i].get(key,default)],dtype='f'),len(query),axis=0)
@lru_cache(maxsize=None)
def active(i):
    if i==0:return np.ones(len(query),bool)
    return active(par[i])&np.any(np.abs(values(i,'scale',[1]*3))>1.e-8,axis=1)
pred=np.zeros_like(world);pweights=np.zeros_like(wt);visible=np.empty_like(show)
for k,i in enumerate(index):
    n=nodes[i]
    if 'matrix' in n:
        pred[:,k]=np.array(n['matrix']).reshape(4,4).T
    else:
        pos=values(i,'translation',[0]*3)
        rot=values(i,'rotation',[0,0,0,1])
        size=values(i,'scale',[1]*3)
        pred[:,k,:3,:3]=Rotation.from_quat(rot).as_matrix()*size[:,None,:]
        pred[:,k,:3,3]=pos
        pred[:,k,3,3]=1
    w=a.meshes[n['mesh']].get('weights',[])
    if w:pweights[:,k,:len(w)]=values(i,'weights',w)
    visible[:,k]=active(par[i])
different=np.where(show!=visible)
examples=Counter(str(names[i]) for i in different[1])
print('Checked',len(index),'nodes',len(query),'frames',visible.sum(),'visible poses',len(different[0]),'gate mismatches',examples.most_common(6),flush=True)
d=show&visible
positions=np.linalg.norm(world[:,:,:3,3]-pred[:,:,:3,3],axis=2)
basis=np.abs(world[:,:,:3,:3]-pred[:,:,:3,:3]).max((2,3))
weight=np.abs(wt-pweights).max(axis=2)
frames=truth['frames']
for k,v in [('origin metres',positions),('matrix components',basis),('morph weight',weight)]:
    z=np.where(d,v,0)
    print(k,'median 99% max',np.quantile(v[d],[.5,.99,1]),'over .001',int((z>.001).sum()))
    for i in np.argsort(z.max(axis=0))[-5:][::-1]:
        t=np.argmax(z[:,i])
        print(f"  {frames[t]:4}  {names[i]:50} {z[t,i]:.7f}")
assert np.isfinite(pred).all() and np.isfinite(pweights).all()
assert not len(different[0])
assert positions[d].max()<.00002 and basis[d].max()<.00001 and weight[d].max()<.00001
if os.getenv('POSE_AUDIT'):
    audit=dict(animated=len(index),frames=len(query),placements=int(visible.sum()),visibility=int(len(different[0])),
               origin_metres=float(positions[d].max()),basis=float(basis[d].max()),morph_weights=float(weight[d].max()))
    Path(os.environ['POSE_AUDIT']).write_text(json.dumps(audit,indent=2)+'\n')
print('Animation comparison passed')
