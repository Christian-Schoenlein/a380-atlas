"""Lossless geometry export from the Blender master to an ordinary glTF 2.0 binary.
One mesh per datablock, float positions and corner normals, independent material
draws, linked seats, real UVs and embedded images. Additional display meshes stay
in a separate intermediate file so the portable model has only the aircraft.
"""
import bpy,json,struct,zlib,os,math,numpy as np,shutil,time
from pathlib import Path
from mathutils import Matrix

root=Path(__file__).resolve().parents[1]
os.chdir(root)
expected=json.loads((root/'assets/measurements.json').read_text())
ID=np.eye(4,dtype=np.float32)
scenes=sorted(bpy.data.scenes,key=lambda x:x.name)
primary=scenes[0]
if __name__=='__main__':assert primary.name.startswith('01')
bpy.context.window.scene=primary
bpy.context.view_layer.update()
def array(source,key,channels=3,dtype=np.float32):
    v=np.empty((len(source),channels),dtype)
    source.foreach_get(key,v.reshape(-1))
    return v

def pngmask(img):
    w,h=img.size
    raw=np.empty(w*h*4,np.float32)
    img.pixels.foreach_get(raw)
    alpha=(np.clip(raw.reshape((h,w,4))[::-1,:,0],0.,1.)*255+.5).astype('u1')
    px=np.full((h,1+4*w),255,np.uint8);px[:,0]=0;px[:,4::4]=alpha
    def ch(k,d):return struct.pack('>I',len(d))+k+d+struct.pack('>I',zlib.crc32(k+d)&0xffffffff)
    return bytes.fromhex('89504e470d0a1a0a')+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+ch(b'IDAT',zlib.compress(px.tobytes(),6))+ch(b'IEND',b'')

def prop(o):
    d={}
    for k in o.keys():
        if k.startswith('_'):continue
        val=o[k]
        if isinstance(val,(str,int,bool,float)):d[k]=val
        elif hasattr(val,'to_list'):d[k]=val.to_list()
    return d

def pose(m):
    t=np.asarray(m,dtype='f')
    return None if np.array_equal(t,ID) else t.T.reshape(-1).tolist()

def find_texture(input):
    if not input.is_linked:return
    q=input.links[0].from_node
    if q.type=='TEX_IMAGE':return q

