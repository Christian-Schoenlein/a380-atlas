"""Read the flight geometry and radiometry directly from the A380 Light masters."""
import os
import json
import base64
import functools
from pathlib import Path
import zlib

import meshoptimizer as meshopt
import numpy as np

repo = Path(__file__).resolve().parents[2]
os.chdir(repo)
source = Path("build/web")
light = Path(os.getenv("LIGHT_EDITION", "output/A380 Light"))
if not light.is_dir() and Path("build/for-m5").is_dir():
    light = Path("build/for-m5")
data = light / "Atlas"
dest = Path("build/skyway/air")
tmp = Path("build/skyway/tmp")
qa = Path("qa/skyway/air")
for p in (dest,tmp,qa):
    p.mkdir(parents=True,exist_ok=True)

def read_part(key):
    s = (data / (key+".js")).read_text()
    prefix = 'window.aircraftBlock("'+key+'","'
    assert s.startswith(prefix), key
    return base64.b64decode(s[len(prefix):].split('"')[0])

def raw(key):
    return zlib.decompress(read_part(key))

@functools.lru_cache(maxsize=12)
def packet(name):
    return zlib.decompress((source / (name+".bin")).read_bytes()), (
        np.frombuffer(raw("ao-"+name), "u1").reshape(-1,2) if name in lights["ambient"] else None)

lights = json.loads(raw("radiance"))
catalog = json.loads((source / "manifest.json").read_text())
items, meshes = catalog["items"], catalog["meshes"]
stages = catalog["scenes"]
assembly = catalog["assembly"]
flying = stages["25"]["items"]
assignment = {i: assembly["groups"][j]["code"] for i,j in zip(stages["45"]["items"],assembly["membership"])}
originals = {items[i]["name"]: v for i,v in assignment.items()}

def index_visibility():
    chunks = {}
    for entry in meshes:
        for level in ("l","h"):
            if level+"f" in entry:
                key,offset = entry[level+"f"]
                chunks.setdefault(key,[]).append((offset,level,entry))
    for group in chunks.values():
        n = 0
        for offset,level,entry in sorted(group, key=lambda x:x[0]):
            entry["ao"+level] = n
            n += sum(p[2] for p in entry[level])
index_visibility()

def matrix(i):
    return np.asarray(items[i]["matrix"],"f").reshape(4,4).T if "matrix" in items[i] else np.eye(4,dtype="f")

def geometry(i,detail=False):
    """Expand actual Blender-space positions and transform normals before merging batches."""
    m = meshes[items[i]["mesh"]]
    lod = "h" if detail and "hf" in m else "l"
    name,offset = m[lod+"f"]
    buf,occlusion = packet(name)
    ao = m["ao"+lod]
    mat = matrix(i)
    for tex,alpha,n,nindex,stride,vbytes,ibytes,span,*other in m[lod]:
        assert not other, (i,other)
        v = meshopt.decode_vertex_buffer(n,stride,buf[offset:offset+vbytes],np.dtype((np.uint8,stride))).reshape(n,-1)
        offset += vbytes
        ix = meshopt.decode_index_buffer(nindex,4,buf[offset:offset+ibytes]).reshape(-1,3)
        offset += ibytes
        w = v.view("<u2")
        q = w[:,:3].astype("i")
        if stride > (16 if tex>=0 else 12):
            q += v[:,-4:-1].astype("i")<<16
        p = (q*span[3:6]+span[:3]).astype("f") @ mat[:3,:3].T + mat[:3,3]
        normal = v[:,8:11].view("i1").astype("f") @ np.linalg.inv(mat[:3,:3])
        normal /= np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-10)
        if np.linalg.det(mat[:3,:3])<0:
            ix = ix[:,[0,2,1]]
        acc = np.full((n,2),255,"B") if occlusion is None else occlusion[ao:ao+n]
        ao += n
        assert acc.shape==(n,2) and ix.max()<n and np.isfinite(p).all()
        uv = None if tex<0 else (w[:,6:8]*span[8:10]+span[6:8]).astype("f")
        yield p,normal,w[:,3],acc,ix,alpha,tex,uv

def json_bytes(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
