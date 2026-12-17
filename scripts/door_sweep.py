"""Check the leaf motion at intermediate positions with real triangle intersections."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
sys.path.insert(0,str(src.parent/'src'))
from kinematics import transform
from mathutils import Matrix
import math
all_leaves={o['leaf_id'] for o in s.objects if 'leaf_id' in o}
keys=os.getenv('LEAVES',','.join(sorted(all_leaves))).split(',')
touches=defaultdict(list)
periphery=items('01   Fuselage')+items('02   Cabin liners')+items('09   Lower deck • freight & cabin crew rest')+items('Port • Body frames')+items('Starboard • Body frames')
panels=[o for o in periphery if any(t in o.name for t in ('Cut skin','One-piece','BULK','LD3','pallet','portal','sill','Body frame','frame','gasket'))]
for extra in ('Main • Cabin floor & side panels','Upper • Cabin floor & side panels','Cabin • Partitions and crew stations','Cabin • Lavatories','Service • Galleys','Stairs & flight deck approach'):
    panels.extend(items(extra))
def check(key,ratio):
    m=transform(key,ratio)
    for o in group:
        xyz,tri=moving[o]
        v=xyz@np.asarray(m)[:3,:3].T+np.asarray(m)[:3,3]
        a=BVHTree.FromPolygons(v.tolist(),tri.tolist(),all_triangles=True)
        bounds[o]=(v.min(0),v.max(0))
        for p in candidates:
            if not contains(o,p,epsilon=.00005):continue
            b,q,loop=tree(p)
            hits=a.overlap(b)
            if hits:
                ids=np.asarray(hits,np.int32)
                t=v[tri[ids[:,0]]]
                u=q[loop[ids[:,1]]]
                lo=np.maximum(t.min((0,1)),u.min((0,1)))
                hi=np.minimum(t.max((0,1)),u.max((0,1)))
                touches[key,o.name,p.name].append((round(float(ratio),3),len(hits),lo.astype(float).round(3).tolist(),hi.astype(float).round(3).tolist()))
steps=int(os.getenv('STEPS','12'))
for key in keys:
    group=[o for o in s.objects if o.get('leaf_id')==key]
    assert len(group)==2,(key,len(group))
    moving={o:tree(o)[1:] for o in group}
    candidates=[o for o in panels if o not in group]
    for ratio in np.linspace(0,1,steps+1):check(key,ratio)
    print('Checked',key,steps+1,'positions',flush=True)
for names,values in touches.items():
    print(' / '.join(names),[a[0] for a in values],values[len(values)//2],flush=True)
print('Components with contact',len(touches),flush=True)
if not os.getenv('REPORT_ONLY'):assert not touches
