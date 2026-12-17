"""Read the actual exported file and check rigid and deformed parts versus Blender."""
from pathlib import Path
from collections import Counter
import math,sys,os,json
import numpy as np
from scipy.spatial.transform import Rotation
from gltf_read import File
os.chdir(Path(__file__).resolve().parents[1])
prefix=os.getenv('FLY_DATA','build/flight50')
dest=Path(os.getenv('FLY_GLB','output/Portable/Departure.glb'))
study=json.loads(Path(prefix+'.json').read_text())
raw=np.load(prefix+'.npz')
file=File(dest)
doc=file.doc
mapping=json.loads(Path(prefix+'-map.json').read_text())
nodes=doc['nodes'];records=study['items']
assert len(mapping)==len(records)==len(set(mapping))
assert len(doc['cameras'])==len(study['cameras'])==14
assert len(doc['animations'])==1
animation=doc['animations'][0]
samples=animation['samplers']
channels={(c['target']['node'],c['target']['path']):samples[c['sampler']]for c in animation['channels']}
assert len(channels)==len(animation['channels'])
parents={j:i for i,n in enumerate(nodes)for j in n.get('children',[])}
frames=raw['checks']
times=((frames-1)/study['fps']).astype('f')
for j,(i,row)in enumerate(zip(mapping,records)):
    node=nodes[i]
    if row['parent']>=0:assert parents[i]==mapping[row['parent']]
    assert node['name']==row['name']
    if 'mesh'in row:
        assert sum(file.acc[p['indices']]['count']//3 for p in file.meshes[node['mesh']]['primitives'])==row['triangles']
classes=Counter(n.get('extras',{}).get('travel_class')for n in nodes if n.get('extras',{}).get('seat_id'))
assert classes==dict(First=8,Business=78,**{'Premium Economy':52},Economy=371)
def value(i,key,default):
    spec=channels.get((i,key))
    if spec is None:
        z=np.array(nodes[i].get(key,default),dtype='d')
        return np.broadcast_to(z,(len(times),len(default)))
    t=file.get(spec['input']);v=file.get(spec['output']).reshape((len(t),-1))
    assert np.isclose(t[-1],study['frames']/study['fps']) and np.isclose(t[0],0.)
    assert np.all(t[:-1]<t[1:]) and np.isfinite(v).all()
    if spec.get('interpolation')=='STEP':
        k=np.searchsorted(t,times,side='right')-1
    else:
        k=np.searchsorted(t,times)
        assert np.array_equal(t[k],times)
    return v[k].astype('d')
truth=raw['truth'];hidden=raw['invisible']
world=np.zeros_like(truth,dtype='d')
visibility=np.zeros(hidden.shape,dtype='bool')
for j,(i,row) in enumerate(zip(mapping,records)):
    nd=nodes[i]
    if 'matrix'in nd:
        local=np.array(nd['matrix']).reshape(4,4).T
    else:
        q=value(i,'rotation',[0,0,0,1])
        scale=value(i,'scale',[1,1,1])
        local=np.tile(np.eye(4),(len(times),1,1))
        local[:,:3,3]=value(i,'translation',[0,0,0])
        local[:,:3,:3]=Rotation.from_quat(q).as_matrix()*scale[:,None,:]
        visibility[:,j]=np.max(abs(scale),1)<.00001
    parent=row['parent']
    if parent<0:world[:,j]=local
    else:
        world[:,j]=world[:,parent]@local
        visibility[:,j]|=visibility[:,parent]
assert not (hidden!=visibility).any(),np.argwhere(hidden!=visibility)[:12]
err=np.max(np.abs(world-truth),axis=(2,3))
err[hidden]=0.
i,j=np.unravel_index(err.argmax(),err.shape)
report=dict(nodes=len(records),native_samples=len(frames),visibility_checks=err.size,
            visible_transforms=int((~hidden).sum()),peak_matrix_error=float(err.max()),part=records[j]['name'],
            when=int(frames[i]),classes=classes,meshes=len(file.meshes),cameras=len(doc['cameras']))
print('Visibility and transforms',report,flush=True)
assert err.max()<.00018
ref=raw['probes'].astype('d')
peak=0.;start=0;worst=None;count=0
for js,probe in study['probes'].items():
    j=int(js);index=mapping[j]
    mesh=file.meshes[nodes[index]['mesh']]
    z=mesh.get('weights',[])
    weights=value(index,'weights',z)
    local=np.zeros((len(frames),len(probe),3))
    for k in set(p for p,v in probe):
        block=mesh['primitives'][k]
        offsets=[u for u,(p,v)in enumerate(probe)if p==k]
        v=[probe[u][1] for u in offsets]
        rest=file.get(block['attributes']['POSITION'])[v].astype('d')
        local[:,offsets,:]=rest
        if z:
            delta=np.array([file.get(b['POSITION'])[v] for b in block['targets']],dtype='d')
            local[:,offsets,:]+=(weights@delta.reshape(len(z),-1)).reshape(len(frames),len(v),3)
    err=np.linalg.norm(local-ref[:,start:start+len(probe)],axis=2)
    err[hidden[:,j],:]=0.
    if float(err.max())>peak:
        i,k=np.unravel_index(err.argmax(),err.shape)
        peak=float(err.max())
        worst=(records[j]['name'],int(frames[i]),int(k))
    count+=int((~hidden[:,j]).sum())*len(probe);start+=len(probe)
assert start==ref.shape[1]
print('Evaluated',count,'vertex probes. Worst displacement',peak,'m at',worst,flush=True)
report.update(visible_vertex_probes=count,peak_displacement_m=peak,critical_probe=worst)
Path(prefix+'-verified.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
assert peak<.00012
print('Flight motion, mesh counts and deformed surfaces passed.',flush=True)
