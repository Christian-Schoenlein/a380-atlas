"""Shared access to the four native geometry libraries, in original XYZ metres."""
import os,sys,json
from pathlib import Path
import numpy as np
from gltf_read import File
from functools import lru_cache

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
from separation import classify
out=Path('build/scale');out.mkdir(exist_ok=True,parents=True)
files=[File(f) for f in ('output/A380-841.glb','build/cuts.glb','build/rotor.glb','build/anatomy.glb')]
base=len(files[0].meshes)
catalogue=json.load(open('build/catalogue.json'))['items']
anatomy=json.load(open('build/anatomy.json'))

def objects(chapter):
    for k in anatomy['scenes'][chapter]['items']:
        row=anatomy['items'][k]
        if 'base' in row:
            o=catalogue[row['base']]
            i=o['mesh']
            lib,i=(0,i) if i<base else (1,i-base)
        else:
            o=row
            if 'study' in o:lib,i=2,o['study']
            else:lib,i=3,o['mesh']
        try:key=classify(o)
        except (ValueError,RuntimeError,IndexError,AssertionError,KeyError):
            key='section'
        yield key,o['name'],o['path'],lib,i,np.asarray(o.get('matrix',np.eye(4).ravel())).reshape(4,4).T

def col(m):
    p=m['pbrMetallicRoughness']
    c=np.array(p.get('baseColorFactor',[1.,1.,1.,1.])[:3])
    return np.clip(np.round(255*np.where(c<.0031308,12.92*c,1.055*np.maximum(c,0)**(1/2.4)-.055)),0,255).astype('u1')

@lru_cache(maxsize=24)
def bitmap(lib,i):
    f=files[lib]
    return np.ascontiguousarray(f.picture(f.doc['textures'][i]['source']).convert('RGB'),dtype='u1')

def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-12)

LIMIT=70.357
bands=np.array([0.,12.,31.,50.,LIMIT])
TILE=2032
PAD=8
def ux(x):
    return np.interp(x,bands,np.arange(len(bands)))*TILE
def vy(p,mid,sign):
    return np.arctan2(p[:,2]-mid,sign*p[:,1]).clip(-np.pi/2,np.pi/2)/np.pi+.5
