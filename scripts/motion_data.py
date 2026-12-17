"""Bake the interactive controls to a compact set of unprivileged WebGL tracks.

Run on the companion .blend. The original aircraft and the static cutaway GLBs
stay unchanged. Only meshes replaced in the animated assembly go into rig.glb.
"""
import os,bpy,numpy as np,sys,json,math,re,time,collections
from pathlib import Path
from mathutils import Matrix,Vector
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
from portable import Asset,array,pose
import cowls,kinematics,cabin_motion,lieflat
s=bpy.context.scene
assert s.name=='A380 • Controls'
s.frame_set(1)
bpy.context.view_layer.update()
raw=json.loads(Path('build/catalogue.json').read_text())
items=raw['items']
main=raw['scenes']['01']['items']
byname={items[j]['name']:j for j in main}
assert len(main)==len(byname)
ctrl=s.objects['A380   |   Controls']
demo=s.objects['A380   |   Demonstration']
st=time.monotonic()

def numeric(values,n=7):
    return [round(float(f),n) for f in values]
def dims(m):
    p,q,d=m.decompose()
    return numeric((*p,q.x,q.y,q.z,q.w,*d))
def variable(fc):
    return json.loads(fc.driver.variables[0].targets[0].data_path)[0]
def tidy(items):
    return list(dict.fromkeys(items))
def entries(ob):
    return [fc for fc in ob.animation_data.drivers] if ob.animation_data else []

class MovingGeometry(Asset):
    def geometry(self,m):
        if m in self.meshes:return self.meshes[m]
        self.keys=[]
        if m.shape_keys:
            # Export normal deltas too. The highlights should follow the
            # moving surfaces and all engraved/painted pieces on top.
            base=array(m.vertices,'co')
            normals=array(m.corner_normals,'vector')
            normals[np.linalg.norm(normals,axis=1)<1.e-7]=(0,0,1)
            temp=m.copy()
            for k in m.shape_keys.key_blocks[1:]:
                v=array(k.data,'co')
                temp.vertices.foreach_set('co',v.ravel())
                temp.update()
                n=array(temp.corner_normals,'vector')
                low=np.linalg.norm(n,axis=1)<1.e-7
                n[low]=normals[low]
                self.keys.append((v-base,n-normals))
            bpy.data.meshes.remove(temp)
        index=super().geometry(m)
        if self.keys:
            d=self.doc['meshes'][index]
            d['extras']={'targetNames':[k.name for k in m.shape_keys.key_blocks[1:]]}
            d['weights']=[0.]*len(self.keys)
        self.keys=[]
        return index
    def targets(self,mesh,primitive,vids,loops):
        if self.keys:
            primitive['targets']=[{'POSITION':self.access(v[vids],True),'NORMAL':self.access(n[loops])} for v,n in self.keys]
    def insert_mesh(self,ob):
        j=len(self.doc['nodes'])
        self.insert(ob,ob.name,pose(ob.matrix_world),0)
        return self.doc['nodes'][j]['mesh']

def matrix_control(o):
    if 'Cabin control' in o:return o['Cabin control']
    if 'Carrier' in o:return o['Carrier']
    if 'leaf_id' in o:return o['leaf_id']
    if 'Cowl control' in o:return o['Cowl control']
    if 'Cowl attachment' in o:return o['Cowl attachment']
    if re.match(r'^E\d  0[67]  ',o.name):return 'Fan '+o.name[1]
    return None

def visibility(o):
    ds=[fc for fc in entries(o) if fc.data_path=='hide_render']
    if not ds:return
    assert len(ds)==1
    if 'Service set' in o:return ['Cabin service',.985,True]
    d=ds[0];expr=d.driver.expression
    sep='>=' if '>=' in expr else '<'
    cutoff=float(expr.split(sep)[1])
    return [variable(d),cutoff,sep=='<']
def tracks(o):
    data=o.data
    if not data.shape_keys:return
    anim=data.shape_keys.animation_data
    keys=data.shape_keys.key_blocks[1:]
    return [variable(anim.drivers.find(key.path_from_id('value'))) for key in keys]

def cameras():
    out=[]
    for mr in sorted(s.timeline_markers,key=lambda m:m.frame):
        c=mr.camera
        out.append(dict(frame=mr.frame,name=mr.name,world=pose(c.matrix_world),focus=list(c['focus']),
            lens=c.data.lens,sensor=c.data.sensor_width,dx=c.data.shift_x,dy=c.data.shift_y,ev=c['exposure']))
    return out

moves=[]
exclude=[]
# The parked surfaces remain in the base stream. Their alternate arrangement,
# linkage parts and shape keys live in an optional stream, loaded on demand.
for i in main:
    if cowls.replace(items[i]['name']) or cabin_motion.replace(items[i]['name']) or lieflat.replace(items[i]['name']):exclude.append(i)
extra_collections=['04    Articulated supports','05    Extended wing systems','07    Engine panels','08    Cabin mechanisms']
labels=['Door mechanisms','High-lift gear','Engine access','Cabin mechanisms']
owner={ob:label for name,label in zip(extra_collections,labels) for ob in bpy.data.collections[name].all_objects if ob.type=='MESH'}
# Reveal switched-off parts before reading ANY pose. Blender may otherwise
# defer evaluating a hidden object's transform until a later view-layer update.
for o in s.objects:
    if o.type!='MESH' or (o.library and o not in owner):continue
    for fc in entries(o):
        if fc.data_path=='hide_viewport':
            fc.mute=True
            o.hide_viewport=False
