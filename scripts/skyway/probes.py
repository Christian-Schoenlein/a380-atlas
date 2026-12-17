"""Store the angular light basis followed by sparse, lossless field samples.

Any trilinear footprint lies inside a single 4x4x4 brick including its apron.
The web decoder unpacks occupied bricks only, using the same 8-bit values as
the dense source. Signalling occupancy once covers all three fields.
"""
import argparse
from pathlib import Path
import struct
import zlib
import numpy as np


def pack(raw):
    x,y,z,side=struct.unpack_from('<4I',raw,16)
    offset=32+(side+2)**2*7*4*2
    table=np.frombuffer(raw,'B',offset=offset).reshape(3,-1,4)
    assert x*y*z==table.shape[1]
    active=table[1,:,3]>0
    assert np.all(table[:,~active]==0) and np.all(table[1:,active,3]==255)
    indices=np.flatnonzero(active)
    # Cells with a probe on their shared face need that sample on both
    # sides. Validate the bound used by the GPU volume before publishing.
    cells=np.argwhere(active.reshape(z,y,x))
    shifts=np.indices((2,2,2)).reshape(3,-1).T
    bricks=np.unique((np.maximum(0,cells[:,None,:]-shifts)//3).reshape(-1,3),axis=0)
    assert len(bricks)<16**3 and all(max(k)<dim-2 for dim,k in zip((z,y,x),cells.T))
    points=table[:,active].transpose(1,0,2).reshape(-1,12)
    planes=points[:,[0,1,2,3,4,5,6,8,9,10]].T.copy()
    planes[8:]-=planes[7:8]
    gradients=np.diff(planes,axis=1,prepend=np.zeros((10,1),'B')).astype('B')
    diffs=np.diff(indices,prepend=0).astype('<u4')
    assert np.array_equal(diffs.cumsum(),indices) and np.array_equal(gradients.cumsum(axis=1,dtype='B'),planes)
    header=struct.pack('<2I',len(indices),len(bricks))
    return zlib.compress(raw[:offset]+header+diffs.tobytes()+gradients.tobytes(),9)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dense',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    src=args.dense.read_bytes()
    dst=pack(zlib.decompress(src))
    args.output.write_bytes(dst)
    print(len(src),len(dst))
