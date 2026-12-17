"""Compare geometry between authored samples using the actual GLB animation.
The eight corner points bound the interpolation error over the whole mesh.
"""
from pathlib import Path
import bpy,numpy as np,sys,json,os
from mathutils import Quaternion,Vector,Matrix
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
os.chdir(root)
from gltf_read import File
from travel_check import activate,collect
s=next(x for x in bpy.data.scenes if x.name.startswith('43 '))
activate(s)
draft=os.getenv('TRAVEL_DRAFT')=='1'
file=File('build/trial-gear.glb' if draft else 'output/Portable/Landing gear.glb')
names=file.doc['nodes']
lookup={n['name']:i for i,n in enumerate(names) if 'mesh' in n}
anim=file.doc['animations'][0]
paths={}
for ref in anim['channels']:
    tag=ref['target']
    key=tag['node'],tag['path']
    frames=file.get(anim['samplers'][ref['sampler']]['output'])
    assert len(frames) in (481,961,1921,3841)
    paths[key]=frames[:len(frames)//2+1]
def build_track(i):
    n=names[i]
    total=max(len(paths.get((i,k),[])) for k in ('rotation','translation','scale'))
    rate=(total-1)//240
    def field(name):
        return paths.get((i,name),[n[name]]*total)
    rot=[Quaternion((q[3],*q[:3])).normalized() for q in field('rotation')]
    trans=[Vector(t) for t in field('translation')]
    stretch=[Vector(t) for t in field('scale')]
    def at(frame,sub):
        x=(frame+sub)*rate
        j=int(x)
        u=x-j
        t=trans[j].lerp(trans[j+1],u)
        r=rot[j].slerp(rot[j+1],u)
        a=stretch[j].lerp(stretch[j+1],u)
        return Matrix.LocRotScale(t,r,a)
    return at
gear=[o for o in collect(s) if (lookup[o.name],'translation') in paths or
        (lookup[o.name],'rotation') in paths or (lookup[o.name],'scale') in paths]
tracks=[build_track(lookup[o.name]) for o in gear]
corners=np.array([o.bound_box for o in gear],dtype='d')
errors=[]
subtimes=[(k+.5)/8 for k in range(8)]
for j in range(240):
    for sub in subtimes:
        s.frame_set(j+1,subframe=sub)
        target=np.asarray([o.matrix_world for o in gear],dtype='f8')
        predicted=np.asarray([f(j,sub) for f in tracks],dtype='f8')
        diff=predicted-target
        at=corners@np.swapaxes(diff[:,:3,:3],1,2)+diff[:,None,:3,3]
        errors.append(np.linalg.norm(at,axis=-1).max(axis=1))
p=np.stack(errors)
assert np.all(np.isfinite(p))
maximum=np.max(p,axis=0)
worst=np.argsort(maximum)[::-1]
labels=['all','tyres','leaves']
sets=[list(range(len(gear))),[i for i,o in enumerate(gear) if 'Gear tyre' in o],
      [i for i,o in enumerate(gear) if 'Gear leaf' in o]]
assert len(sets[1])==22 and len(sets[2])>=16
result={}
for label,ids in zip(labels,sets):
    sample=p[:,ids]
    row,column=np.unravel_index(sample.argmax(),sample.shape)
    entry=dict(affected=len(ids),intermediate_samples=len(p),mesh_poses=len(ids)*len(p),
               largest_mm=float(sample.max()*1000),p99_mm=float(np.quantile(sample,.99)*1000),
               object=gear[ids[column]].name,frame=float(1+row//len(subtimes)+subtimes[row%len(subtimes)]))
    result[label]=entry
    print(label,entry,flush=True)
for i in worst[:10]:
    print('Bounds',gear[i].name,round(float(maximum[i]*1000),6),'mm',flush=True)
Path('qa/gear-fractions'+('-trial' if draft else '')+'.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
assert maximum.max()<.00015
assert max(maximum[sets[1]])<.00012
print('Interpolated motion matches the native transform curves within the chosen tolerance.',flush=True)
