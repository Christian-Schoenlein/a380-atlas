"""Layer an optional second animation over the fitted, twelve-shaft export.
The 50 million placed triangles, normals, textures, materials and existing rotor
channels remain byte-for-byte identical. The file's default pose stays assembled.
"""
import json,numpy as np,sys,struct,os,math,argparse,copy
from pathlib import Path
from collections import defaultdict,Counter
from gltf_read import File
root=Path(__file__).resolve().parents[1]
os.chdir(root);sys.path[:0]=[str(root/'src')]
from separation import parts,progression,LENGTH,factor,assignments
cli=argparse.ArgumentParser()
cli.add_argument('--source',default='build/Atlas-airframe.glb',type=Path)
cli.add_argument('--out',default='build/Atlas-portable.glb',type=Path)
cli.add_argument('--layout',default='build/separation.json',type=Path)
args=cli.parse_args()
assert args.source.resolve()!=args.out.resolve()
source=File(args.source)
info=json.loads(args.source.with_suffix('.json').read_text())
study=json.loads(args.layout.read_text())
book=copy.deepcopy(source.doc)
assert len(book['animations'])==1 and len(book['cameras'])==80
assert len(book['animations'][0]['channels'])==12
nodes=book['nodes']
pieces=parts();groups,membership=assignments(pieces)
assert membership==study['membership'] and study['groups']==json.loads(json.dumps(groups))
lookup={o['name'].removeprefix('Running '):k for o,k in zip(pieces,membership)}
assert len(lookup)==4250
def add(table,value):
    i=len(book[table])
    book[table].append(value)
    return i

# Partition only mixed parents. A rotor, its local frame and the 102 mounted
# rotating pieces never change relative transform when they move as a unit.
targets={a['target']['node'] for a in book['animations'][0]['channels']}
def split(i):
    n=nodes[i]
    if 'mesh'in n:
        assert 'children' not in n
        return {lookup[n['name']]:i}
    if 'camera' in n:return {-1:i}
    sets=defaultdict(list)
    for k in n['children']:
        for block,child in split(k).items():sets[block].append(child)
    assert sets
    if len(sets)>1:
        assert i not in targets and set(n)=={'name','children'}
    out={}
    for j,(group,sub) in enumerate(sets.items()):
        root_node=add('nodes',dict(name=n['name']+' / '+groups[group]['code'])) if j else i
        nodes[root_node]['children']=sub
        out[group]=root_node
    return out
leaves=defaultdict(list)
for child in nodes[0]['children']:
    for k,item in split(child).items():leaves[k].append(item)
assert set(leaves)==set(range(len(groups)))|{-1}
cams,=leaves.pop(-1)
nodes[0]['children']=[]
offset=len(source.map)-source.offset
assert offset==book['buffers'][0]['byteLength'] and not offset%4
extra=bytearray()
def channel(data,kind):
    data=np.ascontiguousarray(data,dtype='<f4')
    assert np.isfinite(data).all()
    view=add('bufferViews',dict(buffer=0,byteOffset=offset+len(extra),byteLength=data.nbytes))
    extra.extend(data.tobytes())
    acc=dict(bufferView=view,componentType=5126,count=len(data),type=kind)
    if kind=='SCALAR':acc.update(min=[float(data.min())],max=[float(data.max())])
    return add('accessors',acc)
