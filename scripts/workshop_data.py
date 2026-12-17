"""Read the actual network of panel and linkage transforms. Extract only the added
meshes and keep the hierarchy so the weather array's two axes remain independent.
"""
import os,sys,json,time,math,bpy
from pathlib import Path
import numpy as np
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
from portable import Asset,pose
import workshop,separation
ctx=bpy.context
sc={int(s.name[:2]):s for s in bpy.data.scenes}
master=sc[1];s=sc[48];ctx.window.scene=s
s.frame_set(1);ctx.view_layer.update()
ctrl=s.objects[workshop.CTL];bus=s.objects[workshop.BUS]
groups=json.loads(s[workshop.KEYS])
channels=[k for v in groups.values()for k in v['props']]
removed=set(json.loads(s['Workshop / removed']))
records=separation.parts()
source=[master.objects[a['name'].removeprefix('Running ')]for a in records]
assert len(set(source))==4250
inherited=[i for i,o in enumerate(source)if o.name not in removed]
remain={source[i]for i in inherited}
assert all(o.name in s.objects for o in remain)
shared={o.data:i for i,o in enumerate(source)}
prefix=Path(os.environ.get('SHOP_DATA','build/workshop'))
g=Asset(str(prefix)+'.glb','A380 • Opening service panels')
objects=[];indices={};entries=[]
def ref(ob):
    if ob is None:return -1
    if ob in indices:return indices[ob]
    parent=ref(ob.parent)
    k=len(objects)
    objects.append(ob);indices[ob]=k
    entries.append(dict(name=ob.name,parent=parent))
    return k
parts=[]
def add(c,code,path=()):
    for ob in c.objects:
        if ob.type!='MESH':continue
        assert ob.name in s.objects and ob not in remain
        root=ref(ob)
        v=dict(name=ob.name,node=root,system=code,path=[groups[code]['title'],*path])
        if ob.data in shared:v['shared']=shared[ob.data]
        else:
            if ob.data not in g.meshes:g.insert(ob,ob.name,None,0)
            v['mesh']=g.meshes[ob.data]
        m=pose(ob.matrix_world)
        if m is not None:v['matrix']=m
        parts.append(v)
    for branch in c.children:add(branch,code,(*path,branch.name))
for name,grp in groups.items():add(bpy.data.collections[grp['collection']],name)
assert len(parts)==len({o['node']for o in parts})
assert len(parts)+len(inherited)+7==sum(o.type=='MESH'for o in s.objects)
g.write()
print('Exhibit',len(inherited),'shared,',len(parts),'special pieces,',len(objects),'transforms,',len(g.meshes),'new meshes',g.tris,'triangles',flush=True)
lenses=[]
for i,m in enumerate(sorted(s.timeline_markers,key=lambda m:m.frame),1):
    s.frame_set(m.frame);o=s.camera;d=o.data
    assert o==m.camera and m.frame==1+workshop.PERIOD*(i-1)
    lenses.append(dict(name=m.name,frame=i,native=m.frame,world=pose(o.matrix_world),system=o['System'],
      focus=list(o['focus']),ortho=0.,lens=d.lens,sx=d.shift_x,sy=d.shift_y,ev=o['exposure']))
s.frame_set(1)
ct=time.monotonic()
# A hidden hold-open strut can be skipped in the viewport dependency graph.
# Sample its pose continuously and carry the actual render flag separately.
for o in objects:
    if o.animation_data:
        for fc in o.animation_data.drivers:
            if fc.data_path=='hide_viewport':
                fc.mute=True;o.hide_viewport=False
ctrl['Play']=0.
parent=np.array([v['parent']for v in entries])
sub=np.where(parent>=0)[0]
par=parent[sub]
def read(q):
    for k,v in zip(channels,q):ctrl[k]=float(v)
    ctrl.update_tag();ctx.view_layer.update()
    assert max(abs(bus[k]-u)for k,u in zip(channels,q))<.000005
    world=np.array([ob.matrix_world for ob in objects],dtype='d')
    local=world.copy()
    local[sub]=np.linalg.solve(world[par],world[sub])
    hidden=np.array([ob.hide_render for ob in objects],dtype='bool')
    return local,world,hidden

