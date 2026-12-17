"""One portable animated aircraft. Preserve the full cabin and its animation.
The installed cores, bay mechanisms and cameras come from the complete rig.
"""
from pathlib import Path
import math,sys,os,json,copy
import numpy as np
from collections import defaultdict, Counter
from aircraft_glb import Composite,File,decompose
from shop_tracks import channels

path=os.getenv('RIG_DATA','build/installed')
dest=Path(os.getenv('AIRLINER_GLB','output/A380.glb'))
study=json.loads(Path(path+'.json').read_text())
full=np.load(path+'.npz')
source=File('output/Portable/A380-841 animated.glb')
new=File(path+'.glb')
title='A380-841 • D-AIMK • Complete rig'
out=Composite(title,preserve_datablocks=True)
doc=out.doc
src=source.doc['nodes']
index={}
carry=set(study['carry'])
def original(i):
    n=src[i]
    if 'camera'in n:return None
    if 'mesh'in n:
        if n['name'] not in carry:return None
        a=n.copy()
        mesh=out.geometry(source,n['mesh'])
        out.tri+=out.tricache[mesh];a['mesh']=mesh
    else:
        children=[k for j in n.get('children',[])if (k:=original(j)) is not None]
        if not children:return None
        a=dict(n,children=children)
    k=out.add('nodes',a)
    index[i]=k
    return k
doc['nodes'][0]['children']=[k for j in src[0]['children']if (k:=original(j)) is not None]
assert sum('mesh'in o for o in doc['nodes'])==len(carry)
clips=[]
def append(clip,name,info):
    a=copy.deepcopy(clip);a['name']=name
    a.setdefault('extras',{}).update(info)
    clips.append(a)
    return a
def fresh(name):return append(dict(channels=[],samplers=[]),name,{})
for i,clip in enumerate(source.doc['animations']):
    if i==6:
        fresh('07   All engine panels')
        continue
    sel=[row for row in clip['channels']if row['target']['node'] in index]
    used=sorted({row['sampler']for row in sel})
    remap={k:j for j,k in enumerate(used)}
    a=fresh(clip['name'] if i else '01   Complete tour')
    for k in used:
        sample=clip['samplers'][k]
        a['samplers'].append(dict(sample,input=out.copy_access(source,sample['input']),
                                  output=out.copy_access(source,sample['output'])))
    for row in sel:
        n=row['target']
        a['channels'].append(dict(sampler=remap[row['sampler']],target=dict(n,node=index[n['node']])))
assert len(clips)==14
fresh('15   All access panels')
fresh('16   Nose cover and weather antenna')
fresh('17   Wheel bay doors')
fresh('18   Tail doors and intake')
fresh('19   Twelve shafts')
titles={'engines':'Four Trent 970 engines','cowls':'Engine access','apu_service':'Tail compartment',
        'gear_service':'Gear inspection','nose_service':'Radome and antenna'}
mapping=[];gates={};groups={};drivers=[]
poses=full['motion'];hidden=full['hidden'];panels=full['opened'];off=full['gates']
assert poses.shape[0]==study['frames']==1800 and len(panels)==193
clip_cache=defaultdict(dict)
def add(a,node,key,arr,clock,mode='LINEAR'):
    group=clip_cache[id(a)]
    arr=np.asarray(arr,dtype='f')
    moving=np.any(np.abs(arr[1:]-arr[:-1])>1.e-8,axis=1)
    if not moving.any():return
    keep=np.r_[True,moving]
    if mode!='STEP':keep|=np.r_[moving,True]
    keep[-1]=True
    x=out.samples(clock[keep],'SCALAR',True)
    y=out.samples(arr[keep],'VEC4'if key=='rotation'else'VEC3')
    token=x,y,mode
    if token not in group:
        group[token]=len(a['samplers'])
        a['samplers'].append(dict(input=x,output=y,interpolation=mode))
    a['channels'].append(dict(sampler=group[token],target=dict(node=node,path=key)))

def parts(t):
    return {'translation':t[...,:3],'rotation':t[...,3:7],'scale':t[...,7:]}
def gate(mask):return np.repeat((~mask)[...,None].astype('f'),3,axis=-1)
seq_time=np.arange(study['frames']+1,dtype=float)/study['fps']
t=np.arange(193,dtype=float)/24
standalone={'cowls':[6,14],'gear_service':[14,16],'apu_service':[14,17],'nose_service':[14,15],'engines':[5,18]}
for row,spec in enumerate(study['nodes']):
    key=spec['group'];p=spec['parent']
    parent=mapping[p] if p>=0 else out.group([titles[key]])
    attrs={'name':spec['name']}
    if 'mesh'in spec:
        mesh=out.geometry(new,spec['mesh'])
        out.tri+=out.tricache[mesh];attrs['mesh']=mesh
        if spec.get('props'):attrs['extras']=spec['props']
    if spec['animated']:
        i=spec['channel']
        if hidden[:,i].any() or off[:,i].any():
            g=out.node(parent,dict(name='Visibility • '+spec['name'],scale=gate(hidden[0,i]).tolist()))
            gates[row]=parent=g
        base=channels(poses[:,i])
        attrs.update({k:v.tolist()for k,v in parts(base[0]).items()})
    elif spec['local']!=np.eye(4).ravel().tolist():attrs['matrix']=spec['local']
    target=out.node(parent,attrs);mapping.append(target)
    if not spec['animated']:continue
    for name,value in parts(base).items():add(clips[0],target,name,np.concatenate([value,value[-1:]]),seq_time)
    if row in gates:add(clips[0],parent,'scale',gate(np.r_[hidden[:,i],hidden[-1,i]]),seq_time,'STEP')
    motion=parts(channels(panels[:,i]))
    for slot in standalone[key]:
        clock=t*(5/8 if slot==5 else 1.)
        for name,value in motion.items():add(clips[slot],target,name,value,clock)
        if row in gates:add(clips[slot],parent,'scale',gate(off[:,i]),clock,'STEP')
    drivers.append(row)
lens_group=out.group(['Camera cues • 24 fps'])
for j,v in enumerate(study['cameras'],1):
    i=out.camera(lens_group,f'{j:02}   '+v['name'],v['eye'],v['lens'],v['sensor'])
    doc['nodes'][i]['extras']=dict(firstFrame=v['f'],lensShift=[v['sx'],v['sy']])
doc['animations']=clips
for clip in clips:
    assert clip['samplers'] and clip['channels'],clip['name']
    targets=[(q['target']['node'],q['target']['path'])for q in clip['channels']]
    assert len(set(targets))==len(targets)
    print(clip['name'],len(clip['channels']),'bindings',len(clip['samplers']),'curves')
n=sum('mesh'in o for o in doc['nodes'])
assert n==len(carry)+study['added'] and out.tri>50000000
doc['scenes'][0]['extras']=dict(subject=title,units='metres',seats=509,triangles=out.tri,
  controls='Select one clip at a time. First frame starts parked. All 39 camera nodes have firstFrame cues.',
  accuracy='Visual reconstruction. Speeds, interior routes and travel are illustrative. No flight physics.')
out.write(dest)
Path(path+'-map.json').write_text(json.dumps(dict(old=index,extra=mapping,gates=gates)))
info=dict(file=dest.name,size=dest.stat().st_size,placed=n,triangles=out.tri,meshes=len(doc['meshes']),
          unique_triangles=out.unique,images=len(doc['images']),additional_frames=len(mapping),
          cameras=study['cameras'],animations=[q['name']for q in clips])
dest.with_suffix('.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n')
