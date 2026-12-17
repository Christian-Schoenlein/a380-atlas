"""Refresh the forward landing in the 20 mm cabin walk masks.

Run .venv/bin/python -B viewer/skyway/inspector/landing/footing.py after
changing the geometry. Reads the GLB and the original walk, writes only
the compressed web override. A clean checkout needs the standard walk
inputs (build/catalogue.json, build/walk.json, build/walk_path.json).
"""
from pathlib import Path
import base64
import ctypes as ct
import json
import os
import subprocess
import sys
import tempfile
import zlib

import cv2
import numpy as np

from blender import NAMES, SURROUND, remap
from route import climb, pose

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import walk_map as wm


def measure():
    with tempfile.TemporaryDirectory() as work:
        lib = Path(work)/'walking.so'
        subprocess.run([os.environ.get('CXX', 'clang++'), '-O3', '-fPIC', '-shared',
                        '-std=c++17', 'scripts/walk_raster.cpp', '-o', str(lib)], check=True)
        raster = ct.CDLL(str(lib)).draw
    raster.restype = None
    ptr = ct.c_void_p
    raster.argtypes = [ptr, ptr, ct.c_int, ct.c_int, ptr, ct.c_int, ct.c_int, ct.c_int, ptr]
    cells = np.zeros((2, wm.N, wm.H, wm.W), 'i4')

    def draw(vertices, indices, item):
        xyz = np.array(vertices, dtype='f', order='C', copy=True)
        xyz[:, :2] -= wm.ORIGIN
        xyz[:, :2] /= wm.STEP
        triangles = np.ascontiguousarray(indices, dtype='u4')
        raster(xyz.ctypes.data, triangles.ctypes.data, triangles.size, item+1,
               wm.bands.ctypes.data, 2*wm.N, wm.W, wm.H, cells.ctypes.data)

    glb = wm.File('output/A380-841.glb')
    names = {name: key for key, name in NAMES.items()}
    for item in wm.ids:
        obj = wm.objects[item]
        matrix = np.asarray(obj.get('matrix', np.eye(4)), dtype='f').reshape(4,4).T
        kind = names.get(obj['name'])
        for prim in glb.meshes[obj['mesh']]['primitives']:
            acc = prim['attributes']['POSITION']
            bounds = glb.acc[acc]
            a, b = [matrix[:3,:3]*np.asarray(bounds[key]) for key in ('min','max')]
            lo = np.minimum(a,b).sum(axis=1) + matrix[:3,3]
            hi = np.maximum(a,b).sum(axis=1) + matrix[:3,3]
            if hi[0] < 5 or lo[0] > 58 or hi[1] < -3.6 or lo[1] > 3.6:
                continue
            if (hi[2] < wm.bands[0,0,0] or lo[2] > wm.bands[-1,-1,-1] or
                 (lo[2] > wm.bands[0,-1,-1] and hi[2] < wm.bands[-1,0,0])):
                continue
            v = glb.get(acc)
            if kind:
                v = np.asarray([remap(kind, *point) for point in v], dtype='f')
            draw(v @ matrix[:3,:3].T + matrix[:3,3], glb.get(prim['indices']), item)
        if kind == 'entry':
            # Solid rounded jambs use the conservative full box envelope.
            corners = np.asarray([[i,j,k] for k in (-1,1) for j in (-1,1) for i in (-1,1)])
            faces = [[0,1,3,2],[4,5,7,6],[0,2,6,4],[1,3,7,5],[0,1,5,4],[2,3,7,6]]
            ix = np.asarray(faces)[:, [0,1,2,2,3,0]]
            for x,y,z,dx,dy,dz,*_ in SURROUND:
                for side in (-1,1):
                    draw(corners*[dx/2,dy/2,dz/2] + [x,side*y,z], ix, item)
    return cells


def overrides():
    cells = measure()
    old = json.loads(Path('build/walk.json').read_text())
    chair = np.array([False] + ['seat_id' in o.get('props',{}) for o in wm.objects])
    masks = []
    output = []
    for k,d in enumerate(wm.margins(cells)):
        allowed = wm.pathset(d)[1]
        masks.append(allowed)
        plan = np.zeros_like(allowed, dtype='u1')
        plan[d[0]>.02] = 1
        plan[cells[k,2]!=0] = 2
        plan[chair[cells[k,2]]] = 3
        plan[allowed] = 4
        plan[d[0]==0] = 0
        clearance = cv2.distanceTransform(allowed.astype('u1'), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        pixels = np.uint8(np.round(np.minimum(clearance*4,255)))
        for channel, field in enumerate([pixels, plan]):
            key = ['clearance','plan'][channel]
            raw = zlib.decompress(base64.b64decode(old['decks'][k][key]))
            previous = np.frombuffer(raw, dtype='u1').reshape(field.shape)
            j,i = np.where(field != previous)
            if not len(i):
                continue
            x,y,w,h = map(int,(i.min(),j.min(),np.ptp(i)+1,np.ptp(j)+1))
            assert x+w < (13-wm.ORIGIN[0])/wm.STEP
            content = zlib.compress(field[y:y+h,x:x+w].tobytes(), 9)
            output.append([k,channel,x,y,w,h,base64.b64encode(content).decode()])
            print(k,key,'changed cells',len(i),'window',x,y,w,h,'bytes',len(content))
            if key == 'clearance':
                print('Net walking space change', round((int(allowed.sum())-np.count_nonzero(previous))*wm.STEP**2,4),'m²')
    for k in range(2):
        x,y = old['stairs'][0][-1 if k else 0][:2]
        assert masks[k][wm.address(climb(x),y)]
    index = json.loads(Path('build/walk_path.json').read_text())
    for i,(p,section) in enumerate(zip(index['positions'], index['sections'])):
        if section in (1,3):
            continue
        x,y,*_ = pose(p,i)
        assert masks[int(section==2)][wm.address(x,y)], (i, section, x, y)
    print('All non-stair frames and both landing contacts clear.')
    return output


if __name__ == '__main__':
    values = overrides()
    (HERE/'footprint.json').write_text(json.dumps(values,separators=(',',':'))+'\n')
