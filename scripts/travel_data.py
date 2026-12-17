"""Export fitted wheel travel from Blender to a looping glTF and the offline viewer."""
import bpy,sys,os,json
from mathutils import Matrix
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
from portable import Asset,pose
from travel_check import activate,collect,ranges,camera_check,sample,bounds,validate,verify,log

sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert sorted(sc)==[43,44]
gear=collect(sc[43])
visible=set(collect(sc[44]))
systems=set(o['Gear system'] for o in gear)
draft=os.getenv('TRAVEL_DRAFT')=='1'
assert draft or systems==set('NWB')
ranges(gear,systems)
for library in bpy.data.libraries:
    assert not library.is_missing and library.filepath.startswith('//'),library.filepath
for im in bpy.data.images:
    if im.source=='FILE' and im.users:assert im.packed_file and not im.is_missing,im.name
activate(sc[43])
assert all(o.name in sc[43].objects for o in gear)
validate(sc[43])
assert all(not o.is_missing and o.data and not o.data.is_missing for o in gear)
matrices,trs=sample(sc[43],gear)
bounds(gear,matrices)
prefix='build/trial-' if draft else 'build/'
archive=prefix+'gear-poses.npz'
np.savez_compressed(archive,names=[o.name for o in gear],matrices=matrices)
if not draft:verify(sc,True,archive)
# Store repeated matrices once, including separate centres for the paired wheels.
def adaptive(s,gear,matrices,trs):
    """Bound the midpoint displacement over each mesh box, then bake curved paths more densely."""
    activate(s)
    box=np.asarray([o.bound_box for o in gear],dtype='f8')
    peak=np.zeros(len(gear))
    # Halfway SLERP equals a normalized quaternion sum on the short arc.
    mid=(trs[:,1:].astype('f8')+trs[:,:-1].astype('f8'))*.5
    q=mid[:,:,3:7];q/=np.linalg.norm(q,axis=-1,keepdims=True)
    x,y,z,w=q.transpose(2,0,1)
    rot=np.asarray([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                    [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                    [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]).transpose(3,2,0,1)
    rot*=mid[:,:,None,7:10].transpose(1,0,2,3)
    for frame in range(240):
        s.frame_set(1+frame,subframe=.5)
        actual=np.asarray([o.matrix_world for o in gear],dtype='f8')
        delta=rot[frame]-actual[:,:3,:3]
        err=box@delta.swapaxes(1,2)+(mid[:,frame,:3]-actual[:,:3,3])[:,None,:]
        peak=np.maximum(peak,np.linalg.norm(err,axis=-1).max(axis=1))
    steps=np.select([peak>.00122,peak>.000306,peak>.000076],[8,4,2],default=1)
    # The midpoint of a normalized linear quaternion interpolant is also
    # the spherical midpoint. Short samples are essential on long levers,
    # where the intermediate angular paths can still differ visibly.
    lever=np.linalg.norm(box,axis=-1).max(axis=1)
    angular=2*np.linalg.norm(np.diff(trs[:,:,3:7],axis=1),axis=2).max(axis=1)
    steps[(lever>4.) & (angular>.005)]=8
    log('Interpolation subdivisions',dict(zip(*[q.tolist() for q in np.unique(steps,return_counts=True)])),
        'worst original midpoint (mm)',float(1000*peak.max()))
    data=[np.zeros((240*n+1,10),'f') for n in steps]
    for i,rate in enumerate(steps):data[i][::rate]=trs[i]
    for j in range(1,8):
        active=[(i,o,j*r//8,r) for i,(o,r) in enumerate(zip(gear,steps)) if j*r%8==0]
        if not active:continue
        for frame in range(240):
            s.frame_set(frame+1,subframe=j/8)
            for i,o,k,r in active:
                t,q,d=o.matrix_world.decompose()
                data[i][frame*r+k]=(*t,q.x,q.y,q.z,q.w,*d)
    for a,r in zip(data,steps):
        if r==1:continue
        # Compare with the adjacent integer-frame samples already on the short arc.
        q=a[:,3:7]
        anchor=q[::r][np.arange(len(q))//r]
        q[np.sum(q*anchor,axis=-1)<0]*=-1.
        assert (np.sum(q[1:]*q[:-1],axis=1)>.98).all()
        assert (a[:,7:10]>0).all()
    s.frame_set(1)
    return data

curves=adaptive(sc[43],gear,matrices,trs)
ids={}
tracks=[]
part={}
for i,o in enumerate(gear):
    if np.max(np.abs(matrices[:,i]-matrices[0,i]))<.0000005:continue
    values=np.around(curves[i].astype(np.float64),8)
    key=values.tobytes()
    if key not in ids:
        ids[key]=len(tracks)
        tracks.append(values)
    part[o]=ids[key]
assert all(o in part for o in gear if 'Gear tyre' in o)
log(len(gear),'gear parts,',len(part),'mobile,',len(tracks),'distinct poses per frame')

def stream(g,arr,size):
    data=np.asarray(arr,dtype=np.float32)
    info={'bufferView':g.chunk(np.ascontiguousarray(data)),'componentType':5126,'count':len(data),'type':size}
    if size=='SCALAR':
        info['min']=[float(data.min())];info['max']=[float(data.max())]
    return g.add('accessors',info)

def portable():
    s=sc[43];activate(s)
    path='build/trial-gear.glb' if draft else 'output/Portable/Landing gear.glb'
    g=Asset(path,'A380 • Five landing gears')
    groups={};nodes=g.doc['nodes']
    for code,title in [('N','Nose gear'),('W','Wing gears'),('B','Body gears')]:
        if code not in systems:continue
        main=g.add('nodes',dict(name=title,children=[]))
        nodes[0]['children'].append(main)
        for worn,suffix in ((True,' • Suspension'),(False,' • Doors and wells')):
            groups[code,worn]=g.add('nodes',dict(name=title+suffix,children=[]))
            nodes[main]['children'].append(groups[code,worn])
    loop={'name':'Retract and extend','channels':[],'samplers':[]}
    clocks={}
    for n in sorted({len(a) for a in tracks}):
        rate=(n-1)//240
        ids=np.r_[0:n,n-2:-1:-1]
        times=np.arange(len(ids),dtype='f')/(24*rate)
        clocks[n]=(ids,stream(g,times,'SCALAR'))
    streams={}
    for o in sorted([q for q in s.objects if q.type=='MESH' and (q.get('Gear system') or q.name.startswith('NU • Sill '))],key=lambda x:x.name):
        code=o.get('Gear system',o.name[0] if o.name[:2] in ('NU','WU','BU') else '')
        if code not in systems:continue
        g.insert(o,o.name,pose(o.matrix_world),groups[code,o in visible])
        node=nodes[-1];tag=len(nodes)-1
        node['extras']=dict(system=code,tyre='Gear tyre' in o,door='Gear leaf' in o)
        if o not in part:continue
        node.pop('matrix',None)
        k=part[o]
        index,ticks=clocks[len(tracks[k])]
        for prop,sl,mask in [('translation',slice(3),'VEC3'),('rotation',slice(3,7),'VEC4'),('scale',slice(7,10),'VEC3')]:
            values=tracks[k][:,sl]
            node[prop]=values[0].tolist()
            if np.max(np.abs(values-values[0]))<.00000001:continue
            val=(prop,k)
            if val not in streams:
                streams[val]=len(loop['samplers'])
                loop['samplers'].append(dict(input=ticks,output=stream(g,values[index],mask),interpolation='LINEAR'))
            loop['channels'].append(dict(sampler=streams[val],target=dict(node=tag,path=prop)))
    g.doc['animations']=[loop]
    g.doc['asset']['extras']=dict(units='metres',seconds=20,notes='Illustrative A380 travel. The unweighted wheels extend below the apron datum. Reverses at ten seconds.')
    g.write()
    log(g.cnt,'objects,',len(loop['channels']),'channels,',len(loop['samplers']),'samplers')

def web():
    base=json.loads(Path('build/catalogue.json').read_text())
    air=json.loads(Path('build/flight.json').read_text())
    order=air['scenes']['24']['items']
    ref=[(base['items'][v['original']] if 'original' in v else v) for v in (air['items'][i] for i in order)]
    idx={o['name']:i for i,o in enumerate(ref)}
    assert len(ref)==len(idx)==3424
    g=Asset(prefix+'travel.glb','A380 • Gear and recesses')
    table=[];seen={};chapters={}
    def add(o):
        if o in seen:return seen[o]
        mat=pose(o.matrix_world)
        tag=o.get('Gear system')
        if not tag and 'Well source' not in o:
            i=idx[o.name]
            default=np.eye(4).ravel()
            err=np.max(np.abs(np.asarray(mat or default)-np.asarray(ref[i].get('matrix',default))))
            # The shutter centre of a fan can change through Blender's evaluation.
            if err<.00003:entry={'cruise':i}
            else:
                assert o.name.startswith(('E1 ','E2 ','E3 ','E4 ')),(o.name,err)
                entry={'cruise':i,'matrix':mat or default.tolist()}
        else:
            group={'N':'Nose gear','W':'Wing gears','B':'Body gears',None:'Wheel wells'}[tag]
            if o.data not in g.meshes:g.insert(o,o.name,None,0)
            entry=dict(name=o.name,path=['Gear retraction',group],mesh=g.meshes[o.data])
            if mat:entry['matrix']=mat
            if tag:
                prop={'system':tag}
                if 'Gear tyre' in o:prop['tyre']=True
                if 'Gear leaf' in o:prop['leaf']=True
                if o in part:prop['travel']=part[o]
                entry['props']=prop
        seen[o]=len(table);table.append(entry)
        return seen[o]
    for k in (43,44):
        s=sc[k];activate(s)
        ids=[add(o) for o in s.objects if o.type=='MESH']
        assert len(set(ids))==len(ids)
        shots=camera_check(s)
        for key,m in zip(shots,sorted(s.timeline_markers,key=lambda m:m.frame)):
            s.frame_set(m.frame)
            c=m.camera;d=c.data
            key.update(world=pose(c.matrix_world),focus=list(c['focus']),ortho=0.,lens=d.lens,
                       sx=d.shift_x,sy=d.shift_y,ev=c['exposure'])
        placed=sum(len(o.data.loop_triangles) for o in s.objects if o.type=='MESH')
        chapters[str(k)]=dict(items=ids,title=s.name[5:],cameras=shots,placed=placed)
        log(s.name,len(ids),'objects',placed,'triangles',len(shots),'cameras')
        s.frame_set(1)
    g.write()
    meta=dict(items=table,scenes=chapters,meshes=len(g.meshes),triangles=g.tris,tracks=[a.reshape(-1).tolist() for a in tracks],
              fps=24,frames=241,systems=sorted(systems))
    Path(prefix+'travel.json').write_text(json.dumps(meta,allow_nan=False,ensure_ascii=False,separators=(',',':')))
    log(len(table),'records and',sum('cruise' in o for o in table),'shared flight elements')

portable()
web()
