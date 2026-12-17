"""Export the entire A380 Atlas installation with 12 working rotor axes."""
import math,sys,os,json,bpy,numpy as np
from pathlib import Path
from mathutils import Matrix
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
from portable import Asset,pose
from section_check import ship,inspect
from trent_display import SPEED,SHORT,LENGTH

sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert 42 in sc and not bpy.data.libraries[:]
s=sc[42]
bpy.context.window.scene=s
s.frame_set(1)
bpy.context.view_layer.update()
file=Path(os.getenv('FULL_GLB','output/A380 Atlas.glb'))
info=inspect(s)
g=Asset(file,'A380 Atlas • D-AIMK')
nodes=g.doc['nodes']
def channel(values,dim):
    values=np.asarray(values,dtype='f')
    d=dict(bufferView=g.chunk(np.ascontiguousarray(values)),componentType=5126,count=len(values),type=dim)
    if dim=='SCALAR':
        d['min']=[float(values.min())]
        d['max']=[float(values.max())]
    return g.add('accessors',d)
def group(name,parent=0,**more):
    i=g.add('nodes',dict(name=name,children=[],**more))
    nodes[parent]['children'].append(i)
    return i
def visit(c,parent):
    if c.name.startswith(('Studio','Views','42   Views','970 • Manual rotation')):return
    if not any(o.type=='MESH' for o in c.all_objects):return
    place=group(c.name,parent)
    for o in c.objects:
        if o.type!='MESH':continue
        if o.parent in axis:
            drive=axis[o.parent]
            g.insert(o,o.name.removeprefix('Running '),pose(o.matrix_basis),drive)
        else:g.insert(o,o.name,pose(o.matrix_world),place)
    for child in c.children:visit(child,place)

n=group('Trent 970 • Spooling assemblies')
clip={'name':'Twelve shafts • inspection speeds','channels':[],'samplers':[]}
rates={SHORT[q]:v for q,v in SPEED.items()}
time=np.arange(LENGTH+1,dtype=float)/24
samples=channel(time,'SCALAR')
samplers={}
for tag,v in rates.items():
    a=time*math.pi*v/(LENGTH/24)
    q=np.stack((np.sin(a),np.zeros_like(a),np.zeros_like(a),np.cos(a)),1)
    samplers[tag]=len(clip['samplers'])
    clip['samplers'].append(dict(input=samples,output=channel(q,'VEC4'),interpolation='LINEAR'))
axis={}
for base in [o for o in s.objects if o.type=='EMPTY' and o.get('Installation')]:
    parent=group(base.name,n,matrix=pose(base.matrix_world))
    for p in base.children:
        seat=group(p.name,parent)
        axis[p]=seat
        clip['channels'].append(dict(sampler=samplers[p['Spool']],target=dict(node=seat,path='rotation')))
assert len(axis)==12
g.doc['animations']=[clip]
for c in s.collection.children:visit(c,0)
assert len(g.meshes)==info['unique_meshes']
assert g.cnt==info['instances'] and g.total==info['triangles']
assert len({node['extras']['seat_id'] for node in nodes if 'seat_id' in node.get('extras',{})})==509
assert all(nodes[i].get('children') for i in axis.values())
cameras=group('Cameras • On board and outside')
g.doc['cameras']=[]
for m in sorted(sc[1].timeline_markers,key=lambda marker:marker.frame):
    o=m.camera;d=o.data
    spec={'name':o.name}
    if d.type=='PERSP':
        spec.update(type='perspective',perspective=dict(aspectRatio=40/23,yfov=2*math.atan(36*.575/(2*d.lens)),znear=d.clip_start,zfar=2000))
    elif d.type=='ORTHO':
        spec.update(type='orthographic',orthographic=dict(xmag=d.ortho_scale/2,ymag=d.ortho_scale*.575/2,znear=d.clip_start,zfar=2000))
    else:continue
    index=g.add('cameras',spec)
    child=g.add('nodes',dict(camera=index,matrix=pose(o.matrix_world),name=o.name,extras=dict(frame=m.frame)))
    nodes[cameras]['children'].append(child)
g.doc['asset']['extras']={'units':'metres','shaft_turns_per_8s':rates,'cameras':len(g.doc['cameras']),
  'model':'D-AIMK in the Lufthansa 509-place layout. Visual reconstruction. Illustrative shaft speeds.'}
g.write()
file.with_suffix('.json').write_text(json.dumps({**info,'camera_count':len(g.doc['cameras']),'rate':rates},ensure_ascii=False,indent=2)+'\n')
print('Wrote',file,len(axis),'driven shafts',len(g.doc['cameras']),'cameras',flush=True)
