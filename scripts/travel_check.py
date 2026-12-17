"""Sample the fitted landing gear and verify that the poses survive a file transfer."""
from collections import Counter
import os,json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix

def log(*a):print(*a,flush=True)

def activate(s):
    bpy.context.window.scene=s
    s.frame_set(1)
    bpy.context.view_layer.update()

def collect(s):
    return sorted([o for o in s.objects if o.type=='MESH' and o.get('Gear system')],key=lambda o:o.name)

def matches(systems):
    return Counter({k:n for k,n in [('N',2),('W',8),('B',12)] if k in systems})

def ranges(gear,systems):
    rubber=Counter(o['Gear tyre'] for o in gear if 'Gear tyre' in o)
    leaves=Counter(o['Gear leaf'] for o in gear if 'Gear leaf' in o)
    assert rubber==matches(systems),rubber
    assert all(leaves[k]>1 for k in systems),leaves
    assert all(o.get('Gear tyre',o.get('Gear leaf',o['Gear system']))==o['Gear system'] for o in gear)
    log('Rubber',dict(rubber),'leaves',dict(leaves),'objects',dict(Counter(o['Gear system'] for o in gear)))

def camera_check(s):
    assert s.frame_start==1 and s.frame_end==241 and s.render.fps==24
    marks=sorted(s.timeline_markers,key=lambda m:m.frame)
    assert len(marks)==11
    out=[]
    for i,mark in enumerate(marks,1):
        s.frame_set(mark.frame)
        cam=mark.camera
        assert s.camera==cam and s.camera.name in s.objects and abs(s.view_settings.exposure-cam['exposure'])<.001
        assert np.isfinite(np.asarray(cam.matrix_world)).all()
        title=mark.name.split('•')[-1].strip()
        assert cam.name.endswith(title)
        out.append(dict(name=title,frame=i,native=mark.frame))
    s.frame_set(1)
    return out

def sample(s,gear):
    activate(s)
    matrices=np.empty((241,len(gear),4,4),dtype=np.float32)
    params=np.empty((len(gear),241,10),dtype=np.float32)
    eps=0.
    for j in range(241):
        s.frame_set(j+1)
        for i,o in enumerate(gear):
            assert not o.hide_render and not o.hide_viewport,(j+1,o.name)
            m=o.matrix_world
            t,r,d=m.decompose()
            assert min(d)>0,(j+1,o.name,d)
            a=np.asarray(m)
            diff=np.max(np.abs(a-np.asarray(Matrix.LocRotScale(t,r,d))))
            assert diff<.000025,(o.name,j,diff)
            eps=max(eps,diff)
            matrices[j,i]=a
            params[i,j]=(*t,r.x,r.y,r.z,r.w,*d)
    assert np.isfinite(params).all()
    # Quaternions q and -q denote the same orientation. Choose the shorter arc.
    for j in range(1,241):
        q=params[:,j,3:7];q0=params[:,j-1,3:7]
        q[np.sum(q*q0,axis=1)<0]*=-1.
    mindot=np.sum(params[:,1:,3:7]*params[:,:-1,3:7],axis=-1).min()
    log('Frames',len(matrices),'transform samples',len(gear)*len(matrices),'TRS error',float(eps),'minimum angular dot',float(mindot))
    assert np.allclose(np.linalg.norm(params[:,:,3:7],axis=2),1.,atol=.000001)
    s.frame_set(1)
    return matrices,params

def bounds(gear,mats):
    # Tyre locations from vertices, without assuming where an artist put the origin.
    counts=Counter();bottom={}
    for i,o in enumerate(gear):
        tag=o.get('Gear tyre')
        if not tag:continue
        vs=np.empty((len(o.data.vertices),3),dtype='f')
        o.data.vertices.foreach_get('co',vs.ravel())
        a=mats[:,i]
        shaft=vs.mean(axis=0)
        centre=a[:,:3,3]+a[:,:3,:3]@shaft
        rest=vs@a[0,:3,:3].T+a[0,:3,3]
        up=vs@a[-1,:3,:3].T+a[-1,:3,3]
        lo,hi=rest[:,2].min(),up[:,2].min()
        counts[tag]+=1
        bottom[tag]=min(bottom.get(tag,100.),lo)
        assert -.70<lo<.55,(tag,o.name,lo)
        assert hi>1.82 and hi-lo>2.,(tag,o.name,lo,hi)
        step=np.linalg.norm(np.diff(centre,axis=0),axis=-1).max()
        assert step<.19,(o.name,step)
        assert np.max(np.abs(centre[:99 if tag=='W' else 41]-centre[0]))<.002,(o.name,'early')
        assert np.max(np.abs(centre[200:]-centre[-1]))<.002,(o.name,'late')
        log(tag,str(counts[tag]).rjust(2),o.name,'bottom',round(float(lo),4),'raised',round(float(hi),4),'max step',round(float(step),4))

    for tag,z in bottom.items():
        assert abs(z-(-.162 if tag=='N' else -.55))<.126,(tag,z)

def validate(s):
    unique={o.data for o in s.objects if o.type=='MESH' and (o.get('Gear system') or o.get('Well source'))}
    for data in unique:
        if data.library:continue
        assert len(data.polygons),data.name
        assert not data.validate(verbose=False,clean_customdata=False),data.name
    log('Validated',len(unique),'distinct meshes')

def verify(sc,full=False,archive='build/gear-poses.npz'):
    source=np.load(archive,allow_pickle=False)
    names=source['names'].tolist()
    truth=source['matrices']
    index={name:i for i,name in enumerate(names)}
    installed=collect(sc[43])
    assert len(set(installed))==len(names) and set(index)=={o.name for o in installed}
    bare=collect(sc[44])
    assert set(bare)<set(installed)
    assert not any('Gear leaf' in o for o in bare)
    assert Counter(o['Gear tyre'] for o in bare if 'Gear tyre' in o)==matches('NWB')
    ranges(installed,'NWB')
    for k in (43,44):
        s=sc[k]
        activate(s)
        actual=installed if k==43 else bare
        samples=truth[:,[index[o.name] for o in actual]]
        marks=camera_check(s)
        points=sorted(set([1,41,88,121,174,201,241]+[m['native'] for m in marks]))
        if full:points=range(1,242)
        worst=0.
        for f in points:
            s.frame_set(f)
            now=np.stack([np.asarray(o.matrix_world) for o in actual])
            delta=np.max(np.abs(now-samples[f-1]),axis=(1,2))
            if delta.max()>.00005:raise ValueError((k,f,actual[int(np.argmax(delta))].name,delta.max()))
            worst=max(worst,delta.max())
        log('Gear',k,len(points)*len(actual),'matrix comparisons, max component error',worst)
        s.frame_set(1)
