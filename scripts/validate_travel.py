"""Compare every transform of the portable gear loop and web tracks to Blender."""
import os,json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from gltf_read import File
os.chdir(Path(__file__).resolve().parents[1])
trial=os.getenv('TRAVEL_DRAFT')=='1'
prefix='build/trial-' if trial else 'build/'
tracks=json.loads(Path(prefix+'travel.json').read_text())
rebuilt=File('build/trial-gear.glb' if trial else 'output/Portable/Landing gear.glb')
truth=np.load(prefix+'gear-poses.npz',allow_pickle=False)
names=truth['names'].tolist()
reference=truth['matrices']
poses=len(reference)
assert poses==tracks['frames']==241
clip,=rebuilt.doc['animations']
nodes=rebuilt.doc['nodes']
objects={x['name']:i for i,x in enumerate(nodes) if 'mesh' in x}
params={}
for row in clip['channels']:
    sid=row['sampler']
    sample=clip['samplers'][sid]
    t=rebuilt.get(sample['input'])
    value=rebuilt.get(sample['output'])
    rate=(len(t)-1)//480
    assert rate in (1,2,4,8) and len(value)==len(t)==480*rate+1
    assert np.allclose(t,np.arange(len(t))/(24*rate),rtol=0.,atol=.000001)
    assert np.array_equal(value[:240*rate+1],value[240*rate:][::-1])
    link=row['target']
    target=(link['node'],link['path'])
    assert target not in params
    params[target]=value[:240*rate+1:rate]
assert len(objects)==len(set(objects))
assert set(names)<=objects.keys()
items={v['name']:v for v in tracks['items'] if v.get('props',{}).get('system')}
def compose(t,r,s):
    m=np.empty((poses,4,4))
    m[:,:3,3]=t
    m[:,:3,:3]=np.broadcast_to(Rotation.from_quat(r).as_matrix(),(poses,3,3))*np.broadcast_to(s,(poses,3))[:,None,:]
    m[:,3,:]=[0,0,0,1]
    return m
def matrix(d):return np.array(d.get('matrix',np.eye(4).ravel())).reshape(4,4).T
stats={'glb':0.,'viewer':0.}
for i,name in enumerate(names):
    j=objects[name]
    n=nodes[j];v=items[name]
    if 'travel' in v['props']:
        a=compose(*[params.get((j,attr),n[attr]) for attr in ('translation','rotation','scale')])
        ar=np.array(tracks['tracks'][v['props']['travel']]).reshape(-1,10)
        ar=ar[::(len(ar)-1)//240]
        b=compose(ar[:,:3],ar[:,3:7],ar[:,7:10])
    else:
        a=matrix(n);b=matrix(v)
    for code,mat in (('glb',a),('viewer',b)):
        delta=np.abs(reference[:,i]-mat)
        err=float(delta.max())
        assert err<.00003,(name,code,err,np.unravel_index(delta.argmax(),delta.shape))
        stats[code]=max(err,stats[code])
assert len({i['mesh'] for i in nodes if 'mesh' in i})==len(rebuilt.meshes)
results=dict(frames=poses,parts=len(names),checked=len(names)*poses*2,largest_error=stats,
             tracks=len(tracks['tracks']),loop_seconds=20)
print(json.dumps(results,indent=2))
Path('qa/gear-motion'+('-trial' if trial else '')+'.json').write_text(json.dumps(results,indent=2))
