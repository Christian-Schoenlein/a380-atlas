"""Compile the native control travel into portable glTF animation channels.

Uses only core animation features. Parent scales expose/hide alternate elements
with a STEP key, while child rotations, translations and shape weights remain
smooth. The parked file stays an independent, simpler static asset.
"""
import json,os,math,numpy as np,re,time
from pathlib import Path
from functools import lru_cache
from aircraft_glb import Composite,File,decompose,Rotation
from collections import Counter
catalog=json.loads(Path('build/catalogue.json').read_text())
motion=json.loads(Path('build/motion.json').read_text())
items=catalog['items'];main=catalog['scenes']['01']['items']
base=File('output/A380-841.glb')
parts=File('build/rig.glb')
out=Composite('A380-841   /   Aircraft in motion')
# The full-length clip is sampled at every frame from the native assembly.
# Packed controller tables drive the separate, freely selectable clips.
bake=np.load('build/poses.npz')
assert list(bake['frames'])==list(range(1,motion['frames']+1))
assert list(bake['names'])==[r['name'] for r in motion['items']]
baked_matrix,baked_weight,baked_show=bake['world'],bake['weights'],bake['show']
source_index={id(d):j for j,d in enumerate(motion['items'])}
minus=set(motion['exclude'])
live={i['base']:i for i in motion['items'] if 'mesh' not in i}
nodes=[];gates={};tracks=[np.asarray(z,dtype=np.float64) for z in motion['tracks']]
raw=[n for n in parts.doc['nodes'] if 'mesh' in n]
extras={n['name']:n.get('extras',{}) for n in raw}
assert len(extras)==len(raw)

def register(glb,item,anim):
    group=out.group(item['path'])
    if 'show' in anim:
        key=group,tuple(anim['show']),anim.get('upright')
        if key not in gates:
            prop,cut,above=anim['show']
            gate=out.node(group,{'name':f'{prop}   /   '+('extended' if above else 'stowed')})
            gates[key]=gate
        group=gates[key]
    title=item['name']
    props=item.get('props',extras.get(title))
    n=out.component(glb,item['mesh'],title,group,item.get('matrix'),props)
    if 'samples' in anim or 'weights' in anim:
        nd=out.doc['nodes'][n]
        nd.pop('matrix',None)
        nodes.append((n,anim,item.get('matrix')))
    return n

for i in main:
    if i not in minus:register(base,items[i],live.get(i,{}))
for d in motion['items']:
    if 'mesh' in d:register(parts,d,d)
assert sum(1 for n in out.doc['nodes'] if 'mesh' in n)==len(main)-len(minus)+len(raw)
g=out.group(['Camera positions'])
for j,shot in enumerate(motion['shots']):
    n=out.camera(g,f'{j+1:02}   {shot["name"]}',shot['world'],shot['lens'],shot['sensor'])
    out.doc['nodes'][n]['extras']={'firstFrame':shot['frame'],'lensShift':[shot['dx'],shot['dy']]}
out.doc['scenes'][0]['extras']={
  'Model':'Airbus A380-841   D-AIMK',
  'Playback':'Select one clip at a time. The complete sequence runs at 24 frames per second. Cameras have firstFrame cues.',
  'Scope':'Illustrative component travel. Seat upholstery compresses in the sleeping positions. No systems logic.',
  'Wing':'Parked, with selectable high lift and spoiler travel.',
  'Frame count':motion['frames']}
