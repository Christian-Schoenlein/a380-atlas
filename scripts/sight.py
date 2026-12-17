"""Check finite lines in the master aircraft using indexed triangle geometry."""
from pathlib import Path
import math,sys,os,ctypes as ct,json,subprocess
import numpy as np
from gltf_read import File
root=Path(__file__).resolve().parents[1]
os.chdir(root)
index=json.loads(Path('build/catalogue.json').read_text())
objects=index['items'];ids=index['scenes']['01']['items']
def matrix(o):return np.array(o.get('matrix',np.eye(4)),dtype='f').reshape(4,4).T
def cast(pairs,path='output/A380-841.glb',report=True):
    pairs=np.ascontiguousarray(pairs,dtype='f')
    assert pairs.shape[1:]==(2,3) and np.isfinite(pairs).all()
    lo=pairs.min(axis=(0,1));hi=pairs.max(axis=(0,1))
    src=Path('scripts/sight.cpp')
    binary=Path('build/sight.so')
    if not binary.exists() or binary.stat().st_mtime<src.stat().st_mtime:
        subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',str(src),'-o',str(binary)],check=True)
    lib=ct.CDLL(str(binary));P=ct.c_void_p
    setup=lib.setup;test=lib.test_mesh
    setup.restype=test.restype=None
    setup.argtypes=[P,ct.c_int,P,P]
    test.argtypes=[P,P,ct.c_int,ct.c_int]
    n=len(pairs)
    frac=np.ones(n,'f');idx=np.full(n,-1,'i4')
    setup(pairs.ctypes.data,n,frac.ctypes.data,idx.ctypes.data)
    file=File(path);count=0
    for i in ids:
        o=objects[i];T=matrix(o)
        for p in file.meshes[o['mesh']]['primitives']:
            a=file.acc[p['attributes']['POSITION']]
            g=T[:3,:3]*np.asarray(a['min'])
            h=T[:3,:3]*np.asarray(a['max'])
            if np.any((np.minimum(g,h).sum(axis=1)+T[:3,3])>hi) or np.any((np.maximum(g,h).sum(axis=1)+T[:3,3])<lo):continue
            pts=np.ascontiguousarray(file.get(p['attributes']['POSITION'])@T[:3,:3].T+T[:3,3],dtype='f')
            triangles=np.ascontiguousarray(file.get(p['indices']),dtype='u4')
            test(pts.ctypes.data,triangles.ctypes.data,triangles.size,i)
            count+=triangles.size//3
    if report:print(f'Cast {n:,} segments against {count:,} triangles',flush=True)
    return frac,idx
