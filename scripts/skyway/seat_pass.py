"""Blender background pass for the visible geometry of seats in the scan.
Run on the companion A380 Sections.blend, then run seat_paths.py in the venv.
"""
from pathlib import Path
import bpy
import ctypes as ct
import json
import os
import subprocess
import zlib

import numpy as np

root=Path(__file__).resolve().parents[2]
os.chdir(root)
scan=json.loads(zlib.decompress(Path('build/skyway/sections/scan.bin').read_bytes()))
out=Path('build/skyway/tmp/section-ids')
out.mkdir(exist_ok=True,parents=True)
libpath=out/'seat-pass.so'
subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',
                'scripts/skyway/seat_projection.cpp','-o',str(libpath)],check=True)
lib=ct.CDLL(str(libpath.resolve()))
p,n=ct.c_void_p,ct.c_int
lib.start.argtypes=[p,n,n,ct.c_float]
lib.add.argtypes=[p,n,p,p,n,ct.c_uint16]
lib.render.argtypes=[n,p]
lib.start.restype=lib.add.restype=lib.render.restype=None
wanted=set(int(i) for i in os.environ.get('STOPS','').split(',') if i)
stops=[s['mm'] for s in scan['stations'] if 4500<=s['mm']<=61000 and (not wanted or s['mm'] in wanted)]
x=np.array(stops,dtype='d')
ppm=324
lib.start(x.ctypes.data,len(x),ppm,scan['depth'])
indices={name:i+1 for i,(name,_) in enumerate(scan['parts'])}
count=0
for ob in bpy.context.scene.objects:
    if ob.type!='MESH' or not ob.library:continue
    matrix=np.asarray(ob.matrix_world,dtype='d',order='C')
    bounds=np.asarray(ob.bound_box)@matrix[:3,:3].T+matrix[:3,3]
    x0,y0,z0=bounds.min(axis=0)
    x1,y1,z1=bounds.max(axis=0)
    if z1<4.5 or z0>10.5 or y1<-3.5 or y0>3.5:continue
    if x1<x[0]*.001 or x0>x[-1]*.001+scan['depth']:continue
    if 'seat_id' in ob:
        key=indices[ob['seat_id']+' · '+ob['travel_class']]
        count+=1
    else:
        key=0
    mesh=ob.data
    xyz=np.empty((len(mesh.vertices),3),dtype='f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    tris=np.empty(len(mesh.loop_triangles)*3,dtype='u4')
    mesh.loop_triangles.foreach_get('vertices',tris)
    lib.add(xyz.ctypes.data,len(xyz),matrix.ctypes.data,tris.ctypes.data,len(tris),key)
print('Mapped',count,'seats for',len(x),'sections',flush=True)
assert wanted or count==509
for i,mm in enumerate(stops):
    field=np.zeros((ppm*6,ppm*7),dtype='<u2')
    lib.render(i,field.ctypes.data)
    (out/f'{mm:05d}.z').write_bytes(zlib.compress(field.tobytes(),2))
    if i%10==0:print(i,mm,'visible samples',np.count_nonzero(field),flush=True)
print('Finished section IDs',flush=True)