clip={'name':'Exploded assembly','samplers':[],'channels':[]}
time=channel(np.arange(LENGTH+1)/24.,'SCALAR')
for i,g in enumerate(groups):
    n=add('nodes',dict(name=f'45.{i+1:02}  '+g['title'],translation=[0.,0.,0.],
       children=leaves[i],extras={'assembly_id':i,'system':study['families'][g['family']],'assembly_code':g['code']}))
    nodes[0]['children'].append(n)
    ramps=np.array([factor(g,progression(1+(f+LENGTH//2)%LENGTH)) for f in range(LENGTH+1)])
    vectors=ramps[:,None]*g['delta']
    assert np.all(vectors[0]==0) and np.all(vectors[-1]==0)
    assert np.array_equal(vectors[192],g['delta'])
    values=channel(vectors,'VEC3')
    clip['samplers'].append(dict(input=time,output=values,interpolation='LINEAR'))
    clip['channels'].append(dict(sampler=i,target=dict(node=n,path='translation')))
nodes[0]['children'].append(cams)
book['animations'].append(clip)
book['buffers'][0]['byteLength']+=len(extra)
for shot in study['scenes']['45']['cameras'][:3]:
    # glTF has no lens shift. An orthographic displacement is equivalent.
    width=shot['ortho']
    assert width>0
    matrix=np.asarray(shot['world']).reshape(4,4).T
    matrix[:3,3]+=width*(shot['sx']*matrix[:3,0]+shot['sy']*matrix[:3,1])
    spec=dict(name=shot['name'],type='orthographic',orthographic=dict(xmag=width/2,ymag=width*.575/2,znear=.01,zfar=1400))
    k=add('cameras',spec)
    tag=add('nodes',dict(camera=k,name='45 • '+shot['name'],matrix=matrix.T.ravel().tolist(),extras={'study':'assembly'}))
    nodes[cams]['children'].append(tag)
book['asset']['extras'].update(cameras=len(book['cameras']),animation_2='16 s exploded study. Fully open at eight seconds. Offsets are for visual inspection only.')
json_chunk=json.dumps(book,allow_nan=False,ensure_ascii=False,separators=(',',':')).encode('utf-8')
json_chunk+=b' '*(-len(json_chunk)%4)
nbytes=offset+len(extra)
temp=args.out.with_suffix('.glb.partial')
with temp.open('wb') as f:
    f.write(struct.pack('<4sIIII',b'glTF',2,28+len(json_chunk)+nbytes,len(json_chunk),0x4e4f534a))
    f.write(json_chunk)
    f.write(struct.pack('<II',nbytes,0x004e4942))
    f.write(memoryview(source.map)[source.offset:])
    f.write(extra)
test=File(temp);nd=test.doc['nodes']
assert test.doc['meshes']==source.doc['meshes'] and test.doc['materials']==source.doc['materials']
assert test.doc['animations'][0]==source.doc['animations'][0]
assert len(test.doc['animations'])==2
positions={};seen=set();members={}
def audit(i,world,section=None):
    assert i not in seen;seen.add(i)
    o=nd[i]
    if 'matrix'in o:world=world@np.asarray(o['matrix']).reshape(4,4).T
    if 'assembly_id' in o.get('extras',{}):
        section=o['extras']['assembly_id']
    if 'mesh'in o:
        name=o['name']
        assert lookup[name]==section and name not in positions
        positions[name]=world
        members[name]=section
    for j in o.get('children',[]):audit(j,world,section)
seen.add(0)
for i in nd[0]['children']:audit(i,np.eye(4))
assert len(seen)==len(nd) and len(positions)==4250
prefix=[p['name'].removeprefix('Running ') for p in pieces]
reference=np.asarray([np.asarray(p.get('matrix',np.eye(4).ravel())).reshape(4,4).T for p in pieces])
actual=np.asarray([positions[n] for n in prefix])
diff=np.max(abs(reference-actual))
assert diff<.00003,diff
animation=test.doc['animations'][1]
verify=np.zeros((len(groups),LENGTH+1,3))
for ch in animation['channels']:
    sid=nd[ch['target']['node']]['extras']['assembly_id']
    s=animation['samplers'][ch['sampler']]
    assert np.max(abs(test.get(s['input'])-np.arange(LENGTH+1)/24))<1e-6
    verify[sid]=test.get(s['output'])
worst=0.
for f in range(LENGTH+1):
    p=progression(1+(f+LENGTH//2)%LENGTH)
    target=reference[:,:3,3]+np.asarray([factor(g,p)*np.asarray(g['delta']) for g in groups])[membership]
    meas=actual[:,:3,3]+verify[:,f,:][membership]
    worst=max(worst,float(np.max(abs(meas-target))))
assert worst<.000035
info.update(camera_count=len(test.doc['cameras']),assembly_groups=len(groups),assembly_layout=groups,clips=[a['name'] for a in test.doc['animations']])
temp.replace(args.out)
args.out.with_suffix('.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
print('Assembled and exploded GLB',args.out,len(positions),'meshes',len(groups),'blocks,',info['camera_count'],'cameras,',info['clips'])
print('Checked',len(positions)*(LENGTH+1),'placements, max discrepancy',worst,'m, base matrix',diff)