off=np.zeros(len(channels))
neutral,base,disabled=read(off)
weights=np.zeros((len(objects),len(channels)))
on=off+1
for col,k in enumerate(channels):
    q=off.copy()
    for u in [.24219,.677,1.]:
        q[col]=u
        mats,_,hide=read(q)
        dist=np.abs(mats-neutral).max(axis=(1,2))
        weights[:,col]=np.maximum(weights[:,col],np.maximum(dist,hide!=disabled))
    print('Active',k,int((weights[:,col]>.00003).sum()),flush=True)
# Identify a component's own channel, before applying its ancestors.
# Explicit driver references disambiguate small travel on long lever arms.
for i,(o,entry) in enumerate(zip(objects,entries)):
    direct=set()
    if o.animation_data:
        for fc in o.animation_data.drivers:
            for v in fc.driver.variables:
                target=v.targets[0]
                if target.id==bus:
                    key=json.loads(target.data_path)[0]
                    if key in channels:direct.add(channels.index(key))
    order=np.argsort(weights[i])[::-1]
    if weights[i,order[1]]>.00008:
        raise RuntimeError(('Local motion has multiple independent inputs',entry['name'],[(channels[j],weights[i,j]) for j in order[:3]]))
    if weights[i,order[0]]>.000036 or direct:
        entry['key']=int(next(iter(direct))) if len(direct)==1 else int(order[0])
    elif disabled[i]:entry['off']=True
count=int(os.environ.get('SHOP_STEPS','2400'))
# The nested pressure flap accelerates through its full arc in the first
# 10 percent of travel. Sample it and the four hooks more densely to
# preserve the exposed catches, even with 68-metre matrix offsets.
anchors=[0.,.05,.1,.12,.12000001,.15,.2,.8,.95,1.,1/21,1/2.3,35/45]
def grid(a,b,n):
    return np.linspace(a,b,max(2,round(n*(b-a))+1)).round(10).tolist()
parameters=np.array(sorted(set(anchors+grid(0.,.15,4*count)+grid(.15,.80,count)+grid(.80,1.,2*count))))
# Keep a sparse record of full matrices for independent playback tests.
# A handful of repeat fractions exercise both sides of visibility changes.
sampled=[];visible=[];truth=[];arguments=[]
for j,value in enumerate(parameters):
    q=on*value
    mats,world,hide=read(q)
    sampled.append(mats)
    visible.append(hide)
    if j%max(1,len(parameters)//32)==0 or value in anchors:
        truth.append((world,hide))
        arguments.append(q)
    if j%90==0:print('Motion sample',j,'of',len(parameters),round(time.monotonic()-ct,1),'sec',flush=True)
# Arbitrary combinations detect mistaken parent frames, flipped axes or channels
# which appear interchangeable when every cover is moved together.
rng=np.random.default_rng(380)
for q in [*np.eye(len(channels)),*rng.uniform(0,1,(34,len(channels)))]:
    _,world,hide=read(q);truth.append((world,hide));arguments.append(q)
matrices=np.asarray(sampled);hidden=np.asarray(visible)
for i,e in enumerate(entries):
    if 'key'not in e:
        drift=np.max(np.abs(matrices[:,i]-neutral[i]))
        assert drift<.000060 and np.all(hidden[:,i]==disabled[i]),(e,drift)
        e['local']=neutral[i].T.reshape(-1).tolist()
    if np.any(hidden[:,i]!=hidden[0,i]):
        e['switches']=[[0,int(hidden[0,i])]]
        for k in np.flatnonzero(np.diff(hidden[:,i])):
            e['switches'].append([float(parameters[k+1]),int(hidden[k+1,i])])
meta=dict(channels=channels,groups=groups,nodes=entries,items=parts,inherited=inherited,
    scene=dict(title=s.name[5:],cameras=lenses),period=workshop.PERIOD,
    meshes=len(g.meshes),triangles=g.tris,placed=len(parts)+len(inherited))
Path(str(prefix)+'-raw.json').write_text(json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False))
np.savez(str(prefix)+'-raw.npz',u=parameters,matrix=matrices,actual=np.stack([m for m,h in truth]),
          hidden=np.stack([h for m,h in truth]),arguments=np.stack(arguments))
print('Motion output',sum('key'in n for n in entries),'moving nodes',len(truth),'independent controls tests',flush=True)
