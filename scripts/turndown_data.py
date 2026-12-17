"""Only the added sleeping geometry and matching cameras for the offline viewer."""
import bpy,sys,os,json
from pathlib import Path
import numpy as np
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')];os.chdir(root)
from portable import Asset,pose
from berths import plan,pillow
import turndown as beds

sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert 46 in sc and 47 in sc
kinds={b.station:b for b in plan()}
markers={b.station:f for f,b in enumerate(plan(),17)}
g=Asset('build/turndown.glb','A380 • Full-length beds')
a=sc[46]
bpy.context.window.scene=a;a.frame_set(1)
bpy.context.view_layer.update()
extra=[];eyes={}
fixtures=['U • Closets, end walls & relief insignia','U • Gathered cabin dividers']
for o in sorted(a.objects,key=lambda o:o.name):
    if o.type!='MESH':continue
    berth=o.get('seat_id') if 'Bed axis, metres' in o else None
    if berth is None and not o.name.startswith('Night layout • '):continue
    if o.data not in g.meshes:g.insert(o,o.name,None,0)
    rec=dict(name=o.name,mesh=g.meshes[o.data],path=['Seats • Upper','Full-length beds']if berth else ['Cabin • Partitions and crew stations','Upper • after lights out'])
    matrix=pose(o.matrix_world)
    if matrix:rec['matrix']=matrix
    if berth:
        b=kinds[berth]
        rec['props']=dict(berth=berth,length=b.length,pair=b.pair)
        location,aim,lens=pillow(b)
        eyes[berth]=dict(eye=list(location),direction=list((Vector(aim)-Vector(location)).normalized()),
            lens=lens,index=len(extra),frame=markers[berth])
    extra.append(rec)
assert len(eyes)==86 and len(extra)==88
scenes={}
for k in (46,47):
    s=sc[k]
    bpy.context.window.scene=s
    cams=[]
    for i,m in enumerate(sorted(s.timeline_markers,key=lambda marker:marker.frame),1):
        s.frame_set(m.frame)
        assert s.camera==m.camera and s.camera.name.endswith(m.name)
        o=s.camera;d=o.data
        if i>16:
            rec=eyes[o['View from']]
            assert m.frame==rec['frame'] and np.allclose(rec['eye'],o.matrix_world.translation)
            assert np.allclose(rec['direction'],o.matrix_world.to_quaternion()@Vector((0,0,-1)),atol=.00001)
            continue
        cams.append(dict(name=m.name,frame=i,native=m.frame,world=pose(o.matrix_world),
            focus=list(o['focus']),ortho=0.,lens=d.lens,sx=d.shift_x,sy=d.shift_y,ev=o['exposure']))
    s.frame_set(1)
    scenes[str(k)]=dict(title=s.name[5:],cameras=cams)
    print(s.name,len(cams),'lenses',flush=True)
g.write()
meta=dict(items=extra,scenes=scenes,eyes=eyes,fixtures=fixtures,meshes=len(g.meshes),triangles=g.tris)
Path('build/turndown.json').write_text(json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False))
print(len(extra),'individual sleeping elements,',len(g.meshes),'unique meshes,',g.tris,'triangles',flush=True)
