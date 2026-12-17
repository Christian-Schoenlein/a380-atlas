"""Capture the full-detail rig for portable animation in a fresh Blender process.

The animated GLB of scene 28 supplies the unchanged parts, native morphs and
STEP gates. Only the replacement geometry, added hierarchies, lights' physical
housings and the 12 fitted rotor transforms are needed from scene 49.
"""
from pathlib import Path
import math,sys,os,json,bpy,time
import numpy as np
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
from portable import Asset,prop
from gltf_read import File
import airliner as r
start=time.monotonic()
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
s=sc[49];a=sc[28]
ctx.window.scene=s
s.frame_set(1);ctx.view_layer.update()
path=os.getenv('RIG_DATA','build/installed')
original=File('output/Portable/A380-841 animated.glb')
alias=json.loads(Path('build/atlas-aliases.json').read_text())['28']
source={o['name']:a.objects[alias.get(o['name'],o['name'])] for o in original.doc['nodes']if 'mesh'in o}
assert len(source)==len(set(source.values()))==6098
carry={o:key for key,o in source.items() if o.name in s.objects}
stage={o for o in a.objects if o.type=='MESH'}-set(source.values())
assert len(stage)==6 and all(o in set(s.objects)for o in stage)
novel=[o for o in s.objects if o.type=='MESH'and o not in carry and o not in stage]
names={o.name for o in novel}
assert names.isdisjoint(set(carry.values())),list(names.intersection(carry.values()))[:8]
assert len(carry)+len(novel)+6==sum(1 for o in s.objects if o.type=='MESH')
print('Carried',len(carry),'prior mesh nodes,',len(novel),'additional,',len(stage),'excluded stage pieces',flush=True)
g=Asset(path+'.glb','Fitted engines and opening service panels')
nodes=[];lookup={};bodies=[]
def record(o):
    if o is None:return -1
    if o in lookup:return lookup[o]
    p=record(o.parent)
    i=len(nodes);lookup[o]=i;bodies.append(o)
    group=o.get('Rig system','engines')
    move=bool(o.constraints or o.animation_data and o.animation_data.drivers[:])
    data=dict(name=o.name,parent=p,group=group,animated=move)
    if o.type=='MESH':
        attrs=prop(o)
        # Keep the airframe keys, omit pointers and editor bookkeeping.
        for key in ('Source / 01','Source / 48'):attrs.pop(key,None)
        if attrs:data['props']=attrs
        if o.data not in g.meshes:g.insert(o,o.name,None,0)
        data['mesh']=g.meshes[o.data]
        assert not o.data.shape_keys
    else:assert o.type=='EMPTY',o.name
    nodes.append(data)
    return i
for o in novel:record(o)
g.write()
for o in bodies:
    if o.animation_data:
        for fc in o.animation_data.drivers:
            if fc.data_path=='hide_viewport':fc.mute=True;o.hide_viewport=False
s.frame_set(1);ctx.view_layer.update()

def matrix(b):return np.array([o.matrix_world for o in b],dtype='d')
parents=np.array([v['parent']for v in nodes])
animated=np.array([i for i,n in enumerate(nodes)if n['animated']])
lookup_a={i:j for j,i in enumerate(animated)}
sub=np.flatnonzero(parents>=0)
init=matrix(bodies)
local=init.copy();local[sub]=np.linalg.solve(init[parents[sub]],init[sub])
for i,node in enumerate(nodes):
    node['local']=local[i].T.reshape(-1).tolist()
    if i in lookup_a:node['channel']=lookup_a[i]
assert all(nodes[i]['group']==nodes[p]['group'] for i,p in enumerate(parents)if p!=-1)
moves=[bodies[i]for i in animated]
pairs=[(j,parents[i]) for j,i in enumerate(animated) if parents[i]>=0]
child=[j for j,_ in pairs]
previous=[bodies[p] for _,p in pairs]
def pose():
    x=matrix(moves)
    x[child]=np.linalg.solve(matrix(previous),x[child])
    return x,np.array([o.hide_render for o in moves],dtype='bool')
print('Hierarchy',len(nodes),'nodes',len(moves),'moving',Counter(nodes[i]['group']for i in animated),flush=True)
lenses=[]
for m in sorted(s.timeline_markers,key=lambda m:m.frame):
    cam=m.camera;d=cam.data
    lenses.append(dict(name=m.name,f=m.frame,eye=np.array(cam.matrix_world).T.ravel().tolist(),
        lens=d.lens,sensor=d.sensor_width,sx=d.shift_x,sy=d.shift_y))
meta=dict(carry=sorted(carry.values()),nodes=nodes,cameras=lenses,frames=s.frame_end,fps=s.render.fps,
          meshes=len(g.meshes),triangles=g.tris,added=len(novel))
Path(path+'.json').write_text(json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False))
if os.getenv('RIG_INDEX')=='1':sys.exit(0)

# Read the native animation after drivers and constraints. The entire body
# is independently checked at camera cuts and between them.
frames=s.frame_end
keep=set(range(1,frames+1,19))|{q.frame for q in s.timeline_markers}|{1,frames,1320}
truth=[];checks=[];seen=[];motion=[];hidden=[]
for f in range(1,frames+1):
    s.frame_set(f)
    x,h=pose();motion.append(x);hidden.append(h)
    if f in keep:
        truth.append(matrix(bodies).astype('f'))
        seen.append(np.array([o.hide_render for o in bodies],dtype='bool'))
        checks.append(f)
    if not f%300:print('Rig sampled',f,round(time.monotonic()-start,1),'s',flush=True)
s.frame_set(1)
controls=s.objects[r.MAIN];extra=s.objects[r.EXTRA]
controls[r.TRAVEL]=0.
params=list(s.objects[r.BRIDGE].keys())
opened=[];gates=[]
for f in range(193):
    # A full 8-second inspection loop. Each system can also play alone.
    u=.5-.5*math.cos(math.tau*f/192.)
    for key in params:(controls if key in controls else extra)[key]=u
    controls['Fan turns']=3.*f/192
    controls.update_tag();extra.update_tag();ctx.view_layer.update()
    x,h=pose();opened.append(x);gates.append(h)
np.savez(path+'.npz',motion=np.array(motion),hidden=np.array(hidden),opened=np.array(opened),gates=np.array(gates),
         checks=np.array(checks),world=np.array(truth),invisible=np.array(seen))
print('All',frames,'poses and',len(checks)*len(bodies),'absolute transforms recorded.',flush=True)
# Return to the neutral demonstration before extracting camera metadata.
for controller in (controls,extra):
    for k in controller.keys():
        controller[k]=float(controller.id_properties_ui(k).as_dict()['default'])
    controller.update_tag()
s.frame_set(1);ctx.view_layer.update()
