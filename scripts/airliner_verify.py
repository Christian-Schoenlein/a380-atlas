"""Re-read the exported binary rig and compare it to the native Blender motion.

Each motion channel is checked at all 1,800 frames. Camera cuts and a second
series of samples check absolute, hierarchical transforms back to model space.
This is separate from the source airframe, control-surface and cabin tests in
check_animation.py. No Blender installation is needed for either comparison.
"""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from gltf_read import File
import json,os,math

os.chdir(Path(__file__).resolve().parents[1])
prefix=os.getenv('RIG_DATA','build/installed')
dest=Path(os.getenv('AIRLINER_GLB','output/A380.glb'))
study=json.loads(Path(prefix+'.json').read_text())
mapping=json.loads(Path(prefix+'-map.json').read_text())
raw=np.load(prefix+'.npz')
file=File(dest)
old=File('output/Portable/A380-841 animated.glb')
doc=file.doc
st=study['nodes']
nodes=doc['nodes']
clips=doc['animations']
index=mapping['extra']
moved=[j for j,q in enumerate(st)if 'channel'in q]
gates={int(k):v for k,v in mapping['gates'].items()}
parent={i:j for j,n in enumerate(nodes)for i in n.get('children',[])}
assert len(parent)==len(nodes)-1 and len(index)==len(st)
assert len(clips)==19 and len(doc['cameras'])==39
assert sum('seat_id'in q.get('extras',{})for q in nodes)==509
assert doc['scenes'][0]['extras']['seats']==509
assert len(moved)>170 and len(gates)>0
assert all(nodes[v]['name']==st[i]['name']for i,v in enumerate(index))
for j,n in enumerate(st):
    p=n['parent']
    if p>=0:assert parent[gates.get(j,index[j])]==index[p]
    if j in gates:assert parent[index[j]]==gates[j]
    if 'mesh'in n:assert 'mesh'in nodes[index[j]]
cameras=[n for n in nodes if 'camera'in n]
for source,target in zip(study['cameras'],cameras):
    assert target['extras']['firstFrame']==source['f']
    assert np.abs(np.array(target['matrix'])-source['eye']).max()<1.e-6
    optics=doc['cameras'][target['camera']]['perspective']
    lens=source['sensor']/(2*math.tan(.5*optics['yfov'])*optics['aspectRatio'])
    assert abs(source['lens']-lens)<1.e-5
# Every carried primitive, weight and sampler from the earlier aircraft keeps
# its original byte stream. Check the curves of the individual clips as well
# as their default combined performance.
maps=[]
for j,clip in enumerate(clips):
    m={(e['target']['node'],e['target']['path']):clip['samplers'][e['sampler']]for e in clip['channels']}
    assert len(m)==len(clip['channels'])>0
    maps.append(m)
    for k in {q['input']for q in clip['samplers']}:
        times=file.get(k)
        assert np.isfinite(times).all() and np.all(np.diff(times)>0)
def match(a,b):
    assert (old.acc[a]['type'],old.acc[a]['count'])==(file.acc[b]['type'],file.acc[b]['count'])
    assert np.array_equal(old.get(a),file.get(b)),(a,b)
pairs=0
old_map={int(k):v for k,v in mapping['old'].items()}
for n,clip in enumerate(old.doc['animations']):
    if n==6:continue
    for q in clip['channels']:
        ob=q['target']['node']
        if ob not in old_map:continue
        curve=clip['samplers'][q['sampler']]
        b=maps[n][old_map[ob],q['target']['path']]
        assert curve.get('interpolation','LINEAR')==b.get('interpolation','LINEAR')
        match(curve['input'],b['input']);match(curve['output'],b['output'])
        pairs+=1
verified=set()
for k,v in old_map.items():
    obj=old.doc['nodes'][k];target=nodes[v]
    for q in ('name','scale','rotation','translation','matrix','weights'):
        assert obj.get(q)==target.get(q),(k,q)
    if 'mesh'not in obj:continue
    pair=(obj['mesh'],target['mesh'])
    if pair in verified:continue
    verified.add(pair)
    m1,m2=old.meshes[pair[0]],file.meshes[pair[1]]
    assert len(m1['primitives'])==len(m2['primitives'])
    for a,b in zip(m1['primitives'],m2['primitives']):
        match(a['indices'],b['indices'])
        for u,w in zip([a['attributes'],*a.get('targets',[])],[b['attributes'],*b.get('targets',[])]):
            assert u.keys()==w.keys()
            for h in u:match(u[h],w[h])
