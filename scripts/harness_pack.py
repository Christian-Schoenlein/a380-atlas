"""Restore the two fan-case weave finishes on the exact web vertices."""
import base64,json,zlib
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
import meshoptimizer as opt
from gltf_read import File

def decode(m,l):
    bank,offset=m[l+'f']
    blob=zlib.decompress(Path('build/web',bank+'.bin').read_bytes())
    tex,alpha,n,_,stride,length,_,span,*_=m[l][0]
    assert tex==-1 and alpha==0 and stride in (12,16) and n<65536
    v=opt.decode_vertex_buffer(n,stride,blob[offset:offset+length],np.dtype((np.uint8,stride))).reshape(n,-1)
    w=v.view('<u2')
    q=w[:,:3].astype('i')
    if stride==16:q+=v[:,12:15].astype('i')<<16
    return q*span[3:6]+span[:3],w[:,3],np.linalg.norm(span[3:6])*.511

def main():
    source=np.load('build/harness/coordinates.npz')
    meshmap=File('output/A380-841.glb')
    lookup={m['name']:i for i,m in enumerate(meshmap.meshes)}
    names=json.loads(Path('qa/coatings/names.json').read_text())
    ids={label:int(i) for i,a in names.items() for label in a}
    manifest=json.loads(Path('build/web/manifest.json').read_text())
    bindings={}
    for name in source.files:
        title,mat=name.split('|')
        mid=lookup[title]
        main=source[name]
        tree=cKDTree(main[:,:3])
        for level in ('l','h'):
            points,finishes,limit=decode(manifest['meshes'][mid],level)
            vertices=np.flatnonzero(finishes==ids[mat])
            if not len(vertices):continue
            dist,closest=tree.query(points[vertices])
            assert dist.max()<=limit+.000001,(name,dist.max(),limit)
            u,v=main[closest,3:].T
            assert np.min(u)>=0 and np.max(u)<=1 and np.min(v)>=0 and np.max(v)<128
            # A circular first coordinate survives the welded seam. Preserve
            # 1/512 of a full turn along the length of the harness.
            row=np.stack([vertices,np.rint(u*65535),np.rint(v*512)],axis=1).astype('<u2')
            bindings.setdefault(str(mid)+level,[]).append(row)
    weave=np.asarray(Image.open('assets/accessories/weave.png').convert('L'))[::-1]/255.
    assert weave.shape==(256,256)
    linear=np.rint(255*((weave+.055)/1.055)**2.4).astype('B')
    result={'fibre':base64.b64encode(linear).decode(),'links':{}}
    for key,parts in bindings.items():
        rows=np.concatenate(parts)
        rows=rows[rows[:,0].argsort()]
        assert len(np.unique(rows[:,0]))==len(rows)
        result['links'][key]=base64.b64encode(rows.T.tobytes()).decode()
        print(key,len(rows),'vertices')
    Path('build/photometry/harness.json').write_text(json.dumps(result,separators=(',',':')))

if __name__=='__main__':main()
