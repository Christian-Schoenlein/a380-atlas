"""Independent check of the transverse vectors against the Blender edge domain.

Run on the linked A380 Sections.blend. This uses the polygon edges before
triangulation and never reads the exported glTF. The verifier then compares
those coordinates with the vertices of each drawing by source object.
"""
from pathlib import Path
import bpy,sys,os,json,math
import numpy as np
root=Path(__file__).resolve().parents[1]
os.chdir(root)
folder=Path(os.environ.get('LINES_FOLDER','build/native-cuts'))
data=json.loads((folder/'index.json').read_text())
dist=np.array([p['mm']*.001 for p in data['stations']])
s=bpy.context.scene
objects=[o for o in s.objects if o.type=='MESH'and o.library]
def name(o):
    return o['seat_id']+' · '+o['travel_class']if 'seat_id'in o else o.name
source={name(o):o for o in objects}
ids={n:i for i,(n,_)in enumerate(data['parts'])}
print('Linked',len(source),'tags',len(ids),'common',len(set(ids)&set(source)),flush=True)
if source.keys()!=ids.keys():
    print('Native only',sorted(source.keys()-ids.keys())[:11])
    print('Export only',sorted(ids.keys()-source.keys())[:11])
assert len(source)==4250 and set(source)==set(ids)
rays=[]
vertices=edges=0
for i,(n,_)in enumerate(data['parts']):
    if i%500==0:print('Source',i,'edges',edges,flush=True)
    obj=source[n]
    m=obj.data
    xyz=np.empty((len(m.vertices),3),dtype='f')
    m.vertices.foreach_get('co',xyz.ravel())
    matrix=np.asarray(obj.matrix_world,dtype=np.float64)
    p=xyz@matrix[:3,:3].T+matrix[:3,3]
    vertices+=len(p)
    pairs=np.empty((len(m.edges),2),dtype='i4')
    m.edges.foreach_get('vertices',pairs.ravel())
    edges+=len(pairs)
    # Search all native edge intervals. Exclude ambiguous end points by a
    # few micrometres so rounding either model cannot change the sidedness.
    ax=p[pairs[:,0],0]
    bx=p[pairs[:,1],0]
    lo=np.minimum(ax,bx)+.000008
    hi=np.maximum(ax,bx)-.000008
    a=np.searchsorted(dist,lo,'left')
    b=np.searchsorted(dist,hi,'right')
    lengths=np.maximum(0,b-a)
    count=int(lengths.sum())
    if not count:continue
    ix=np.repeat(np.arange(len(pairs)),lengths)
    at=a[ix]+np.arange(count)-(np.cumsum(lengths)-lengths)[ix]
    left=p[pairs[ix,0]];right=p[pairs[ix,1]]
    delta=right-left
    t=(dist[at]-left[:,0])/delta[:,0]
    hits=left[:,1:]+t[:,None]*delta[:,1:]
    slope=np.linalg.norm(delta[:,1:],axis=1)/np.abs(delta[:,0])
    rays.append(np.column_stack((at,np.full(count,i),-hits[:,0],hits[:,1],slope)))
points=np.vstack(rays)
assert np.isfinite(points).all()
dest=Path(os.environ.get('STATION_EDGES',folder/'native.npz'))
np.savez(dest,rays=points,vertices=vertices,edges=edges)
print('Independent native edges',edges,'intersections',len(points),'vertices',vertices,flush=True)
