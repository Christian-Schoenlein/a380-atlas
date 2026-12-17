"""Read the actual extremal vertices of the complete, closed parked model."""
import json,os
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from gltf_read import File
root=Path(__file__).resolve().parents[1]
os.chdir(root)
model=File('output/A380 Atlas.glb')
nodes=model.doc['nodes']
assert nodes[0]['rotation']==[-2**-.5,0,0,2**-.5]
extremes={};count=parts=0
def visit(idx,base):
    global count,parts
    n=nodes[idx]
    t=np.array(n.get('matrix',np.eye(4)),dtype='d').reshape(4,4).T.copy()
    if 'translation' in n:t[:3,3]=n['translation']
    if 'rotation' in n:t[:3,:3]=Rotation.from_quat(n['rotation']).as_matrix()
    if 'scale' in n:t[:3,:3]=t[:3,:3]@np.diag(n['scale'])
    pose=base@t
    if 'mesh' in n:
        parts+=1
        for primitive in model.meshes[n['mesh']]['primitives']:
            v=model.get(primitive['attributes']['POSITION'])
            count+=len(v)
            world=v@pose[:3,:3].T+pose[:3,3]
            for sign in (-1,1):
                indices=world.argmin(axis=0) if sign<0 else world.argmax(axis=0)
                for k,i in enumerate(indices):
                    old=extremes.get((k,sign))
                    if old is None or sign*(world[i,k]-old['point'][k])>0:
                        extremes[k,sign]={'point':world[i].tolist(),'name':n['name']}
    for child in n.get('children',[]):visit(child,pose)
for i in nodes[0]['children']:visit(i,np.eye(4))
assert parts==4250
descriptors={}
for a,key in enumerate(('Length','Span','Height')):
    l,h=extremes[a,-1],extremes[a,1]
    d=h['point'][a]-l['point'][a]
    assert abs(d-[72.73,79.75211,24.10][a])<.00002
    descriptors[key]=dict(axis=a,minimum=l,maximum=h,metres=d)
    print(key,round(d,6),l['name'],np.round(l['point'],4),h['name'],np.round(h['point'],4))
print(parts,'placements',count,'vertex records')
dst=Path('output/Checks');dst.mkdir(exist_ok=True,parents=True)
(dst/'Dimensions.json').write_text(json.dumps(descriptors,ensure_ascii=False,indent=2)+'\n')
