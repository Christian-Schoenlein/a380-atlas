"""Filter the 4D cabin light field for the airborne model.

Most pressure panes subtend a few pixels. Fit the full hemisphere in a
small grid, and keep source-resolution samples around the opening lens.
Only passenger windows have a view into the cabin. Door portholes belong
to separate, moving assemblies and retain their original backing.
"""
import argparse
import hashlib
import io
import struct
import zlib
from pathlib import Path
from PIL import Image
import banks
from source import dest, lights, np, read_part, tmp

def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)

def direction(eye, points, frames):
    s = np.sign(points[:, 1:2])
    sx, sz = frames[:, 4:6].T
    ex = unit(np.stack([np.ones_like(sx), sx, np.zeros_like(sx)], axis=1))
    ez = s * unit(np.stack([sx, -np.ones_like(sx), sz], axis=1))
    axes = np.stack([ex, s * np.cross(ez, ex), ez], axis=1)
    d = (axes @ (points-eye)[..., None])[..., 0]
    return .5 + .5 * (d[:, :1]+d[:, 1:2]*np.array([1., -1.])) / np.abs(d).sum(1,keepdims=True)

def positions(frames, root):
    centers = np.zeros((len(frames),3))
    count = np.zeros(len(frames))
    for bank in ('cruise','bank','far','ribs'):
        for group, _, _, p, v, tris in banks.read(bank, root):
            if group not in ('skinL','skinR'):
                continue
            glass = v[:, 6:8].copy().view('<u2').ravel()==12
            if not glass.any():
                continue
            points = p[glass]
            delta = np.abs(points[:,None,(0,2)]-frames[None,:,0:2])
            found = (delta<[.17,.20]).all(axis=-1)&(np.sign(points[:,1:2])==frames[:,6])
            assert found.sum(axis=1).max()<=1
            plate = np.full(len(p), -1)
            rows, indices = np.nonzero(found)
            plate[np.flatnonzero(glass)[rows]] = indices
            assert np.all(np.ptp(plate[tris],axis=1)==0)
            np.add.at(centers, indices, points[rows])
            np.add.at(count, indices, 1)
    assert count.min()>0
    centers /= count[:, None]
    centers[:, (0,2)] = frames[:, :2]
    return centers

def resize(t, shape):
    # Filter in log radiance, with separate kernels for each spatial
    # and angular coordinate. Never include a neighbouring window.
    for axis, target in enumerate(shape, 1):
        gap = t.shape[axis] / target
        old = np.arange(t.shape[axis])
        a = np.arange(target)[:, None] * gap
        weights = np.clip(np.minimum(old+1, a+gap)-np.maximum(old,a), 0, 1) / gap
        t = np.moveaxis(np.tensordot(weights.astype('f'), t, axes=(1,axis)), 0, axis)
    return t

def mosaic(src, cols):
    n, v, u, b, a, _ = src.shape
    rows = (n+cols-1)//cols
    planes = np.zeros((rows*cols,v,u,b,a,3),'u1')
    planes[:n] = np.clip(src+.5, 0, 255)
    # Adjacent texture pixels represent nearby positions on the physical
    # pane. Hardware bilinear filtering interpolates those positions.
    return planes.reshape(rows,cols,v,u,b,a,3).transpose(0,4,2,1,5,3,6).reshape(rows*b*v,cols*a*u,3)

def collect(root):
    panes = lights['panes']
    frames = np.asarray(panes['panes'])
    assert (frames[:101,6]==-1).all() and (frames[101:,6]==1).all()
    points = positions(frames, root)
    eye = np.asarray(banks.header('cruise',root)['camera']['world'][12:15])
    st = direction(eye, points, frames)
    data = read_part('cabin-pane-25')
    assert hashlib.sha256(data).hexdigest()==panes['fields']['25']['sha256']
    rgb = np.asarray(Image.open(io.BytesIO(data)).convert('RGB'))
    field = rgb.reshape(12,14,22,17,10,22,3).transpose(0,3,1,4,2,5,6).reshape(204,14,10,22,22,3)
    return frames, field[:202], st

def encode(output, frames, field, st, quality):
    overview = mosaic(resize(field,(8,6,5,5)),17)
    assert overview.shape==(480,510,3)
    origin = np.clip(np.floor(st * 22).astype(int)-1, 0, 19)
    caps = np.stack([window[:,:,y:y+3,x:x+3] for window,(x,y) in zip(field[101:],origin[101:])])
    hero = mosaic(caps,17)
    assert hero.shape==(252,510,3)
    atlas = np.concatenate((overview,hero))
    raw = io.BytesIO()
    Image.fromarray(atlas).save(raw,format='WEBP',method=6,quality=quality)
    params = np.concatenate([frames[:,:6],origin],axis=1).astype('<f4')
    head = zlib.compress(params.tobytes(), 9)
    output.write_bytes(struct.pack('<I', len(head))+head+raw.getvalue())
    print(output,output.stat().st_size,'bytes',len(frames),'windows',flush=True)

if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=dest)
    p.add_argument('--test', action='store_true')
    opt = p.parse_args()
    args = collect(opt.root)
    for quality in ([32,52,68,80] if opt.test else [68]):
        out = tmp/('pane-'+str(quality)+'.bin') if opt.test else opt.root/'panes.bin'
        encode(out,*args,quality)