print('Assembly',len(nodes),'animated nodes,',len(gates),'visibility groups,',out.size//1000000,'MB before animation',flush=True)

def vis(key,values):
    _,(prop,cut,above),upright=key
    show=(values[prop]>=cut)==above
    if upright:show=show & (values[upright]<=.0001)
    return np.repeat(show[:,None].astype('f'),3,axis=1)
def combine(v):
    count=len(next(iter(v.values())))
    states={};zero=np.zeros(count)
    data=lambda k:v.get(k,zero)
    for k,(lo,hi) in motion['keys'].items():
        value=data(k)
        if re.fullmatch(r'Fan [1-4]',k):value=np.mod(value+data('Fan turns'),1)
        if re.fullmatch(r'[MU][1-5][LR]',k):value=value+data('Passenger doors')
        if k in ('C1','C2','C3'):value=value+data('Freight doors')
        if k in ('Economy trays','Premium trays'):value=np.maximum(value,1.04*data('Cabin service'))
        states[k]=np.clip(value,lo,hi)
    return states

def rotations(a,b,frac):
    dot=np.clip((a*b).sum(axis=1,keepdims=True),-1.,1.)
    b=np.where(dot<0,-b,b)
    theta=np.arccos(np.abs(dot))
    sin=np.sin(theta)
    alpha=1-frac
    u=np.where(theta<1.e-5,alpha,np.sin(theta*alpha)/np.maximum(sin,1.e-10))
    v=np.where(theta<1.e-5,frac,np.sin(theta*frac)/np.maximum(sin,1.e-10))
    q=a*u+b*v
    q/=np.linalg.norm(q,axis=1,keepdims=True)
    flips=(q[1:]*q[:-1]).sum(axis=1)<0
    q[1:]*=np.cumprod(np.where(flips,-1,1))[:,None]
    return q

def sample(d,indices):
    track=tracks[d['samples']]
    i,j,r=indices[d['joint']]
    a,b=track[i],track[j]
    q=rotations(a[:,3:7],b[:,3:7],r[:,None])
    v=a+(b-a)*r[:,None]
    return v[:,:3],q,v[:,7:]
def native_transform(d,move,q,size):
    j=source_index[id(d)]
    live=np.r_[baked_show[:,j],baked_show[-1,j]]
    if not live.any():return
    m=np.concatenate([baked_matrix[:,j],baked_matrix[-1:,j]])[live]
    b=m[:,:3,:3].astype(float)
    move[live]=m[:,:3,3]
    scale=np.linalg.norm(b,axis=1)*np.sign(size[live])
    a=b/scale[:,None,:]
    assert np.all(np.linalg.det(a)>.99998),d['name']
    actual=Rotation.from_matrix(a).as_quat()
    q[live]=np.where((actual*q[live]).sum(axis=1,keepdims=True)<0,-actual,actual)
    size[live]=scale

def morph(d,indices):
    t=tracks[d['weights']]
    result=[]
    for k,key in enumerate(d['drivers']):
        i,j,r=indices[key]
        result.append(t[i,k]+r*(t[j,k]-t[i,k]))
    return np.stack(result,axis=1)
def clip(title,time,v,master=False):
    data=combine(v)
    A=dict(name=title,samplers=[],channels=[])
    cache={};base_pose=master
    steps=motion['steps']
    indices={};active=set()
    for k,(lo,hi) in motion['keys'].items():
        a=data[k]
        if np.max(np.abs(a))>1.e-8:active.add(k)
        # Fan paths are periodic. Their samples cover one positive turn
        # rather than the two-turn span of the manual Blender slider.
        position=a if re.fullmatch(r'Fan [1-4]',k) else (a-lo)/(hi-lo)
        t=np.interp(position,motion['knots'],np.arange(steps+1))
        i=np.clip(np.floor(t).astype(int),0,steps)
        indices[k]=(i,np.minimum(i+1,steps),t-i)
    def channel(node,key,arr,mode='LINEAR'):
        arr=arr.astype('f')
        if base_pose and (key!='weights' or np.any(arr[0])):out.doc['nodes'][node][key]=arr[0].tolist()
        delta=np.any(np.abs(arr[1:]-arr[:-1])>1.e-8,axis=1)
        if not delta.any():return
        keep=np.r_[True,delta]
        if mode!='STEP':keep|=np.r_[delta,True]
        keep[-1]=True
        t=out.samples(time[keep],'SCALAR',True)
        y=out.samples(arr[keep],{'rotation':'VEC4','weights':'SCALAR'}.get(key,'VEC3'))
        link=(t,y,mode)
        if link not in cache:
            cache[link]=len(A['samplers'])
            A['samplers'].append(dict(input=t,output=y,interpolation=mode))
        A['channels'].append(dict(sampler=cache[link],target=dict(node=node,path=key)))
    for k,n in gates.items():
        channel(n,'scale',vis(k,data),'STEP')
    for n,d,matrix in nodes:
        if 'samples' in d:
            if master or d['joint'] in active:
                move,rot,size=sample(d,indices)
                if master:native_transform(d,move,rot,size)
                channel(n,'translation',move);channel(n,'rotation',rot);channel(n,'scale',size)
        elif base_pose:
            t=decompose(matrix)
            out.doc['nodes'][n].update(translation=t[:3].tolist(),rotation=t[3:7].tolist(),scale=t[7:].tolist())
        if 'weights' in d and (master or any(k in active for k in d['drivers'])):
            w=morph(d,indices)
            if master:
                j=source_index[id(d)]
                ok=baked_show[:,j]
                w[:-1][ok]=baked_weight[ok,j,:w.shape[1]]
                w[-1]=w[-2]
            channel(n,'weights',w)
    assert A['channels']
    out.add('animations',A)
    print(title,len(A['channels']),'channels',len(A['samplers']),'curves',flush=True)
seq={k:np.r_[v,v[-1]] for k,v in motion['animation'].items()}
clock=np.arange(motion['frames']+1,dtype=float)/motion['fps']
clip('01   Full tour',clock,seq,True)
def extra(title,values,seconds,cycle=False):
    t=np.linspace(0,1,1+round(seconds*24))
    p=np.clip(t*1.14,0,1);u=p*p*(3-2*p)
    w=np.sin(2*np.pi*t)**3 if cycle else u
    clip(title,t*seconds,{k:w*value for k,value in values.items()})
extra('02   Passenger doors',{'Passenger doors':1},3.5)
extra('03   Freight doors',{'Freight doors':1},3.5)
extra('04   Roll, pitch and yaw',{'Elevator':1,'Rudder':1,'Ailerons':1},5,True)
extra('05   Nose steering',{'Steering':1},4,True)
extra('06   Fans and thrust',{'Thrust':1,'Fan turns':4},5)
extra('07   All engine panels',{k:1 for k in motion['keys'] if ' doors' in k or 'cowls' in k},4)
extra('08   Slats and flaps',{'High lift':1},5)
extra('09   Spoilers',{'Spoilers':1},2.4)
extra('10   Cabin lockers',{'Main bins':1,'Upper bins':1},3)
extra('11   Window shades',{'Main shades':1,'Upper shades':1},2.5)
extra('12   Fold out tables',{'Economy trays':1,'Premium trays':1},3)
extra('13   Cabin service',{'Cabin service':1},3)
extra('14   Turndown',{'First beds':1,'Business beds':1},4)
out.write(Path(os.environ.get('ANIMATED','output/Portable/A380-841 animated.glb')))
