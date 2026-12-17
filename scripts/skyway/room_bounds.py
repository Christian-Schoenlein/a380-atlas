"""Bounds of the fitted washrooms drawn by viewer/mirrors.js.

The reflected camera can see furniture that the eye cannot. It draws
only objects in this room. Keep every irradiance and reflection sample
in the room, including the other side of a mirror and its curved edge.
"""
from functools import lru_cache
import json
from pathlib import Path
import zlib
import numpy as np


@lru_cache(maxsize=1)
def catalogue():
    return json.loads(zlib.decompress(Path('build/skyway/Atlas/stream/catalogue.bin').read_bytes()))['data']


def camera(eye):
    key,view=eye.split('-')
    return catalogue()['scenes'][key]['cameras'][int(view)-1]['world'][12:15]


@lru_cache(maxsize=1)
def rooms():
    result={}
    data=catalogue()
    for item in data['items']:
        props=item.get('props',{})
        floor=props.get('component')=='Floor pan'
        key=props.get('lavatory') if floor else 'crew' if item['name'].startswith('CCRC • washroom') else None
        if not key or key in result:continue
        lo,hi=np.reshape(data['meshes'][item['mesh']]['b'],(2,3))
        m=np.reshape(item['matrix'],(4,4)).T if item.get('matrix') else np.eye(4)
        c=m[:3,:3]@((hi+lo)/2)+m[:3,3]
        r=np.abs(m[:3,:3])@((hi-lo)/2)
        a,b=c-r,c+r
        if floor:b[2]=a[2]+2.22
        result[key]=a,b
    result['pilot']=np.array([4.49,-2.04,5.91]),np.array([5.39,-.48,7.77])
    return result.values()


def silver(eye,occupied,origin,step):
    position=camera(eye)
    dims=np.array(occupied.shape[::-1])
    for low,high in rooms():
        if np.all(low<=position) and np.all(position<=high):
            a=np.floor((low-.1-origin)/step).astype(int).clip(0,dims)
            b=np.ceil((high+.1-origin)/step).astype(int).clip(0,dims)
            occupied[tuple(slice(i,j) for i,j in zip(a,b))[::-1]]=1
            return True
    return False


def coverage(eye,hits,capture):
    silver(eye,hits,np.array(capture['origin'])-capture['step']/2,capture['step'])
    # A thin stair tread is visible through the top landing from more
    # than 40 m down the aisle. Preserve the vertical return under each
    # visible baluster even if its projection falls between cube texels.
    x,y,z=[o+capture['step']*np.arange(n) for o,n in zip(capture['origin'],capture['shape'])]
    openings=(x>=55.)&(x<=57.6)&(np.abs(y[:,None])<1.85)
    openings|=(x>=6.4)&(x<=11.2)&(np.abs(y[:,None])<.9)
    seen=hits[(z>7.72)&(z<9.5)].any(axis=0)&openings
    hits[(z>7.25)&(z<8.98)]|=seen
