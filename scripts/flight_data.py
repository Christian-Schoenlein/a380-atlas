"""Read the flight companion, extracting only additions to the parked geometry.

The airborne poses are ordinary glTF placements at the shutter centre.
The interactive book reuses every shared part and all 509 fitted seats.
"""
import bpy,json,sys,os
from pathlib import Path
from collections import Counter
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
os.chdir(root)
from portable import Asset,pose,prop
from gltf_read import File
from mathutils import Matrix

catalogue=json.loads(Path('build/catalogue.json').read_text())
items=catalogue['items']
main=catalogue['scenes']['01']['items']
byname={items[j]['name']:j for j in main}
scenes=sorted(bpy.data.scenes,key=lambda x:x.name)
assert len(scenes)==3 and scenes[0].name=='01   Cruise'
s=scenes[0]
bpy.context.window.scene=s
s.frame_set(1)
bpy.context.view_layer.update()
for lib in bpy.data.libraries:
    assert not lib.is_missing and Path(bpy.path.abspath(lib.filepath)).is_file(),lib.filepath
    assert lib.filepath.startswith('//'),lib.filepath
for image in bpy.data.images:
    if image.users and image.source=='FILE':assert image.packed_file and not image.is_missing,image.name
for ob in s.objects:
    if ob.type=='MESH':assert not ob.is_missing and not ob.data.is_missing
superposed=Asset('build/flight.glb','A380 • Airborne parts')
lookup={}
# Some source objects themselves are not linked back in, only their data
# blocks. Mesh names are unique in the parked binary. Never key a local
# warped wing by name, as it deliberately preserves its display label.
basefile=File('output/A380-841.glb')
mapping={m['name']:i for i,m in enumerate(basefile.meshes)}
assert len(mapping)==len(basefile.meshes)
source_mesh={m:mapping[m.name] for m in bpy.data.meshes if m.library and m.name in mapping}
for data,i in source_mesh.items():
    expected=sum(basefile.acc[p['indices']]['count']//3 for p in basefile.meshes[i]['primitives'])
    assert len(data.loop_triangles)==expected,(data.name,i,expected)
coverage=Counter()
records=[]
def part(ob,path):
    assert ob not in lookup
    raw=ob.get('Source object',ob.name)
    base=byname.get(raw)
    matrix=pose(ob.matrix_world)
    record=dict(name=ob.name,path=path)
    if base is not None and not ob.name.startswith(('WU–','BU–','NU • ')):
        record['path']=items[base]['path']
    if ob.library:
        assert base is not None and raw==ob.name
        a=np.array(matrix or Matrix.Identity(4)).flatten()
        b=np.array(items[base].get('matrix') or Matrix.Identity(4)).flatten()
        assert np.allclose(a,b,rtol=0,atol=.000001),ob.name
        record={'original':base}
        coverage['unchanged']+=1
    else:
        if matrix is not None:record['matrix']=matrix
        meta=prop(ob)
        if meta:record['props']=meta
        if ob.data in source_mesh:
            record['shared']=source_mesh[ob.data]
            coverage['repositioned']+=1
        else:
            superposed.insert(ob,ob.name,matrix,0)
            record['mesh']=superposed.meshes[ob.data]
            coverage['local']+=1
    lookup[ob]=len(records)
    records.append(record)

def enter(c,path):
    for ob in c.objects:
        if ob.type=='MESH':part(ob,path)
    for child in c.children:enter(child,path+[child.name])
for c in s.collection.children:
    enter(c,[c.name] if c.name[:2] in ('02','03') else [])
assert all('original' in r or r['path'] for r in records)
assert len(lookup)==len([o for o in s.objects if o.type=='MESH'])
superposed.write()
stats=dict(placed=len(lookup),unique=len(set(o.data for o in lookup)),
           triangles=sum(len(o.data.loop_triangles) for o in lookup),
           unique_triangles=sum(len(m.loop_triangles) for m in set(o.data for o in lookup)))
print('Airborne',stats,dict(coverage),flush=True)
memo={}
shows={}
for k,sc in enumerate(scenes,24):
    bpy.context.window.scene=sc
    sc.frame_set(1)
    bpy.context.view_layer.update()
    refs=sorted(lookup[o] for o in sc.objects if o.type=='MESH')
    assert len(set(refs))==len(refs)
    assert sum('seat_id' in o for o in sc.objects)==509
    assert sum('Tyre station' in o or ('NU • ' in o.name and 'Radial tyre' in o.name) for o in sc.objects)==22
    cameras=[]
    for mr in sorted(sc.timeline_markers,key=lambda m:m.frame):
        sc.frame_set(mr.frame)
        camera=mr.camera
        lens=camera.data
        assert sc.camera==camera and mr.frame==len(cameras)+1
        assert abs(sc.view_settings.exposure-camera['exposure'])<.0001,(mr.frame,camera.name)
        name=camera.name.split('•')[-1].strip()
        cameras.append(dict(name=name,frame=mr.frame,world=pose(camera.matrix_world),
            focus=list(camera['focus']),lens=lens.lens,ortho=0.,sx=lens.shift_x,sy=lens.shift_y,ev=camera['exposure']))
    assert len(cameras)==sc.frame_end
    print(k,sc.name,len(refs),'objects',len(cameras),'views',flush=True)
    shows[str(k)]=dict(items=refs,title=sc.name[5:],cameras=cameras)
    memo[sc.name]=[dict(name=d['name'],frame=d['frame'],ev=d['ev']) for d in cameras]
bpy.context.window.scene=s
s.frame_set(1)
bpy.context.view_layer.update()
assert shows['24']['items']==shows['25']['items']
assert len(shows['24']['items'])>len(shows['26']['items'])
metadata=dict(items=records,scenes=shows,counts=stats,meshes=len(superposed.meshes),triangles=superposed.tris)
Path('build/flight.json').write_text(json.dumps(metadata,ensure_ascii=False,separators=(',',':'),allow_nan=False))
if Path(bpy.data.filepath).parent==root/'output':
    (root/'output/In flight.json').write_text(json.dumps(memo,ensure_ascii=False,indent=2))
print('All camera bindings, reference transforms, doors and links passed.',flush=True)
