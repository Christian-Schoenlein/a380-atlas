"""First interactive light field. Average the stored spherical coefficients
and their support together so unlit cells don't leak into the cabin. The
full source field is still delivered to the same shader on refinement.
"""
from pathlib import Path
import zlib, json, concurrent.futures
import numpy as np

repo = Path(__file__).resolve().parents[2]
stream = repo / 'build/skyway/Atlas/stream'
outdir = repo / 'build/skyway/dawn'
outdir.mkdir(exist_ok=True)
volumes=json.loads(zlib.decompress((stream/'radiance.bin').read_bytes()))['volumes']

def coefficients(key,stride):
    source=(stream/('cabin-'+key+'.bin')).read_bytes()
    dims=np.array(volumes[key]['size'][::-1])
    dst=(dims+stride-1)//stride
    data=np.frombuffer(zlib.decompress(source),np.uint8).reshape((12,*dims))
    q=stride
    field=np.empty((12,*dst),np.uint8)
    for k in range(12):
        slab=np.pad(data[k],[(0,end) for end in dst*q-dims],mode='edge')
        tile=slab.reshape(dst[0],q,dst[1],q,dst[2],q)
        field[k]=np.round(tile.mean(axis=(1,3,5))).astype(np.uint8)
    return field

def pack(key):
    field=coefficients(key,3)
    encoded=zlib.compress(field.tobytes(),9)
    assert zlib.decompress(encoded)==field.tobytes()
    (outdir/(key+'.bin')).write_bytes(encoded)
    return key,(stream/('cabin-'+key+'.bin')).stat().st_size,len(encoded)

if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for record in pool.map(pack,volumes):
            print(*record,flush=True)
