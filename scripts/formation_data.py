"""Record the flying airframe, bent structures and actual Blender timeline.

Run in a fresh Blender instance after the in-flight study has passed its
mechanism tests. Only changing members are needed in the web geometry bank.
The complete binary export uses both banks, with ordinary glTF 2.0 animation.
"""
from pathlib import Path
import math,sys,os,time,json,bpy
from collections import Counter
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
from portable import Asset,array,pose,prop
import formation as n,flight_shapes
from mathutils import Matrix

path=os.getenv('FLY_DATA','build/flight50')
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
s=sc[50]
ctx.window.scene=s
s.frame_set(1);ctx.view_layer.update()
start=time.monotonic()
def log(*a):print(round(time.monotonic()-start,1),*a,flush=True)
def matrix(seq):return np.array([ob.matrix_world for ob in seq],dtype='d')
def index_names(c,p=()):
    for o in c.objects:
        if o not in folder:folder[o]=list(p)
    for child in c.children:index_names(child,(*p,child.name))
folder={}
index_names(s.collection)
ctl=s.objects[n.CTL];bus=s.objects[n.VALUES]
# Never remove markers from the reference scene. Only make switched parts
# eligible for evaluation behind the scenes during this non-saving export.
for o in s.objects:
    if 'Flight switch' in o:
        for fc in o.animation_data.drivers:
            if fc.data_path=='hide_viewport':fc.mute=True;o.hide_viewport=False
s.frame_set(1);ctx.view_layer.update()
entries=[];objects=[];idx={}
def record(o):
    if o in idx:return idx[o]
    if o.parent and ('Engine source'in o or 'Flight gear'in o or o.type=='EMPTY'):
        parent=record(o.parent)
    else:parent=-1
    j=len(entries);objects.append(o);idx[o]=j
    row=dict(name=o.name,parent=parent,path=folder[o])
    if 'Engine source'in o:row.update(group='engine',source=o['Engine source'])
    elif 'Flight gear'in o:row.update(group='gear',source=o['Flight gear'])
    elif 'Control source'in o or 'Bent from'in o or 'Lift source'in o:
        row.update(group='flight')
    elif o.type=='MESH':row.update(group='aircraft',source=o.get('Source object',o.name))
    else:row.update(group='joint')
    if 'Flight switch'in o:row.update(show=[o['Flight switch'],bool(o['Extended'])])
    if 'Flight shaft'in o:row.update(spool=o['Flight shaft'],engine=o['Engine'])
    if 'Flex station'in o:row['station']=float(o['Flex station'])
    attrs=prop(o)
    for label in ('Engine source','Flight gear','Control source','Bent from','Lift source','Source object','Flight switch','Extended'):
        attrs.pop(label,None)
    if attrs:row['props']=attrs
    entries.append(row)
    return j
for o in s.objects:
    if o.type=='MESH':record(o)
log('Hierarchy',Counter(x['group']for x in entries))
# Reduce the sample set to objects whose local frame is animated. A parent
# may still move an entire subtree, e.g. a pod or a steering axle.
driven=[];shifted=[];wkeys=[];slices={}
for j,o in enumerate(objects):
    q=entries[j]
    if o.type=='MESH'and o.data.shape_keys and o.data not in slices:
        blocks=o.data.shape_keys.key_blocks[1:]
        slices[o.data]=slice(len(wkeys),len(wkeys)+len(blocks))
        wkeys.extend(blocks)
    if 'show'in q:
        q['gate']=len(shifted);shifted.append(j)
    elif o.constraints or o.animation_data and o.animation_data.drivers[:]:
        q['animated']=len(driven);driven.append(j)
parents=np.array([e['parent']for e in entries])
sub=np.flatnonzero(parents>=0)
reference=matrix(objects)
rest=reference.copy()
rest[sub]=np.linalg.solve(reference[parents[sub]],reference[sub])
for e,v in zip(entries,rest):
    e['local']=v.T.ravel().tolist()