class Asset:
    def __init__(self,path,caption):
        self.target=Path(path)
        self.scratch=Path('build')/(self.target.stem+'-gltf.tmp')
        self.bin=open(self.scratch,'w+b')
        self.doc={'asset':{'version':'2.0','generator':'A380 Atlas / Blender geometry writer'},'scene':0,
                  'scenes':[{'nodes':[0],'name':caption}],'nodes':[{'name':caption,'rotation':[-math.sqrt(.5),0,0,math.sqrt(.5)],'children':[]}],
                  'meshes':[],'materials':[],'accessors':[],'bufferViews':[],'textures':[],'images':[],'samplers':[]}
        self.mats={};self.tex={};self.samplers={};self.meshes={};self.image={};self.ext=set()
        self.cnt=0;self.total=0;self.tris=0;self.start=time.monotonic()
    def add(self,key,item):
        dst=self.doc[key];dst.append(item);return len(dst)-1
    def chunk(self,data,target=None):
        data=memoryview(data).cast('B')
        item={'buffer':0,'byteOffset':self.bin.tell(),'byteLength':len(data)}
        if target:item['target']=target
        self.bin.write(data)
        self.bin.write(b'\0'*(-len(data)%4))
        return self.add('bufferViews',item)
    def access(self,data,extent=False,indices=False):
        data=np.ascontiguousarray(data)
        v=self.chunk(data,34963 if indices else 34962)
        d=dict(bufferView=v,count=len(data),type='SCALAR' if indices else 'VEC'+str(data.shape[1]),
               componentType=5126 if not indices else 5123 if data.dtype==np.uint16 else 5125)
        if extent:d.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        return self.add('accessors',d)
    def texture(self,tex,mask=False):
        img=tex.image
        key=(img,tex.extension,mask)
        if key in self.tex:return {'index':self.tex[key]}
        imagekey=(img,mask)
        if imagekey not in self.image:
            payload=pngmask(img) if mask else img.packed_file.data
            mime='image/png' if payload[:4]==b'\x89PNG' else 'image/jpeg'
            assert mime=='image/png' or payload[:2]==b'\xff\xd8',img.name
            self.image[imagekey]=self.add('images',dict(name=img.name,mimeType=mime,bufferView=self.chunk(payload)))
        wrap=10497 if tex.extension=='REPEAT' else 33071
        if wrap not in self.samplers:self.samplers[wrap]=self.add('samplers',dict(magFilter=9729,minFilter=9987,wrapS=wrap,wrapT=wrap))
        self.tex[key]=self.add('textures',dict(name=img.name,source=self.image[imagekey],sampler=self.samplers[wrap]))
        return {'index':self.tex[key]}
    def material(self,m):
        if m in self.mats:return self.mats[m]
        bs=next(node for node in m.node_tree.nodes if node.type=='BSDF_PRINCIPLED').inputs
        pbr=dict(baseColorFactor=[min(1.,max(0.,q)) for q in m.diffuse_color],metallicFactor=bs['Metallic'].default_value,roughnessFactor=bs['Roughness'].default_value)
        base=find_texture(bs['Base Color'])
        emit=find_texture(bs['Emission Color'])
        alpha=find_texture(bs['Alpha'])
        d={'name':m.name,'pbrMetallicRoughness':pbr,'doubleSided':True}
        box=None;map_uv=False
        if base:
            pbr['baseColorTexture']=self.texture(base)
            pbr['baseColorFactor']=[1,1,1,1];map_uv=True
            if base.projection=='BOX':
                n=base.inputs['Vector'].links[0].from_node
                box=list(n.inputs[1].default_value)
        if alpha:
            d['alphaMode']='MASK';d['alphaCutoff']=.33
            if not base:
                pbr['baseColorTexture']=self.texture(alpha,True)
                map_uv=True
        if pbr['baseColorFactor'][3]<.999:
            d['alphaMode']='BLEND';pbr['baseColorFactor'][3]=.4 if 'windshield' in m.name else .49
        amount=bs['Emission Strength'].default_value
        if amount>0.:
            if emit:d['emissiveTexture']=self.texture(emit);map_uv=True
            d['emissiveFactor']=[min(1.,amount)*q for q in ([1.,1.,1.] if emit else list(bs['Emission Color'].default_value)[:3])]
            if amount>1:
                k='KHR_materials_emissive_strength'
                self.ext.add(k);d['extensions']={k:{'emissiveStrength':amount}}
        if bs['Coat Weight'].default_value>.01:
            k='KHR_materials_clearcoat';self.ext.add(k)
            d.setdefault('extensions',{})[k]={'clearcoatFactor':bs['Coat Weight'].default_value,'clearcoatRoughnessFactor':bs['Coat Roughness'].default_value}
        self.mats[m]=(self.add('materials',d),map_uv,box)
        return self.mats[m]
    def geometry(self,m):
        if m in self.meshes:return self.meshes[m]
        verts=array(m.vertices,'co')
        triangles=m.loop_triangles
        tris=array(triangles,'loops',3,np.int32)
        src=array(m.loops,'vertex_index',1,np.int32).ravel()
        mat=array(triangles,'material_index',1,np.int32).ravel()
        n=array(m.corner_normals,'vector')
        size=np.linalg.norm(n,axis=1)
        n[size<1.e-7]=(0,0,1)
        n/=np.maximum(1.e-7,np.linalg.norm(n,axis=1))[:,None]
        assert np.isfinite(n).all() and np.isfinite(verts).all()
        uv=array(m.uv_layers.active.data,'uv',2) if m.uv_layers else None
        primitives=[]
        for k in np.unique(mat):
            material,tex,box=self.material(m.materials[int(k)])
            tri=tris[mat==k];loops=tri.reshape(-1)
            ids=src[loops]
            xyz=verts[ids]
            normals=n[loops]
            u=None
            if box:
                # The cabin carpet and ash veneer use box projection in Cycles.
                # Project the dominant axis per triangle so the UV plane doesn't
                # change partway across a face.
                plane=np.abs(normals.reshape((-1,3,3)).mean(axis=1)).argmax(axis=1).repeat(3)
                p=xyz*np.asarray(box,dtype='f')
                u=np.column_stack((np.where(plane==0,p[:,1],p[:,0]),np.where(plane==2,p[:,1],p[:,2])))
            elif tex:
                if uv is None:raise ValueError((m.name,m.materials[int(k)].name,'missing UVs'))
                u=uv[loops].copy()
            # Preserve every sharp corner and UV seam. The source triangle
            # order is unchanged inside each material.
            key=[ids[:,None],normals.view('i4')]
            if u is not None:
                assert np.isfinite(u).all()
                u[:,1]=1-u[:,1];key.append(u.view('i4'))
            key=np.ascontiguousarray(np.concatenate(key,axis=1))
            _,unique,indices=np.unique(key.view(np.dtype((np.void,key.shape[1]*4))).ravel(),return_index=True,return_inverse=True)
            indices=indices.astype(np.uint16 if len(unique)<=65535 else np.uint32).ravel()
            attributes={'POSITION':self.access(xyz[unique],True),'NORMAL':self.access(normals[unique])}
            if u is not None:attributes['TEXCOORD_0']=self.access(u[unique])
            primitive=dict(attributes=attributes,indices=self.access(indices,indices=True),material=material,mode=4)
            self.targets(m,primitive,ids[unique],loops[unique])
            primitives.append(primitive)
        self.tris+=len(tris)
        self.meshes[m]=self.add('meshes',dict(name=m.name,primitives=primitives))
        if len(self.meshes)%300==0:
            print(self.target.name,len(self.meshes),self.tris,'triangles',round(self.bin.tell()/1.e6,1),'MB',round(time.monotonic()-self.start,1),'s',flush=True)
        return self.meshes[m]
    def targets(self,mesh,primitive,vids,loops):
        pass
    def insert(self,o,n,matrix,parent):
        self.total+=len(o.data.loop_triangles)
        self.cnt+=1
        data={'name':n,'mesh':self.geometry(o.data)}
        if matrix is not None:data['matrix']=matrix
        meta=prop(o)
        if meta:data['extras']=meta
        self.doc['nodes'][parent].setdefault('children',[]).append(self.add('nodes',data))
    def write(self):
        size=self.bin.tell();self.bin.seek(0)
        self.doc['buffers']=[dict(byteLength=size)]
        if self.ext:self.doc['extensionsUsed']=sorted(self.ext)
        for k in ['images','textures','samplers']:
            if not self.doc[k]:del self.doc[k]
        js=json.dumps(self.doc,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
        js+=b' '*(-len(js)%4)
        self.target.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.target.with_suffix('.partial')
        with tmp.open('wb') as f:
            f.write(struct.pack('<4sIIII',b'glTF',2,28+len(js)+size,len(js),0x4e4f534a))
            f.write(js)
            f.write(struct.pack('<II',size,0x004e4942))
            shutil.copyfileobj(self.bin,f,4*1024*1024)
        self.bin.close();self.scratch.unlink()
        assert tmp.stat().st_size==28+size+len(js)
        tmp.replace(self.target)
        print('GLB',self.target,self.cnt,'nodes',len(self.meshes),'meshes',self.total,'triangles',self.tris,'unique',len(self.image),'images',self.target.stat().st_size,'bytes',flush=True)


def lens_table():
    # Keep the look-at point, which is not part of a Blender camera matrix.
    # Original cameras are declared in rig.py, show cameras carry it as data.
    import ast
    found={}
    for call in ast.walk(ast.parse(Path('src/rig.py').read_text())):
        if isinstance(call,ast.Call) and getattr(call.func,'id','')=='add' and len(call.args)>2:
            try:found[ast.literal_eval(call.args[0])]=ast.literal_eval(call.args[2])
            except (TypeError,ValueError):pass
    # Close-ups installed when the tour is assembled also use literal look-at points.
    for loop in ast.walk(ast.parse(Path('src/exhibition.py').read_text())):
        if not isinstance(loop,ast.For) or not isinstance(loop.iter,ast.List):continue
        if [getattr(x,'id',None) for x in getattr(loop.target,'elts',[])]!=['name','eye','target','f','ev']:continue
        for name,_,target,*_ in ast.literal_eval(loop.iter):found[name]=target
    return found

def export():
    Path("build").mkdir(exist_ok=True)
    whole=Asset('output/A380-841.glb','Airbus A380-841 • D-AIMK')
    paths={}
    def write_group(c,parents=(),parent=0):
        if c.name.startswith(('Studio •','Views •')):return
        if not any(o.type=='MESH' for o in c.all_objects):return
        group=whole.add('nodes',{'name':c.name,'children':[]})
        whole.doc['nodes'][parent].setdefault('children',[]).append(group)
        path=(*parents,c.name)
        for o in c.objects:
            if o.type!='MESH':continue
            assert o not in paths
            paths[o]=path
            whole.insert(o,o.name,pose(o.matrix_world),group)
        for child in c.children:write_group(child,path,group)
    for c in primary.collection.children:write_group(c)
    assert (whole.cnt,whole.total,len(whole.meshes))==(expected['instances'],expected['triangles'],expected['unique_meshes'])
    assert len({o['seat_id'] for o in paths if 'seat_id' in o})==509
    whole.write()
    more=Asset('build/cuts.glb','A380 • section display parts')
    items=[];by_key={};exhibits={}
    focus=lens_table()
    def entry(o,path,base):
        m=o.data
        matrix=base@o.matrix_world
        key=(o,tuple(pose(matrix) or ()))
        if key in by_key:return by_key[key]
        if m in whole.meshes:k=whole.meshes[m]
        else:
            if m not in more.meshes:more.insert(o,o.name,None,0)
            k=more.meshes[m]+len(whole.meshes)
        # A collection from the master is more informative than a show label.
        here=paths.get(o,path)
        by_key[key]=i=len(items)
        info=dict(name=o.name,mesh=k,path=here)
        t=pose(matrix)
        if t:info['matrix']=t
        d=prop(o)
        if d:info['props']=d
        items.append(info)
        return i
    for s in scenes:
        bpy.context.window.scene=s
        s.frame_set(1);bpy.context.view_layer.update()
        listing=[];markers=[]
        def see(c,path=(),base=Matrix.Identity(4)):
            if c.name.endswith(' • Backdrop') or c.name.startswith(('Studio •','Views •')):return
            path=(*path,c.name)
            for o in c.objects:
                if o.hide_render:continue
                if o.type=='MESH':
                    listing.append(entry(o,path,base))
                elif o.type=='EMPTY' and o.instance_collection:
                    inst=o.instance_collection
                    see(inst,path,base@o.matrix_world@Matrix.Translation(-inst.instance_offset))
            for sub in c.children:see(sub,path,base)
        for c in s.collection.children:see(c)
        for marker in sorted(s.timeline_markers,key=lambda marker:marker.frame):
            camera=marker.camera;d=camera.data
            target=camera.get('focus',focus.get(camera.name))
            markers.append(dict(name=camera.name,frame=marker.frame,world=pose(camera.matrix_world),
                              focus=list(target) if target is not None else None,
                              lens=d.lens,ortho=d.ortho_scale if d.type=='ORTHO' else 0.,
                              sx=d.shift_x,sy=d.shift_y,ev=camera.get('exposure',.15)))
        assert len(listing)==len(set(listing)) and len(listing)>0,s.name
        exhibits[s.name[:2]]=dict(title=s.name[5:],items=listing,cameras=markers)
        print(s.name,len(listing),'meshes',len(markers),'viewpoints',flush=True)
    assert len(exhibits['01']['items'])==expected['instances']
    assert len(exhibits)==23 and sum(len(s['cameras']) for s in exhibits.values())==246
    assert all(x['focus'] is not None for s in exhibits.values() for x in s['cameras'])
    more.write()
    bpy.context.window.scene=primary
    Path('build/catalogue.json').write_text(json.dumps(dict(items=items,scenes=exhibits,extra=dict(meshes=len(more.meshes),triangles=more.total)),separators=(',',':'),ensure_ascii=False,allow_nan=False))
    print('CATALOGUE',len(items),'placements',len(whole.meshes)+len(more.meshes),'unique meshes',
          'no target for',[x['name'] for s in exhibits.values() for x in s['cameras'] if x['focus'] is None])
if __name__=='__main__':export()
