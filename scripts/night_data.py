"""Read the overnight lamp, display and camera states from Blender.

Only pack the extra geometry here. Mesh placements and daylight materials
are kept once in the existing flight and parked asset streams.
"""
from pathlib import Path
import bpy,sys,os,json
from math import *
from mathutils import Vector
import numpy as np
from collections import defaultdict, Counter
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
os.chdir(root)
from portable import Asset,pose
from gltf_read import File
s=bpy.context.scene
assert s.name=='A380 • Night flight'
s.frame_set(1)
bpy.context.view_layer.update()
master=json.loads(Path('build/catalogue.json').read_text())
park=master['items']
cruise=json.loads(Path('build/flight.json').read_text())
def aircraft(name):
    if 'original' in name:return park[name['original']]
    return name
sources={aircraft(item)['name']:aircraft(item) for item in cruise['items']}
seen=set()
extra=[]
panels={}
lights=[]
paint=defaultdict(list)
dims=defaultdict(list)
geo=Asset('build/night.glb','A380 • Reading lenses and lamp rails')
tri=0
def output(l):
    n=l.name
    d=l.data
    if d.type=='SUN':return
    p=l.matrix_world.translation
    track=l.matrix_world.to_quaternion()@Vector((0,0,-1))
    value=dict(p=list(p),aim=list(track),power=d.energy,rgb=list(d.color),type=d.type,name=n)
    if d.type=='SPOT':
        value.update(half=d.spot_size*.5,edge=d.spot_blend,size=d.shadow_soft_size)
        if 'Aim' in l:value.update(target=list(l['Aim']))
        if 'Place' in l:value['seat']=l['Place']
    elif d.type=='AREA':
        value.update(size=d.size,height=d.size_y if d.shape=='RECTANGLE' else d.size,
                     across=list(l.matrix_world.to_quaternion()@Vector((1,0,0))))
    lights.append(value)

def world_panel(o,i):
    data=o.data
    verts={x for p in data.polygons if p.material_index==i for x in p.vertices}
    xyz=np.array([o.matrix_world@data.vertices[j].co for j in verts])
    if not len(xyz):return None
    centre=xyz.mean(axis=0)
    _,r,axes=np.linalg.svd(xyz-centre,full_matrices=False)
    normal=axes[-1]
    if normal[0]<0:normal=-normal
    return dict(p=centre.tolist(),aim=normal.tolist())
for o in s.objects:
    if o.type=='LIGHT':output(o)
    if o.type!='MESH':continue
    tri+=len(o.data.loop_triangles)
    n=o.get('Overnight source',o.name)
    if n in sources:
        assert n not in seen,n
        seen.add(n)
    else:
        record=dict(name=n)
        if n.startswith('Lens • '):
            record['path']=['Reading lights','Recessed lenses']
            record['on']=bool(o.color[3]>.005)
        elif 'Services 52' in n:
            record['path']=['Main • Headliners & overhead storage','Ceilings • M']
            record['shared']=sources[n[:-2]+'53']['mesh']
        else:
            assert n.startswith('First • Flower'),n
            record['path']=['Reading lights','First • Flowers']
        if (xf:=pose(o.matrix_world)) is not None:record['matrix']=xf
        if 'shared' not in record:
            geo.insert(o,o.name,xf,0)
            record['mesh']=geo.meshes[o.data]
        extra.append(record)
    for i,slot in enumerate(o.material_slots):
        if slot.link!='OBJECT' or not slot.material:continue
        material=slot.material
        original=o.data.materials[i].name
        shader=material.node_tree.nodes.get('Principled BSDF')
        if not shader:continue
        if material.name.startswith('IFE • '):
            choice=material.name.split(' • ')[1]
            panels[n]=choice
            if choice!='asleep':
                if geo2:=world_panel(o,i):
                    amount={'moon-clock':.032,'summit':.12,'north-atlantic':.061}[choice]
                    lights.append(dict(**geo2,name=n+' • Screen',power=amount,rgb=[.52,.68,1.],size=.297,height=.192,type='SCREEN'))
            continue
        emission=shader.inputs['Emission Color']
        val=shader.inputs['Emission Strength'].default_value
        rgb=np.array([1.]*3 if emission.is_linked else list(emission.default_value)[:3])*val
        paint[original].append(tuple(np.round(rgb,7)))
        if original=='Lamp • Quartz' or 'Cove light diffuser' in original:
            dims[n].append((original,rgb.tolist()))
assert set(sources)==seen,list(set(sources)-seen)[:8]
geo.write()
emissive={k:Counter(v).most_common(1)[0][0] for k,v in paint.items()}
cameras=[]
for mr in sorted(s.timeline_markers,key=lambda m:m.frame):
    s.frame_set(mr.frame)
    camera=mr.camera;lens=camera.data
    assert s.camera==camera
    name=camera.name.split('•')[-1].strip()
    cameras.append(dict(name=name,frame=mr.frame,world=pose(camera.matrix_world),focus=list(camera['focus']),
             lens=lens.lens,ortho=0.,sx=lens.shift_x,sy=lens.shift_y,ev=camera['exposure']))
s.frame_set(1)
output=dict(extensions=extra,meshes=len(geo.meshes),triangles=geo.tris,placed=tri,cameras=cameras,
        screens=panels,emissive=emissive,overrides=dims,lights=lights)
Path('build/night.json').write_text(json.dumps(output,ensure_ascii=False,separators=(',',':'),allow_nan=False))
if Path(bpy.data.filepath).parent==root/'output':
    (root/'output/Night flight.json').write_text(json.dumps({s.name:[{k:t[k] for k in ('name','frame','ev')} for t in cameras]},ensure_ascii=False,indent=2))
print('Night data',len(extra),'added pieces',geo.tris,'extra unique triangles',tri,'placed triangles')
print('Displays',dict(Counter(panels.values())))
print('Lights and panels',dict(Counter(x['type'] for x in lights)))
print('Cameras',len(cameras),'finishes',len(emissive),'object overrides',len(dims))