trajectories=[];hidden=[];shapes=[];checks=[];truth=[];switches=[]
frames=s.frame_end
keep=set(range(1,frames+1,7))|{q.frame for q in s.timeline_markers}|{1,frames,32,272}
cmd={k:[] for k in bus.keys()}
# Candidate vertices for independent truth measurements include an interior
# and a boundary point from each original mesh, sampled after all drivers.
probes={}
for j,o in enumerate(objects):
    if o.type=='MESH' and o.data.shape_keys:
        v=array(o.data.vertices,'co')
        probes[j]=np.unique(np.r_[v.argmin(0),v.argmax(0),np.arange(0,len(v),max(1,len(v)//7))]).tolist()
raw=[]
log('Tracks',len(driven),'driven',len(shifted),'gates',len(wkeys),'deformation keys')
for f in range(1,frames+1):
    s.frame_set(f)
    world=matrix(objects)
    local=world.copy()
    local[sub]=np.linalg.solve(world[parents[sub]],world[sub])
    trajectories.append(local[driven])
    shapes.append([k.value for k in wkeys])
    hidden.append([objects[j].hide_render for j in shifted])
    for key in cmd:cmd[key].append(float(bus[key]))
    if f in keep:
        truth.append(world.astype('f'))
        switches.append([o.hide_render for o in objects])
        dg=ctx.evaluated_depsgraph_get();row=[]
        for j,ids in probes.items():
            vertices=objects[j].evaluated_get(dg).data.vertices
            row.extend([tuple(vertices[i].co)for i in ids])
        raw.append(row)
        checks.append(f)
    if not f%96:log('Flight sampled',f)
s.frame_set(1);ctx.view_layer.update()
# Captured weights are the final evaluated slider values in Blender.
weights=np.asarray(shapes)
morph={m:weights[:,f]for m,f in slices.items()}
extra=flight_shapes.builder(Asset,array)(path+'-flex.glb','A380 • Flexible surfaces')
extra.prepare(morph)
for j,ids in probes.items():extra.lookup[objects[j].data]=dict.fromkeys(ids)
base=Asset(path+'-static.glb','A380 • Fitted components')
for j,(o,d) in enumerate(zip(objects,entries)):
    if o.type!='MESH':continue
    pack=extra if d['group']=='flight' else base
    if pack==base:assert not o.data.shape_keys,o.name
    if o.data not in pack.meshes:pack.insert(o,o.name,None,0)
    d['mesh']=pack.meshes[o.data]
    d['triangles']=len(o.data.loop_triangles)
    if (j+1)%500==0:log('Processed',j+1,'nodes')
extra.write();base.write()
columns=[];sl={}
for mesh,track in extra.result.items():
    sl[mesh]=(len(columns),track.shape[1])
    columns.extend(track.T)
for o,d in zip(objects,entries):
    if o.data in sl:d['shapes']=sl[o.data]
log('Shape channels',extra.counts,'estimated peak error',extra.maxbounds,'largest pack',max(v[1] for v in sl.values()))
np.savez(path+'.npz',tracks=np.array(trajectories),gates=np.array(hidden),weights=np.column_stack(columns),
    truth=np.array(truth),invisible=np.array(switches),checks=checks,probes=np.array(raw,dtype='f'))
stills=[25,78,118,156,194,249,282,336,375,410,442,470,515,557]
lenses=[]
for no,(marker,t) in enumerate(zip(sorted(s.timeline_markers,key=lambda m:m.frame),stills),1):
    cam=marker.camera;d=cam.data
    s.frame_set(t)
    assert cam==s.camera
    lenses.append(dict(name=marker.name.split('•')[-1].strip(),frame=no,mark=marker.frame,native=t,
            world=pose(cam.matrix_world),focus=list(cam['focus']),lens=d.lens,ortho=0.,sensor=d.sensor_width,
            sx=d.shift_x,sy=d.shift_y,ev=cam['exposure']))
visible=np.ones((frames,len(entries)),dtype=bool)
visible[:,shifted]=~np.asarray(hidden)
faces=visible@np.array([d.get('triangles',0)for d in entries])
for j,ids in probes.items():
    pairs=[extra.lookup[objects[j].data][i] for i in ids]
    assert all(pairs),(j,ids,pairs,objects[j].name)
    probes[j]=pairs
study=dict(frames=frames,fps=s.render.fps,items=entries,commands=cmd,cameras=lenses,probes=probes,
           meshes=len(extra.meshes),static=len(base.meshes),keyTotals=extra.counts,error=extra.maxbounds,
           triangles=extra.tris,visible=[int(faces.min()),int(faces.max())],counts=dict(Counter(d['group']for d in entries)))
Path(path+'.json').write_text(json.dumps(study,ensure_ascii=False,separators=(',',':'),allow_nan=False))
Path(path+'-channels.json').write_text(json.dumps(extra.peaks,ensure_ascii=False,indent=2))
log('All flight data written',study['visible'],len(lenses),'shots.',len(checks),'native comparison frames.')