s.frame_set(1)
bpy.context.view_layer.update()
for o in owner:
    if o.get('Service set'):
        assert o.matrix_world.translation.length>5,o.name
rig=MovingGeometry('build/rig.glb','A380 • animated components')
for o in sorted(s.objects,key=lambda x:x.name):
    if o.type!='MESH' or (o.library and o not in owner):continue
    k=matrix_control(o)
    orig=o.get('Source object',o.name)
    visible=visibility(o)
    weights=tracks(o)
    # Some segments stay fixed with the pylon. They only replace the local
    # closed nacelle, so use the same group as the rest of the access panels.
    if o not in owner and not (k or visible or weights):continue
    use_existing=o not in owner and not weights
    info=dict(name=o.name)
    if orig in byname:info['base']=byname[orig]
    if use_existing:
        assert 'base' in info,o.name
    else:
        info['mesh']=rig.insert_mesh(o)
        info['path']=[owner[o],o.users_collection[0].name] if o in owner else items[byname[orig]]['path']
        info['matrix']=pose(o.matrix_world)
        if o not in owner:exclude.append(byname[orig])
    if k:info.update(joint=k,samples=[])
    if visible:info['show']=visible
    if o.get('Service set')=='First':info['upright']='First beds'
    if weights:info.update(drivers=weights,weights=[])
    moves.append((o,info))
rig.write()
print('Rig',len(moves),'moving objects,',len(exclude),'replacements,',sum(bool(m.get('drivers')) for _,m in moves),'shapes',flush=True)
# One set of samples for all mirrored joints. General controls form sums of
# independent ones. Cabin groups and fan turns do not double-count.
common=['Play example','Passenger doors','Freight doors','Fan turns']
props={k:ctrl.id_properties_ui(k).as_dict() for k in ctrl.keys() if k not in common}
steps=int(os.getenv('STEPS','128'))
# Exact knots for the multi-stage movements. Without them a linear sample
# grid smooths away sharp turns at latches, lid stops and upholstery folds.
knots={j/steps for j in range(steps+1)}
stations=max(len(r.get('drivers',[])) for _,r in moves if 'High lift' in r.get('drivers',[]))
knots.update(j/stations for j in range(stations+1))
# The telescopic table support sweeps quickly past its first pivot.
knots.update(j/1024 for j in range(215,266))
knots.update((.00008,.001,.002,.205,.96,.19,.162,.736,.935,.17,.48,.463,.524,
             .762,.757,.111111111,.45,.65,10.9/12,11.9/12,1/1.8,.2,.8,.801,
             16.802/21,17.8/21,.824,.864,1/21,1/2.3))
for key in props:
    if re.fullmatch(r'([MU][1-5][LR]|C[123])',key):
        for _,lo,hi in kinematics.leaf(key)['travel']:knots.update((lo,hi))
for hinge in s.objects:
    if 'Maximum angle' in hinge and 'Initial angle' in hinge:
        knots.add(hinge['Initial angle']/hinge['Maximum angle'])
knots=sorted(knots)
steps=len(knots)-1
for t in knots:
    for k in common:ctrl[k]=0.
    for k,d in props.items():
        ctrl[k]=t if k.startswith('Fan ') else d['min']+t*(d['max']-d['min'])
    ctrl['Cabin service']=0. # cabin blanket service is combined at display time
    ctrl.update_tag();bpy.context.view_layer.update()
    for o,r in moves:
        if 'samples' in r:
            v=dims(o.matrix_world)
            if r['samples'] and np.dot(v[3:7],r['samples'][-1][3:7])<0:
                v[3:7]=[-x for x in v[3:7]]
            r['samples'].append(v)
        if 'weights' in r:
            r['weights'].append(numeric([b.value for b in o.data.shape_keys.key_blocks[1:]]))
# Deduplicate poses for shared linkages. Translation, quaternion and scale are
# stored independently from shape weights so a sidestick can move on two axes.
streams=[];known={}
def register(x):
    key=json.dumps(x,separators=(',',':'),allow_nan=False)
    if key not in known:
        known[key]=len(streams)
        streams.append(x)
    return known[key]
for ob,info in moves:
    for k in ('weights','samples'):
        if k not in info:continue
        info[k]=register(info[k])

def curve(f):
    seq=[round(float(f.evaluate(t)),6) for t in range(1,s.frame_end+1)]
    return seq
play={}
if demo.animation_data:
    for layer in demo.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:play[json.loads(fc.data_path)[0]]=curve(fc)
assert 'Fan turns' in play and 'Freight doors' in play
bounds={k:[d['min'],d['max']] for k,d in props.items()}
doc=dict(steps=steps,knots=knots,keys=bounds,items=[info for ob,info in moves],exclude=tidy(exclude),tracks=streams,
         shots=cameras(),animation=play,frames=s.frame_end,fps=s.render.fps,triangles=rig.tris,meshes=len(rig.meshes))
out=Path('build/motion.json')
out.write_text(json.dumps(doc,separators=(',',':'),ensure_ascii=False,allow_nan=False))
print(len(streams),'shared tracks.',len(play),'example curves.',len(doc['shots']),'cameras.',out.stat().st_size,'bytes.',round(time.monotonic()-st,2),'s',flush=True)
