"""Small, memory-mapped reader for the project's tightly packed GLB streams."""
import mmap,struct,json
import numpy as np
from pathlib import Path
from io import BytesIO

class File:
    def __init__(self,path):
        self.path=Path(path)
        with self.path.open('rb') as f:self.map=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
        fmt,version,size,n,key=struct.unpack_from('<4sIIII',self.map)
        assert fmt==b'glTF' and version==2 and size==len(self.map) and key==0x4e4f534a
        self.doc=json.loads(self.map[20:20+n])
        size,key=struct.unpack_from('<II',self.map,20+n)
        self.offset=28+n
        assert key==0x004e4942 and self.offset+size==len(self.map)
        self.meshes=self.doc['meshes'];self.acc=self.doc['accessors']
        self.materials=self.doc['materials']
    def bytes(self,key):
        view=self.doc['bufferViews'][key]
        assert view['buffer']==0 and 'byteStride' not in view
        pos=self.offset+view.get('byteOffset',0)
        return memoryview(self.map)[pos:pos+view['byteLength']]
    def get(self,i):
        acc=self.acc[i]
        assert not acc.get('byteOffset')
        dtype={5126:'<f4',5125:'<u4',5123:'<u2'}[acc['componentType']]
        buf=np.frombuffer(self.bytes(acc['bufferView']),dtype)
        return buf if acc['type']=='SCALAR' else buf.reshape((acc['count'],-1))
    def picture(self,k):
        from PIL import Image
        obj=self.doc['images'][k]
        return Image.open(BytesIO(self.bytes(obj['bufferView'])))
    def geometry(self,p):
        attr=p['attributes']
        return (self.get(attr['POSITION']),self.get(attr['NORMAL']),
                self.get(attr['TEXCOORD_0']) if 'TEXCOORD_0' in attr else None,
                self.get(p['indices']).astype('u4'),self.materials[p['material']])
    def info(self):
        prims=[p for m in self.meshes for p in m['primitives']]
        print(self.path,'records',len(self.meshes),'primitives',len(prims),'materials',len(self.materials))
        print('vertices',sum(self.acc[p['attributes']['POSITION']]['count'] for p in prims),
              'triangles',sum(self.acc[p['indices']]['count']//3 for p in prims),
              'textured',sum('TEXCOORD_0' in p['attributes'] for p in prims))
        for mode in ('MASK','BLEND'):
            print(mode,[(q['name'],q['pbrMetallicRoughness'].get('baseColorTexture',{}).get('index')) for q in self.materials if q.get('alphaMode')==mode])

if __name__=='__main__':
    for name in ('output/A380-841.glb','build/cuts.glb'):File(name).info()
