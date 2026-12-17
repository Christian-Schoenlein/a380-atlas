"""Compare geometry across two separately generated Blender projects.

Run once per file with FINGERPRINT pointing at a different JSON destination.
The work is read-only. Digests are ordered by data rather than Blender session
IDs. They cover base meshes, loops, polygon boundaries, UVs and shape-key points.
"""
from pathlib import Path
import os,json,hashlib,time,sys
import bpy
import numpy as np
start=time.monotonic()
dest=Path(os.environ['FINGERPRINT'])
dest.parent.mkdir(exist_ok=True,parents=True)
def blob(h,array):
    h.update(str(array.dtype).encode()+b' '+str(array.size).encode()+b'\0')
    h.update(memoryview(array).cast('B'))
def prop(h,collection,name,n=1,dtype='<i4'):
    a=np.empty(len(collection)*n,dtype=dtype)
    if a.size:collection.foreach_get(name,a)
    if a.dtype.kind=='f':
        assert np.isfinite(a).all()
        a[a==0]=0
    blob(h,a)
    return a
def hashjson(a):
    return hashlib.sha256(json.dumps(a,separators=(',',':'),ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def points(ob):
    return np.asarray(ob.matrix_world).round(7).tolist()
def serial(q):
    return [int(q.frame),q.name,q.camera.name if q.camera else '']
assert not bpy.data.libraries
data=bpy.data
scenes=list(sorted(data.scenes,key=lambda s:s.name))
assert len(scenes)==50 and len(data.meshes)==4909
s=scenes[0]
bpy.context.window.scene=s
s.frame_set(1)
bpy.context.view_layer.update()
entries={}
totals=dict(meshes=0,vertices=0,faces=0,loops=0,uv_layers=0,shapes=0,shape_vertices=0)
for i,m in enumerate(data.meshes,1):
    top=hashlib.sha256();pos=hashlib.sha256();art=hashlib.sha256();rig=hashlib.sha256()
    prop(top,m.loops,'vertex_index')
    prop(top,m.polygons,'loop_start')
    prop(top,m.polygons,'loop_total')
    prop(top,m.edges,'vertices',2)
    vertices=prop(pos,m.vertices,'co',3,'<f4').reshape(-1,3)
    prop(art,m.polygons,'material_index')
    prop(art,m.polygons,'use_smooth',1,'?')
    for layer in m.uv_layers:prop(art,layer.data,'uv',2,'<f4')
    blocks=m.shape_keys.key_blocks if m.shape_keys else []
    for key in blocks:
        prop(rig,key.data,'co',3,'<f4')
        totals['shape_vertices']+=len(key.data)
    totals['meshes']+=1
    totals['vertices']+=len(m.vertices)
    totals['faces']+=len(m.polygons)
    totals['loops']+=len(m.loops)
    totals['uv_layers']+=len(m.uv_layers)
    totals['shapes']+=len(blocks)
    entries[m.name]={'v':len(m.vertices),'f':len(m.polygons),'l':len(m.loops),
        'tr':len(m.loops)-2*len(m.polygons),'kb':len(blocks),'uv':len(m.uv_layers),
        'topology':top.hexdigest(),'points':pos.hexdigest(),'surface':art.hexdigest(),
        'shape_keys':rig.hexdigest()}
    if not i%500:print(i,'of',len(data.meshes),flush=True)
camera_data={}
for scene in scenes:
    a=sorted((serial(m) for m in scene.timeline_markers))
    camera_data[scene.name]=[scene.frame_start,scene.frame_end,scene.render.fps,len(a),hashjson(a)]
seat_optics={}
for scene in scenes[28:32]:
    assert len(scene.timeline_markers)==509
    for m in scene.timeline_markers:
        eye=m.camera
        assert eye['Seated at']==m.name and eye.parent is None and not eye.constraints
        seat_optics[f'{scene.name[:2]}/{m.name}']=[m.frame,list(eye.location),list(eye.rotation_euler),
             eye.data.lens,eye.data.sensor_width,eye.data.shift_x,eye.data.shift_y,eye.data.clip_start]
assert len(seat_optics)==2036
placements={o.name:points(o) for o in s.objects if o.type=='MESH'}
artwork={}
for im in data.images:
    if im.packed_file:
        raw=im.packed_file.data
        artwork[im.name]=[len(raw),hashlib.sha256(raw).hexdigest()]
result={'version':bpy.app.version_string,'totals':totals,'meshes':entries,'images':artwork,
        'scenes':camera_data,'seat_optics':seat_optics,'placements':placements,'objects':len(data.objects)}
print('Geometry',totals,'packed images',len(artwork),'seconds',round(time.monotonic()-start,1),flush=True)
dest.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')))
print('Wrote',dest,flush=True)
