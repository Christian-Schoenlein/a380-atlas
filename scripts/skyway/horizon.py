"""Bake extra distance levels for the full assembly, access & wing stress rigs.

The index simplifier selects actual vertices. Keep the master coordinate scale,
per-corner normals, UVs, finish IDs, both occlusion samples and every animated
shape at each retained vertex. No impostors and no camera-space projections.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import struct
from source import (items, meshes, lights, tmp, matrix, packet, meshopt,
                    zlib, np, json, json_bytes)


def edge_tolerance(name):
    # These thin parts form the visible seams between much larger bodies.
    # Collapsing a subpixel seam can uncover the darker interior underneath.
    if name.startswith(('Aisle •','Wall thickness','Bunks • CCRC','Windshield •')) or any(
        t in name for t in ('Wingtip fence','Auxiliary door','Doubler rings','curved aft doors',
                            'sloped front wall','Aft • Port • Cut skin')):
        return 0
    if 'main door' in name or 'Rolled stringers' in name:
        return .0038
    if any(t in name for t in ('junction fairing','exchangers •','Cowl rails','Lower heat shields',
                               'Fan cowl •','Latches • drains','Flap track fairing','Fixed tailplane',
                               'fixed wing upper cover','FR98–110 frames','Field, seams, tank')):
        return .002
    return None

def tolerance(row, scale):
    name = row["name"]
    collection = row["path"][0]
    group = row["path"][-1]
    if "TITLES" in name or "crane" in name.lower() or any(w in name for w in ["TYPE ·","REGISTRATION","STAR ·","Spinner","helical paint","Moulded tag"]):
        return 0
    if collection in ("Cabin • Lavatories","Cabin • Partitions and crew stations","02   Cabin liners") or "Door marking" in name:
        return 0
    edge=edge_tolerance(name)
    if edge is not None:
        return edge
    if "Cut skin" in name or "fixed hull" in name or name=="Vertical stabiliser":
        return .00071
    if "Intake" in name or "swept titanium" in name or "airfoils" in name.lower():
        return .0019
    if collection.startswith(("Service • Galleys","Stairs","Main • Headliners","Upper • Headliners")):
        return .0035
    if "polished rims" in name.lower() or "stabiliser" in name.lower():
        return .0015
    if row.get('props',{}).get('gate'):
        return .0041
    if collection.startswith("Seats"):
        return .009*scale
    if collection.startswith(('Seats','Flight deck','Galley','Stairs','Crew','09 ','Forward','First','Lav','Cabin','07 ','08 ')):
        return .011*scale
    if "Door LH" in name or "Door RH" in name or "Nose •" in name:
        return .0045
    if "Engine" in collection or "P42" in name:
        if any(t in name for t in ("Intake", "Spinner", "Exhaust", "Fairing", "Fan cowls", "swept titanium")):
            return .0045
        if "reverser" in name.lower() or "Bypass" in name:
            return .012
        return .044*scale
    if row.get("props",{}).get("seat_id") is not None or collection.startswith("Seats"):
        return .012*scale
    if "Tyre" in name or "Tyre" in group or "tread" in name:
        return .009
    if "Gear" in collection or "gear" in collection:
        return .011*scale
    if "Wing structure" in group or "structure" in collection or "stringer" in name.lower():
        return .04*scale
    if any(t in collection for t in ("Wings","wing", "Body and empennage","Fuselage","Tail surfaces")):
        return .007
    if name.startswith(("Pressure", "Glazing", "Polished")):
        return .005
    return .015*scale


def reduce(v, idx, span, limit, wide):
    shorts = v.view("<u2")
    points = shorts[:,:3].astype("i")
    if wide:
        points += v[:,-4:-1].astype("i")<<16
    p = (points*span[3:6]+span[:3]).astype("f")
    work = np.empty_like(idx)
    # Prune only disconnected subpixel components. Do not lose a complete
    # long, thin feature just because its thickness falls below the threshold.
    n = meshopt.simplify(work,idx,p,target_index_count=max(12,3*round(.0025*len(idx))),
                         target_error=limit,options=meshopt.SIMPLIFY_PRUNE|meshopt.SIMPLIFY_ERROR_ABSOLUTE)
    if n==0 and np.ptp(p,axis=0).max()>max(.065,2.4*limit):
        n = meshopt.simplify(work,idx,p,target_index_count=12,
                             target_error=limit,options=meshopt.SIMPLIFY_ERROR_ABSOLUTE)
    if n>=len(idx):
        return None,None
    if n==0:
        return (),()
    order = np.empty(len(p),dtype="u4")
    cache = np.empty(n,dtype="u4")
    meshopt.optimize_vertex_cache(cache,work[:n],vertex_count=len(p))
    count = meshopt.optimize_vertex_fetch(order,cache,np.arange(len(p),dtype="u4"))
    assert cache.max()<count and order[:count].max()<len(p)
    return order[:count], cache


def encode(u, target, verify):
    b = meshopt.encode_vertex_buffer(np.ascontiguousarray(u))
    target.extend(b)
    if verify:
        v = meshopt.decode_vertex_buffer(len(u),u.shape[1],b,np.dtype((np.uint8,u.shape[1]))).reshape(u.shape)
        assert np.array_equal(u,v)
    return len(b)


def primitive(buf,off,access,layout,err,exact,verify):
    tex,alpha,n,nindex,stride,nv,ni,span,*morph = layout
    length = nv+ni+sum(t[0] for t in (morph[0] if morph else []))
    if exact or alpha or tex>=0 or nindex<54 or not err:
        return layout,buf[off:off+length],access.tobytes(),length
    v = meshopt.decode_vertex_buffer(n,stride,buf[off:off+nv],np.dtype((np.uint8,stride))).reshape(n,-1)
    orig = meshopt.decode_index_buffer(nindex,4,buf[off+nv:off+nv+ni]).reshape(-1)
    keep,indices = reduce(v, orig,span,err,stride>12)
    if keep is None:
        return layout,buf[off:off+length],access.tobytes(),length
    if not len(keep):
        return None,None,None,length
    raw = bytearray()
    a = encode(v[keep],raw,verify)
    ix = meshopt.encode_index_buffer(indices,vertex_count=len(keep))
    raw.extend(ix)
    desc = [tex,alpha,len(keep),len(indices),stride,a,len(ix),span]
    if verify:
        check = meshopt.decode_index_buffer(len(indices),4,ix).reshape(-1,3)
        face = indices.reshape(-1,3)
        # Index coding can cycle a triangle, but cannot reverse its winding.
        assert (np.all(check==face,axis=1)|np.all(check==np.roll(face,1,1),axis=1)|np.all(check==np.roll(face,2,1),axis=1)).all()
    if morph:
        pos = off+nv+ni
        out = []
        for nb,*delta in morph[0]:
            data = meshopt.decode_vertex_buffer(n,12,buf[pos:pos+nb],np.dtype((np.uint8,12))).reshape(n,-1)
            pos += nb
            out.append([encode(data[keep],raw,verify),*delta])
        desc.append(out)
    return desc,raw,access[keep].tobytes(),length


def process(key,placed,scale,verify):
    j,level = int(key[:-1]),key[-1]
    m = meshes[j]
    if all(any(token in items[i]['name'] for token in ['Moulded legends','Frame fasteners to F','Forward crown and cheek rivets']) for i in placed):
        return [],b'',b''
    name,offset = m[level+"f"]
    buf,occlusion = packet(name)
    count = m['ao'+level]
    err = min(tolerance(items[i],scale)/max(np.linalg.svd(matrix(i)[:3,:3],compute_uv=False)) for i in placed)
    desc,geo,ao = [],bytearray(),bytearray()
    for part in m[level]:
        n = part[2]
        ao0 = np.full((n,2),255,"B") if occlusion is None else occlusion[count:count+n]
        count += n
        layout,p,c,l = primitive(buf,offset,ao0,part,err,key in lights['harness']['links'],verify)
        offset += l
        if layout is None:
            continue
        desc.append(layout)
        geo.extend(p)
        ao.extend(c)
    return desc,geo,ao


def production(args):
    targets,groups,seen = defaultdict(list),defaultdict(set),{}
    plans = []
    for src in args.selection:
        views = json.loads(src.read_text())
        for shot,r in views.items():
            n = Counter()
            for key,ids in r['items']:
                targets[key].extend(ids)
                n[key] += len(ids)
                groups[key].add(shot[:2])
            plans.append((shot,n))
    # Read each large compressed file once.
    def key_offset(k):
        return meshes[int(k[:-1])][k[-1]+'f']
    for k in sorted(targets,key=key_offset):
        seen[k]=process(k,set(targets[k]),args.factor,args.verify)
    for shot,n in plans:
        totals=Counter()
        for k,t in n.items():
            totals[items[targets[k][0]]['path'][0]] += t*sum(i[3]//3 for i in seen[k][0])
        print(shot,sum(totals.values()),totals.most_common(5),flush=True)
    order = sorted(targets,key=lambda k:(sorted(groups[k]),key_offset(k)))
    root = args.output
    root.mkdir(exist_ok=True,parents=True)
    table,files = {},[]
    size=0
    a,b = bytearray(),bytearray()
    def flush():
        nonlocal size
        if not a:
            return
        packed = zlib.compress(a,8)
        out = struct.pack("<III",len(packed),len(a),len(b))+packed+zlib.compress(b,8)
        file = 'view-'+hashlib.sha256(out).hexdigest()[:14]+'.bin'
        (root/file).write_bytes(out)
        files.append(file)
        a.clear()
        b.clear()
        size+=len(out)
    last = None
    for k in order:
        if (last!=groups[k] and len(a)>64000) or len(a)>450000:
            flush()
        last = groups[k]
        desc,geo,ao = seen[k]
        if desc:
            table[k]=[len(files),len(a),len(b),desc]
            a.extend(geo)
            b.extend(ao)
        else:
            table[k]=None
    flush()
    manifest = zlib.compress(json_bytes([files,table]),9)
    (root/'view.bin').write_bytes(manifest)
    print(len(files),'packets',size,'bytes +',len(manifest),'manifest',len(table),'sources',flush=True)

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('selection',type=Path,nargs='+')
    parser.add_argument('--factor',type=float,default=1.)
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--output',type=Path,default=tmp.parent/'dawn'/'horizon')
    production(parser.parse_args())