print(len(verified),'geometry blocks and',pairs,'carried curves match original source data',flush=True)
def sample(clip,node,path,t,default):
    spec=maps[clip].get((node,path))
    if spec is None:return np.broadcast_to(np.array(nodes[node].get(path,default),dtype='d'),(len(t),len(default)))
    x=file.get(spec['input']);y=file.get(spec['output']).astype('d')
    j=np.clip(np.searchsorted(x,t,side='right')-1,0,len(x)-1)
    if spec.get('interpolation')=='STEP':return y[j]
    k=np.minimum(j+1,len(x)-1)
    c=np.clip((t-x[j])/np.maximum(1.e-12,x[k]-x[j]),0.,1.)[:,None]
    left,right=y[j],y[k]
    if path=='rotation':
        dot=np.sum(left*right,axis=1,keepdims=True)
        right=np.where(dot<0,-right,right)
        a=np.arccos(np.clip(abs(dot),0.,1.))
        return left*(1-c)*np.sinc(a*(1-c)/np.pi)+right*c*np.sinc(a*c/np.pi)
    return left+(right-left)*c
def matrix(clip,node,t):
    if 'matrix'in nodes[node]:
        return np.broadcast_to(np.array(nodes[node]['matrix']).reshape(4,4).T,(len(t),4,4))
    q=sample(clip,node,'rotation',t,(0,0,0,1))
    s=sample(clip,node,'scale',t,(1,1,1))
    x=np.tile(np.eye(4),(len(t),1,1))
    x[:,:3,3]=sample(clip,node,'translation',t,(0,0,0))
    x[:,:3,:3]=Rotation.from_quat(q).as_matrix()*s[:,None,:]
    return x
def hidden(clip,i,t):
    if i not in gates:return np.zeros(len(t),dtype='bool')
    return sample(clip,gates[i],'scale',t,(1,1,1))[:,0]==0.
report=dict(title='A380-841 complete animated model',file=dest.name,cameras=len(cameras),
     mesh_objects=sum('mesh'in n for n in nodes),source_meshes=len(verified),
     source_channel_pairs=pairs,clips=len(clips),native_frames=study['frames'],
     driven_parts=len(moved),visibility_gates=len(gates))
checks=raw['checks']-1
full=raw['motion'];off=raw['hidden']
end=raw['opened'];shut=raw['gates']
relays={0:None,5:['engines'],6:['cowls'],14:['cowls','gear_service','nose_service','apu_service'],
        15:['nose_service'],16:['gear_service'],17:['apu_service'],18:['engines']}
methods=[]
absolute=np.empty((len(checks),len(st),4,4))
hides=np.zeros(absolute.shape[:2],dtype='bool')
for j,parts in relays.items():
    samples=full if j==0 else end
    flags=off if j==0 else shut
    t=(np.arange(len(samples))*(float(5/192) if j==5 else 1./24.)).astype('f')
    greatest=0.;which='';count=0;states=0
    for i,rec in enumerate(st):
        if j and rec['group']not in parts:continue
        key=rec.get('channel')
        if key is not None:
            m=matrix(j,index[i],t)
            v=hidden(j,i,t)
            assert np.array_equal(v,flags[:,key]),(j,rec['name'],np.where(v!=flags[:,key]))
            d=np.abs(m-samples[:,key]).max((1,2))
            error=float(d.max())
            if error>greatest:greatest=error;which=rec['name']
            count+=len(t)
            if i in gates:states+=len(t)
        if j==0:
            local=m[checks]if key is not None else matrix(0,index[i],t[checks])
            p=rec['parent']
            absolute[:,i]=local if p<0 else absolute[:,p]@local
            hides[:,i]=v[checks] if key is not None else False
    print(clips[j]['name'],count,'local samples. Worst',greatest,which,flush=True)
    assert greatest<.00003,(j,greatest,which)
    methods.append(dict(clip=clips[j]['name'],local_samples=count,visibility_samples=states,
                        peak_component_error=greatest,part=which))
delta=np.abs(absolute-raw['world']).max((2,3))
masks=np.flatnonzero([('mesh'in n)for n in st])
assert np.array_equal(hides[:,masks],raw['invisible'][:,masks])
i,k=np.unravel_index(delta.argmax(),delta.shape)
print('World',absolute.shape,'largest error',delta[i,k],st[k]['name'],'frame',checks[i]+1,flush=True)
assert delta[i,k]<.00010
report.update(comparisons=methods,absolute_samples=int(delta.size),
  max_world_component=float(delta.max()),worst_part=st[k]['name'],worst_frame=int(checks[i])+1,
  visibility_differences=0,total_local_samples=sum(q['local_samples'] for q in methods))
target=Path(os.getenv('RIG_COMPARE','output/Checks/Complete rig.json'))
target.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print('Binary aircraft agreement passed',target)
