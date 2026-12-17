"""Write a full-scale looping glTF of the running cutaway and four web variants."""
from pathlib import Path
import math,sys,os,json
import bpy
import numpy as np
from mathutils import Matrix
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'scripts'),str(root/'src')]
os.chdir(root)
from portable import Asset,pose
from trent_display import SPEED,SHORT,LEVEL,TITLES,LENGTH

sc={int(s.name[:2]):s for s in bpy.data.scenes}
assert sorted(sc)==list(TITLES)
speed={SHORT[q]:v for q,v in SPEED.items()}
layers={SHORT[q]:v for q,v in LEVEL.items()}
def load(k):
    s=sc[k]
    bpy.context.window.scene=s
    s.frame_set(1)
    bpy.context.view_layer.update()
    return s
def accessory(g,array,dim):
    array=np.asarray(array,dtype=np.float32)
    info={'bufferView':g.chunk(np.ascontiguousarray(array)),'componentType':5126,'count':len(array),'type':dim}
    if dim=='SCALAR':
        info['min']=[float(array.min())];info['max']=[float(array.max())]
    return g.add('accessors',info)
def portable():
    s=load(37)
    g=Asset(os.getenv('ENGINE_GLB','output/Portable/Trent 970.glb'),'Trent 970 • Running cutaway')
    g.doc['animations']=[]
    nodes=g.doc['nodes']
    top=nodes[0]
    groups={}
    for key in ('Fixed','LP','IP','HP'):
        groups[key]=g.add('nodes',{'name':key+' • Shaft' if key!='Fixed' else 'Stationary assembly','children':[]})
        top['children'].append(groups[key])
    for ob in s.objects:
        if ob.type=='MESH':
            g.insert(ob,ob.name,pose(ob.matrix_world),groups[ob['Spool']])
    clip={'name':'Three coaxial rotors','channels':[],'samplers':[]}
    times=np.arange(LENGTH+1,dtype=float)/24
    block=accessory(g,times,'SCALAR')
    for key,v in speed.items():
        a=times*math.pi*v/(LENGTH/24)
        q=np.stack((np.sin(a),np.zeros_like(a),np.zeros_like(a),np.cos(a)),1)
        assert np.min(np.sum(q[1:]*q[:-1],axis=1))>.99
        sample=accessory(g,q,'VEC4')
        clip['channels'].append({'sampler':len(clip['samplers']),'target':{'node':groups[key],'path':'rotation'}})
        clip['samplers'].append({'input':block,'output':sample,'interpolation':'LINEAR'})
    g.doc['animations'].append(clip)
    g.doc['asset']['extras']={'units':'metres','rotations_per_eight_seconds':speed,'configuration':'Cutaway with illustrative speeds'}
    g.write()

def web():
    g=Asset('build/rotor.glb','Trent 970 • Study meshes')
    objs=[];scenes={}
    aliases={}
    for k in TITLES:
        s=load(k)
        seq=[];shots=[]
        title=TITLES[k]
        for o in s.objects:
            if o.type!='MESH':continue
            if o.data not in g.meshes:g.insert(o,o['Piece'],None,0)
            i=g.meshes[o.data]
            matrix=pose(o.matrix_world)
            key=(i,tuple(matrix or []))
            if key not in aliases:
                aliases[key]=len(objs)
                label=o['Piece']
                rec=dict(name=label,path=['Trent 970 • Study',o['Assembly']],mesh=i,
                         props=dict(shaft=o['Spool'],layer=o['Layer'],half=o['Half']))
                if o.get('Count per ring'):rec['props']['count']=o['Count per ring']
                if matrix:rec['matrix']=matrix
                objs.append(rec)
            seq.append(aliases[key])
        assert len(seq)==len(set(seq))
        for i,m in enumerate(sorted(s.timeline_markers,key=lambda m:m.frame),1):
            o=m.camera;d=o.data
            s.frame_set(m.frame)
            assert s.camera==o and m.name==o.name.split('•')[-1].strip()
            shots.append(dict(name=m.name,frame=i,native=m.frame,world=pose(o.matrix_world),focus=list(o['focus']),
                 ortho=d.ortho_scale if d.type=='ORTHO' else 0.,lens=d.lens,sx=d.shift_x,sy=d.shift_y,ev=o['exposure']))
        s.frame_set(1)
        placed=sum(len(o.data.loop_triangles) for o in s.objects if o.type=='MESH')
        scenes[str(k)]=dict(title=title,cameras=shots,items=seq,placed=placed)
        print(k,title,len(seq),'placements',placed,'triangles',len(shots),'cameras')
    g.write()
    meta={'meshes':len(g.meshes),'triangles':g.tris,'items':objs,'scenes':scenes,'rates':speed,'height':layers,
          'period':LENGTH/24,'spinning':['37','40']}
    Path('build/rotor.json').write_text(json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    print(len(objs),'unique transforms,',g.tris,'triangles')

if os.getenv('ENGINE_PORTABLE','1')=='1':portable()
web()
