"""Check interfaces between the wing, body and nose installations on the assembled aircraft."""
from pathlib import Path
import bpy,sys,numpy as np,os
from collections import Counter,defaultdict
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from travel_check import activate,collect,ranges,log

s=next(s for s in bpy.data.scenes if s.name.startswith('43 '))
activate(s)
a=collect(s)
ranges(a,'NWB')
indices={key:np.asarray([i for i,o in enumerate(a) if o['Gear system']==key]) for key in 'BNW'}
corners=np.array([o.bound_box for o in a],dtype=np.float32)
meshes={}
def mesh(o):
    if o.data not in meshes:
        v=np.empty((len(o.data.vertices),3),dtype='f')
        o.data.vertices.foreach_get('co',v.ravel())
        t=np.empty((len(o.data.loop_triangles),3),dtype='i')
        o.data.loop_triangles.foreach_get('vertices',t.ravel())
        meshes[o.data]=(v,t.tolist())
    return meshes[o.data]

memo={}
def tree(i):
    o=a[i];m=world[i];signature=m.tobytes()
    if i not in memo or memo[i][0]!=signature:
        v,t=mesh(o)
        pts=v@m[:3,:3].T+m[:3,3]
        memo[i]=(signature,BVHTree.FromPolygons(pts.tolist(),t,all_triangles=True))
    return memo[i][1]
counts=Counter()
reported=defaultdict(list)
previous={}
tested=Counter()
step=int(os.getenv('STEP','1'))
slices=int(os.getenv('SUBSTEPS','1'))
assert slices>=1 and (slices==1 or step==1)
seq=sorted(set(range(1,242,step))|{1,40,41,90,121,172,196,201,222,241})
if slices>1:seq=[1+i/slices for i in range(240*slices+1)]
for f in seq:
    s.frame_set(int(f),subframe=f-int(f))
    world=np.stack([np.asarray(o.matrix_world,dtype='f') for o in a])
    pts=corners@np.transpose(world[:,:3,:3],(0,2,1))+world[:,None,:3,3]
    lo=pts.min(axis=1)
    hi=pts.max(axis=1)
    for k in ('NW','NB','WB'):
        x,y=(indices[i] for i in k)
        counts[k]+=len(x)*len(y)
        if np.any(hi[x].max(0)<lo[y].min(0)) or np.any(hi[y].max(0)<lo[x].min(0)):continue
        possible=np.all(hi[x,None]>=lo[y],2)&np.all(hi[y]>=lo[x,None],2)
        for ii,jj in np.argwhere(possible):
            i=x[ii];j=y[jj]
            key=i,j
            sig=world[i].tobytes()+world[j].tobytes()
            last=previous.get(key)
            if last is None or sig!=last[0]:
                axes=tree(i).overlap(tree(j))
                tested[k]+=1
                last=previous[key]=(sig,len(axes))
            if last[1]:reported[i,j].append((f,last[1]))
    if (f-1)%40==0:log('Gear interfaces',f,'bbox',sum(counts.values()),'BVH',sum(tested.values()),'overlaps',len(reported))
log('FRAMES',len(seq),'broad-phase pairs',dict(counts),'narrow-phase pairs',dict(tested))
for (i,j),frames in reported.items():
    log(a[i].name,'/',a[j].name,'frames',frames[0],frames[-1],'peak',max(frames,key=lambda q:q[1]))
assert not reported,len(reported)
log('Individual gear systems clear one another throughout the sampled motion.')
