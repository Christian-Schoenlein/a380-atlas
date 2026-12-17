"""Assemble the dedicated airborne animation using plain glTF nodes and samplers."""
import os,sys,math,json,time
from pathlib import Path
from collections import Counter
import numpy as np
from aircraft_glb import Composite,File,decompose
from shop_tracks import channels
from scipy.spatial.transform import Rotation

prefix=os.getenv('FLY_DATA','build/flight50')
dest=Path(os.getenv('FLY_GLB','output/Portable/Departure.glb'))
study=json.loads(Path(prefix+'.json').read_text())
raw=np.load(prefix+'.npz')
d=study['items']
body=File(prefix+'-static.glb')
new=File(prefix+'-flex.glb')
from flight_basis import exporter
a=exporter(Composite)('A380-841 • D-AIMK • Departure',preserve_datablocks=True)
doc=a.doc
nodes=[]
fps=study['fps'];frames=study['frames']
times=np.arange(frames+1,dtype='f')/fps
animation=dict(name='Departure • gear and wing motion',channels=[],samplers=[])
clipboard={}
whole=a.samples(times,'SCALAR',True)
stat=Counter()
def append(j,path,values,interpolation='LINEAR'):
    if np.max(np.abs(values-values[:1]))<2e-8:return
    q=values if len(values)==len(times) else np.concatenate([values,values[-1:]])
    clock=whole
    if interpolation=='STEP':
        active=np.r_[True,np.any(q[1:]!=q[:-1],axis=1)]
        active[-1]=True
        q=q[active]
        clock=a.samples(times[active],'SCALAR',True)
    assert np.isfinite(q).all() and len(q)>1
    dtype={'translation':'VEC3','rotation':'VEC4','scale':'VEC3','weights':'SCALAR'}[path]
    out=a.samples(q,dtype)
    tag=(clock,out,interpolation)
    if tag not in clipboard:
        clipboard[tag]=len(animation['samplers'])
        animation['samplers'].append(dict(input=clock,output=out,interpolation=interpolation))
    animation['channels'].append(dict(sampler=clipboard[tag],target=dict(node=j,path=path)))
    stat[path]+=1
def index(n,group,label,extras):
    obj={'name':label}
    if extras:obj['extras']=extras
    if 'mesh'in n:
        f=new if n['group']=='flight' else body
        idx=a.geometry(f,n['mesh'])
        obj['mesh']=idx
        a.tri+=a.tricache[idx]
    return a.node(group,obj)

curves=raw['tracks'];gates=raw['gates'];weights=raw['weights']
a.prepare(new,d,weights)
for k,row in enumerate(d):
    parent=row['parent']
    p=a.group(row['path']) if parent==-1 else nodes[parent]
    props={key:value for key,value in row.get('props',{}).items()if isinstance(value,(int,float,str,bool))}
    j=index(row,p,row['name'],props)
    nodes.append(j)
    rec=doc['nodes'][j]
    if 'animated'in row or 'gate'in row or 'shapes'in row:
        if 'animated'in row:track=channels(curves[:,row['animated']])
        else:track=np.repeat(decompose(row['local'])[None,:],frames,axis=0)
        if 'gate'in row:track[gates[:,row['gate']],7:]=0.
        for key,z in [('translation',track[:,:3]),('rotation',track[:,3:7]),('scale',track[:,7:])]:
            rec[key]=z[0].tolist()
            append(j,key,z,'STEP' if key=='scale' and 'gate' in row else 'LINEAR')
        if 'shapes'in row:
            v=a.bases[row['mesh']][0]
            assert len(doc['meshes'][rec['mesh']]['weights'])==v.shape[1]
            append(j,'weights',v)
    elif row['local']!=np.eye(4).ravel().tolist():
        rec['matrix']=row['local']
    if (k+1)%1000==0:print(k+1,len(doc['meshes']),a.tri,a.size,flush=True)
cine=a.group(['50   Cameras'])
for c in study['cameras']:
    # Off-axis frusta are unavailable in core glTF. Recenter the complete
    # airframe views and preserve the original Blender shifts in the notes.
    mat=np.array(c['world']).reshape(4,4).T
    lens=c['lens']
    if c['sx'] or c['sy']:
        focus=np.array(c['focus'])
        m=mat[:3,:3]
        offset=m[:,:2]@np.array([c['sx'],c['sy']])
        mat[:3,3]+=offset*np.linalg.norm(focus-mat[:3,3])*c['sensor']/lens
        lens*=.965
    z=a.camera(cine,f"{c['mark']:03}  {c['name']}",mat.T.ravel().tolist(),lens,c['sensor'])
    doc['nodes'][z]['extras']=dict(frame=c['mark'],photograph=c['native'],shiftX=c['sx'],shiftY=c['sy'])
doc['animations']=[animation]
print('Channels',stat,'unique time curves',len(clipboard),flush=True)
assert len(nodes)==len(d) and len(doc['cameras'])==14
a.write(dest)
report=dict(file=dest.name,bytes=dest.stat().st_size,seconds=frames/fps,frames=frames,fps=fps,
            cameras=study['cameras'],channels=dict(stat),placed=sum('mesh'in q for q in d),
            seats=sum('seat_id'in q.get('props',{}) for q in d),
            physical_meshes=len(doc['meshes']),visible_triangles=study['visible'],all_triangles=a.tri,
            unique_triangles=a.unique,shape_keys=study['keyTotals'],peak_shape_error=study['error'],
            unipolar_targets=sum(b[0].shape[1] for b in a.bases.values()))
assert report['seats']==509 and report['all_triangles']>50000000
dest.with_suffix('.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
Path(prefix+'-map.json').write_text(json.dumps(nodes))
print('Saved',dest,report['bytes'],'bytes',report['placed'],'placed meshes',report['seats'],'seats',flush=True)
