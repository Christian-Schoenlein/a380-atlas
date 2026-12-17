"""Reopen the delivered assembly, measure every instance and check packed images."""
import bpy,numpy as np,sys,json,os
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
s=bpy.context.scene
if 'A380 • D-AIMK' in bpy.data.scenes:s=bpy.data.scenes['A380 • D-AIMK']
bpy.context.view_layer.update()
dirname=ROOT/'qa'/os.getenv("CHECK","review")
dirname.mkdir(exist_ok=True,parents=True)
packages={}; collections={};data={};used=set()
def scan(c,parents=()):
    names=parents+(c.name,)
    collections[c.name]=dict(path=names,direct=len(c.objects),objects=len(c.all_objects),children=[ch.name for ch in c.children])
    for ob in c.objects:
        o={'type':ob.type,'path':names,'data':ob.data.name if ob.data else None}
        if ob.type=='MESH':
            d=ob.data
            if d not in used:
                used.add(d)
                data[d.name]={'v':len(d.vertices),'ngon':len(d.polygons),'tri':len(d.loop_triangles),'mat':len(d.materials),'uv':bool(d.uv_layers)}
            xyz=np.empty(3*len(d.vertices),np.float32)
            d.vertices.foreach_get("co",xyz)
            m=np.asarray(ob.matrix_world,dtype=np.float32)
            xyz=xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]
            assert np.isfinite(xyz).all(),ob.name
            o.update(v=data[d.name]['v'],tri=data[d.name]['tri'],lo=xyz.min(0).round(5).tolist(),hi=xyz.max(0).round(5).tolist())
            if not names[0].startswith(('Studio','Views')):
                assert o['lo'][2]>-.001,(ob.name,o['lo'])
            for k in ('travel_class','seat_id','frame','Rib','apertures','nominal_litres','Painted fasteners','zone','Air outlets','leaf_id','door_id','flight_frame'):
                if k in ob:o[k]=ob[k]
        packages[ob.name]=o
    for ch in c.children:scan(ch,names)
for c in s.collection.children:scan(c)
obs=[o for o in packages.values() if o['type']=='MESH' and not o['path'][0].startswith(('Studio','Views'))]
unique=set(o['data'] for o in obs)
seats=[o for o in obs if 'seat_id' in o]
counts=Counter(o['travel_class'] for o in seats)
bbox=np.asarray([[o['lo'],o['hi']] for o in obs],float)
lo=bbox[:,0].min(axis=0);hi=bbox[:,1].max(axis=0)
for i,key in enumerate('XYZ'):
    print(key,'extrema',[(round(min(o[k][i]*d for o in obs)*d,6),min((o[k][i]*d,n) for n,o in packages.items() if o['type']=='MESH' and not o['path'][0].startswith(('Studio','Views')))[1]) for d,k in [(1,'lo'),(-1,'hi')]])
files=[im for im in bpy.data.images if im.source=='FILE' and im.users>0]
loose=[im.name for im in files if im.packed_file==None and im.name!='Render Result']
stats=dict(scene=s.name,dimensions=(hi-lo).round(5).tolist(),instances=len(obs),unique_meshes=len(unique),materials=len(bpy.data.materials),
           vertices=sum(o['v'] for o in obs),unique_vertices=sum(data[o]['v'] for o in unique),
           triangles=sum(o['tri'] for o in obs),unique_triangles=sum(data[o]['tri'] for o in unique),
           seats=counts,ids=len(set(o['seat_id'] for o in seats)),frames=sum('frame' in o for o in obs),
           ribs=sum('Rib' in o for o in obs),reservoirs=sum('nominal_litres' in o for o in obs),
           fasteners=sum(o.get('Painted fasteners',0) for o in obs),door_leaves=len(set(o['leaf_id'] for o in obs if 'leaf_id' in o)),
           zones=len(set(o['zone'] for o in obs if 'zone' in o)),grilles=sum(o.get('Air outlets',0) for o in obs),
           images=len(files),unpacked=loose,lights=sum(o['type']=='LIGHT' for o in packages.values()),cameras=len([o for o in packages.values() if o['type']=='CAMERA']))
print(json.dumps(stats,ensure_ascii=False))
for f,v in [('objects',packages),('collections',collections),('measurements',stats),('meshes',data)]:
    with open(dirname/(f+'.json'),'w') as stream:json.dump(v,stream,ensure_ascii=False,indent=2)
assert len(seats)==509 and stats['ids']==509 and sorted(counts.values())==[8,52,78,371]
assert stats['ribs']==98 and stats['frames']==162 and stats['reservoirs']==10
assert not loose,loose
print('STATUS   •   PASS')

