"""Small, view-independent first deliveries of the airborne and mechanical exhibits."""
from pathlib import Path
import argparse
import hashlib
import struct
from collections import Counter, defaultdict

import numpy as np
from source import (items, meshopt, zlib, json, json_bytes, lights)
from horizon import encode, edge_tolerance
from horizon_trace import pieces, vertices


def source(folder):
    files, rows, cameras = json.loads(zlib.decompress((folder/"view.bin").read_bytes()))
    chunks = []
    for name in files:
        packet = (folder/(name+".bin")).read_bytes()
        n, g, a = struct.unpack_from('<III', packet)
        chunks.append((zlib.decompress(packet[12:12+n]),zlib.decompress(packet[12+n:])))
        assert (g, a) == tuple(map(len, chunks[-1]))
    return rows, chunks, cameras


def precision(part, key, row):
    """Metres per lattice unit, for the distant motion pass only.

    The nearest eligible orbit is 45 m away. Reuse an aircraft-space grid
    so duplicated points shared by panels still meet. Keep transparent,
    decorated and closely overlapping surfaces in their source formats.
    """
    name, cat = part["name"], part["path"][0]
    tex, alpha = row[:2]
    if tex >= 0 or alpha or key in lights["harness"]["links"]:
        return 0
    if "Rolled stringers" in name:
        return .00128
    if edge_tolerance(name) is not None:
        return 0
    if any(w in name.lower() for w in ("title", "crane", "registration", "type ·", "star ·", "helical paint",
                                       "spinner", "door marking", "windshield", "hinged door", "• leaf",
                                       "door •", "contoured faces", "fixed inboard nose", "fixed wing lower cover",
                                       "leg fairing", "fan cowls", "wingtip", "intake", "nacelle")):
        return 0
    if "Cut skin" in name or "fixed hull" in name:
        return .00024
    if cat.startswith(("11   Airframe", "Tail compartment", "Gear retraction", "Section 19", "Wing structure")):
        return .001
    return .0005


def grid(v, row, points, step):
    if not step:
        return v, row[7]
    origin = np.floor(points.min(axis=0).astype('d')/step)
    q = np.rint(points.astype('d')/step)-origin
    if np.max(q)>65535 or np.min(q)<0:
        return v, row[7]
    assert np.abs((q+origin)*step-points).max() <= step*.5001
    out = v[:,:12].copy()
    out.view('<u2')[:,:3] = q.astype('<u2')
    return out, [*(origin*step).tolist(),step,step,step]


def build_piece(raw, ao, part, key, row, v, access, indices, shapes, opts):
    tex, alpha, n, length = row[:4]
    points = vertices(v, row)
    step = precision(part, key, row)
    ix = indices.reshape(-1)
    v, span = grid(v,row,points,step)
    nv=encode(v,raw,opts.verify)
    ib=meshopt.encode_index_buffer(ix,vertex_count=len(v))
    raw.extend(ib)
    if opts.verify:
        check=meshopt.decode_index_buffer(len(ix),4,ib).reshape(-1,3)
        face=ix.reshape(-1,3)
        assert np.all(np.logical_or.reduce([np.all(check==np.roll(face,d,axis=1),axis=1) for d in range(3)]))
    out=[tex,alpha,len(v),len(ix),v.shape[1],nv,len(ib),span]
    if shapes:
        targets=[]
        for code, scale in shapes:
            data=meshopt.decode_vertex_buffer(n,12,code,np.dtype((np.uint8,12))).reshape(n,-1)
            signed=data.view('<i2')[:,:3]
            units=np.array(scale)
            delta=np.maximum(units,opts.motion)
            original=signed*units
            signed[:]=np.rint(original/delta).astype('<i2')
            if opts.verify:
                assert np.abs(signed*delta-original).max() <= opts.motion*.5001
            targets.append([encode(data,raw,opts.verify),*delta.tolist()])
        out.append(targets)
    ao.extend(access.tobytes())
    return out


def build(opts):
    rows, chunks, cameras = source(opts.base)
    groups=defaultdict(set)
    keys={}
    for scene, values in cameras.items():
        for key, index in values.items():
            if index is None:
                continue
            assert keys.setdefault(index,key)==key
            groups[index].add(scene)
    out=[None]*len(rows)
    names,raw,ao=[],bytearray(),bytearray()
    dest=opts.output
    dest.mkdir(exist_ok=False,parents=True)
    records={p["mesh"]:p for p in items}
    scene_totals=defaultdict(Counter)
    meshopt.encode_vertex_version(1)

    def packet():
        if not raw:
            return
        data=zlib.compress(raw,9)
        blob=struct.pack('<III',len(data),len(raw),len(ao))+data+zlib.compress(ao,9)
        name='view-'+hashlib.sha256(blob).hexdigest()[:14]
        (dest/(name+'.bin')).write_bytes(blob)
        names.append(name)
        raw.clear()
        ao.clear()

    last=None
    for i in sorted(groups,key=lambda i:(sorted(groups[i]),i)):
        key=keys[i]
        part=records[int(key[:-1])]
        if len(raw)>750000 or (last!=groups[i] and len(raw)>26000):
            packet()
        last=groups[i]
        out[i]=[len(names),len(raw),len(ao),[]]
        for j,row,v,access,indices,shapes in pieces(rows,chunks,i):
            q=build_piece(raw,ao,part,key,row,v,access,indices,shapes,opts)
            out[i][-1].append(q)
        for scene in groups[i]:
            scene_totals[scene][part["path"][0]]+=len(raw)-out[i][1]
    packet()
    manifest=zlib.compress(json_bytes([names,out,cameras]),9)
    (dest/'view.bin').write_bytes(manifest)
    for k in cameras:
        ix={i for i in cameras[k].values() if i is not None}
        files={names[out[i][0]]for i in ix}
        size=sum((dest/(f+'.bin')).stat().st_size for f in files)
        lev=[q for i in ix for q in out[i][3]]
        print(k,len(files),round(size/1e6,3),sum(q[2]for q in lev),
              [round(sum(sum(t[0]for t in q[8])if len(q)>8 else 0 for q in lev)/1e6,2)],
              scene_totals[k].most_common(3),flush=True)
    print("Scene dictionary",len(manifest))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--motion',type=float,default=.00016)
    p.add_argument('--verify',action='store_true')
    build(p.parse_args())
