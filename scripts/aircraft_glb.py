"""Lightweight glTF assembler for the full-detail alternate configurations.

Read only the meshes which belong in the requested presentation. Write a fresh
binary, preserving the original index precision, surface normals and UVs.
The output uses no extensions other than the two PBR material extensions.
"""
from pathlib import Path
import os,json,struct,hashlib,copy,math
from functools import lru_cache
import numpy as np
from scipy.spatial.transform import Rotation
from gltf_read import File
root=Path(__file__).resolve().parents[1]
os.chdir(root)

def dump(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')

def decompose(m):
    if m is None:return np.array([0.,0.,0.,0.,0.,0.,1.,1.,1.,1.])
    a=np.asarray(m,dtype='f8').reshape((4,4)).T
    mat=a[:3,:3]
    scale=np.linalg.norm(mat,axis=0)
    assert min(scale)>1.e-10
    if np.linalg.det(mat)<0:scale[0]*=-1
    rot=Rotation.from_matrix(mat/scale)
    q=rot.as_quat()
    assert np.abs(rot.as_matrix()*scale-mat).max()<2.e-5
    return np.array([*a[:3,3],*q,*scale])

class Composite:
    def __init__(self,title,preserve_datablocks=False):
        self.preserve_datablocks=preserve_datablocks
        self.doc={'asset':{'version':'2.0','generator':'A380 Atlas   /   configuration writer'},
            'scene':0,'scenes':[{'nodes':[0],'name':title}],'nodes':[{'name':title,
            'rotation':[-math.sqrt(.5),0,0,math.sqrt(.5)]}],'extensionsUsed':[]}
        self.block=[]
        self.size=0
        self.groups={}
        self.known={}
        self.tri=0
        self.unique=0
        self.tricache={}
    def add(self,k,obj):
        t=self.doc.setdefault(k,[])
        i=len(t);t.append(obj)
        return i
    def once(self,k,v,code=None):
        token=(k,dump(v) if code is None else code)
        if token not in self.known:self.known[token]=self.add(k,v)
        return self.known[token]
    def data(self,buf,target=None,usage=None):
        # A run of zeros can be shared by multiple normal deltas. A position
        # delta also needs extrema and therefore its own tightly packed view.
        code=('binary',target,usage,len(buf),hashlib.sha256(buf).digest())
        if code in self.known:return self.known[code]
        view=dict(buffer=0,byteOffset=self.size,byteLength=len(buf))
        if target is not None:view['target']=target
        size=len(buf);pad=(-size)%4
        self.block.extend([buf,b'\0'*pad]);self.size+=size+pad
        key=self.add('bufferViews',view)
        self.known[code]=key
        return key
    @lru_cache(maxsize=None)
    def copy_access(self,f,k):
        obj=f.acc[k].copy()
        i=obj['bufferView'];v=f.doc['bufferViews'][i]
        obj['bufferView']=self.data(f.bytes(i),v.get('target'),(obj['type'],obj['componentType'],'min' in obj))
        return self.once('accessors',obj)
    @lru_cache(maxsize=None)
    def texture(self,f,i):
        t=f.doc['textures'][i].copy()
        img=f.doc['images'][t['source']].copy()
        img['bufferView']=self.data(f.bytes(img['bufferView']))
        t['source']=self.once('images',img,img['bufferView'])
        t['sampler']=self.once('samplers',f.doc['samplers'][t['sampler']])
        return self.once('textures',t,(t['source'],t['sampler']))
    @lru_cache(maxsize=None)
    def material(self,f,i):
        mat=copy.deepcopy(f.materials[i])
        def convert(d):
            for k,v in d.items():
                if isinstance(v,dict):
                    if k.endswith('Texture') and 'index' in v:v['index']=self.texture(f,v['index'])
                    else:convert(v)
        convert(mat)
        for k in mat.get('extensions',{}):
            if k not in self.doc['extensionsUsed']:self.doc['extensionsUsed'].append(k)
        return self.once('materials',mat)
    @lru_cache(maxsize=None)
    def geometry(self,f,i):
        obj=copy.deepcopy(f.meshes[i])
        tri=0
        for p in obj['primitives']:
            tri+=f.acc[p['indices']]['count']//3
            p['material']=self.material(f,p['material'])
            p['indices']=self.copy_access(f,p['indices'])
            for layer in [p['attributes'],*p.get('targets',[])]:
                for k,v in layer.items():layer[k]=self.copy_access(f,v)
        key=self.add('meshes',obj) if self.preserve_datablocks else self.once('meshes',obj,dump(obj['primitives']))
        if key not in self.tricache:
            self.tricache[key]=tri
            self.unique+=tri
        return key
    def node(self,parent,attrs):
        key=self.add('nodes',attrs)
        self.doc['nodes'][parent].setdefault('children',[]).append(key)
        return key
    def group(self,path,parent=0):
        for name in path:
            token=(parent,name)
            if token not in self.groups:self.groups[token]=self.node(parent,dict(name=name))
            parent=self.groups[token]
        return parent
    def component(self,f,i,name,group,matrix=None,props=None):
        mesh=self.geometry(f,i);self.tri+=self.tricache[mesh]
        data=dict(name=name,mesh=mesh)
        if matrix is not None:data['matrix']=matrix
        if props:data['extras']=props
        return self.node(group,data)
    def camera(self,group,title,world,lens,sensor=36,aspect=40/23):
        cam=dict(name=title,type='perspective',perspective={
            'aspectRatio':aspect,'yfov':2*math.atan(sensor/(2*lens*aspect)),'znear':.009,'zfar':6000.})
        return self.node(group,dict(name=title,matrix=world,camera=self.add('cameras',cam)))
    def samples(self,arr,dtype,timed=False):
        a=np.asarray(arr,dtype='<f4')
        assert np.isfinite(a).all() and len(a)
        key=self.data(a.tobytes())
        obj=dict(bufferView=key,componentType=5126,count=a.size if dtype=='SCALAR' else len(a),type=dtype)
        if timed:obj.update(min=[float(a.min())],max=[float(a.max())])
        return self.once('accessors',obj)
    def write(self,path):
        self.doc['buffers']=[dict(byteLength=self.size)]
        if not self.doc['extensionsUsed']:del self.doc['extensionsUsed']
        raw=dump(self.doc)
        raw+=b' '*((-len(raw))%4)
        size=28+len(raw)+self.size
        file=Path(path);file.parent.mkdir(exist_ok=True,parents=True)
        dst=file.with_suffix('.partial.glb')
        with dst.open('wb') as out:
            out.write(struct.pack('<4sIIII',b'glTF',2,size,len(raw),0x4e4f534a))
            out.write(raw)
            out.write(struct.pack('<II',self.size,0x004e4942))
            for part in self.block:out.write(part)
            assert out.tell()==size
        print(file,'nodes',len(self.doc['nodes']),'meshes',len(self.doc['meshes']),'triangles',self.tri,
              'unique',self.unique,'images',len(self.doc['images']),size,'bytes',flush=True)
        dst.replace(file)
