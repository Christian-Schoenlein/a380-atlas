"""Convert rig visibility into scene-specific, progressively loaded draw data."""
from pathlib import Path
import argparse
import struct
import hashlib
from collections import Counter, defaultdict
from source import (tmp, items, matrix, meshopt, np, zlib, json, lights, json_bytes)
from horizon_trace import blocks, pieces, vertices
from horizon import encode,edge_tolerance


def remap(indices, count):
    cache = np.empty(indices.size,dtype="u4")
    order = np.empty(count,dtype="u4")
    meshopt.optimize_vertex_cache(cache,indices,vertex_count=count)
    n = meshopt.optimize_vertex_fetch(order,cache,np.arange(count,dtype="u4"))
    assert cache.max()<n and order[:n].max()<count
    return order[:n],cache


def distant(key,who,scene):
    # Going beyond the camera-sized parts of a shell would break the livery
    # or unseal a window. Only cluster fittings, hidden ribs and cabin pieces.
    if not who or key in lights['harness']['links']:
        return 0
    p=items[who[0]]
    name,g,last = p["name"],p["path"][0],p["path"][-1]
    if "TITLES" in name or "crane" in name.lower() or any(w in name for w in ["TYPE ·","REGISTRATION","STAR ·","Spinner","helical paint"]):
        return 0
    if g.startswith(('Cabin','Service','Stairs','02   Cabin liners','Main • Headliners','Upper • Headliners')):
        return 0
    if edge_tolerance(name) is not None:
        return 0
    if "Cut skin" in name or "fixed hull" in name or "stabiliser" in name.lower():
        return 0
    if "Engine" in g or 'P42' in name:
        if any(t in name for t in ("Intake","Spinner","Exhaust","Fairing","Fan cowls","swept titanium","Bypass")):
            return 0
        return .027 if scene=='45' else .014
    if 'stringers' in name.lower():
        return -.018 if scene=='45' else -.012
    if g.startswith(('Centre wing','Tailplane structure','11 ','Auxiliary')):
        return .042 if scene=='45' else .011
    if g.startswith(('Seats','Flight deck','Galley','Stairs','Crew','09 ','Forward','First','Lav','Cabin','07 ','08 ')):
        return 0
    if "Wing structure" in last or 'tanks and circuits' in last:
        return .038
    if g.startswith(('Landing gear','Gear')):
        return .006
    return .005 if scene=='45' else 0


def compress(v,indices,row,error):
    # Weld coincident points only for the quadratic simplifier. Restore the
    # original, direction-dependent corner normals on the surviving faces.
    if len(indices)<90 or not error:
        return indices
    p=vertices(v,row)
    if error<0:
        scale=np.max(np.ptp(p,axis=0))
        out=np.empty_like(indices)
        n=meshopt.simplify_sloppy(out,indices,p,target_index_count=max(24,3*round(.005*len(indices))),
                                  target_error=-error/scale)
        if n>0 and n<len(indices):
            return out[:n]
        error=-error
    # First use strictly welded topology; match hard normals to the plane of
    # each surviving triangle. Position seams remain closed around creases.
    q=v.view("<u2")
    fields=[q[:,0].astype('u8')+q[:,1].astype('u8')*65536,
            q[:,2].astype('u8')+(q[:,3].astype('u8')<<16)]
    if row[4]>12:
        return indices
    ids,j,npmap=np.unique(fields[0]+(fields[1]<<32),return_index=True,return_inverse=True)
    if len(ids)>=.92*len(p):
        return indices
    welded=np.ascontiguousarray(npmap[indices],dtype='u4')
    work=np.empty_like(welded)
    n=meshopt.simplify(work,welded,np.ascontiguousarray(p[j]),
                       target_index_count=max(18,3*round(.004*len(welded))),
                       target_error=error,options=meshopt.SIMPLIFY_PRUNE|meshopt.SIMPLIFY_ERROR_ABSOLUTE)
    if not n:
        n=meshopt.simplify(work,welded,np.ascontiguousarray(p[j]),target_index_count=18,
                           target_error=error,options=meshopt.SIMPLIFY_ERROR_ABSOLUTE)
    if not n or n>.92*len(indices):
        return indices
    picks=work[:n]
    out=j[picks].astype('u4')
    if len(ids)==len(p):
        return out
    a,b,c=p[out].reshape(-1,3,3).transpose(1,0,2)
    fn=np.repeat(np.cross(b-a,c-a),3,axis=0)
    # For normals, rely on the same winding as the original mesh, including
    # whole meshes that will be mirrored at draw time.
    norm=v[:,8:11].view('i1').astype('f')
    by=np.argsort(npmap,kind='stable')
    limits=np.bincount(npmap,minlength=len(ids)).cumsum()
    first=limits[picks.astype('i8')-1]
    first[picks==0]=0
    end=limits[picks]
    best=np.sum(fn*norm[out],axis=1)
    for k in range(1,min(24,np.max(end-first))):
        has=np.flatnonzero(first+k<end)
        trial=by[first[has]+k]
        weight=np.sum(fn[has]*norm[trial],axis=1)
        good=weight>best[has]
        indices0=has[good]
        best[indices0]=weight[good]
        out[indices0]=trial[good]
    return np.ascontiguousarray(out)


def reindex(raw,ao,row,v,visibility,indices,shapes,mask,err,check,internal=False):
    tex,alpha,n,nindex,stride,nv,ni,span,*morph=row
    if mask is not None and not np.any(mask):
        return None
    if mask is not None:
        # Keep broad panels and small triangles sharing all three vertices
        # with the outside surface. They can come into view at grazing angles.
        pts=vertices(v,row)[indices]
        area2=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)
        seen=np.zeros(len(v),bool)
        seen[indices[mask]]=True
        # Behind a closed cover, large members have the same angular
        # gaps as narrow ones. Keep a continuous rim around each hit.
        keep=np.any(seen[indices],axis=1) if internal else (area2>.008)|np.all(seen[indices],axis=1)
        indices=indices[mask|keep]
    ix=indices.reshape(-1)
    if tex<0 and not alpha and not morph:
        ix=compress(v,ix,row,err)
    if mask is None and not err:
        keep=np.arange(len(v),dtype='u4')
    else:
        keep,ix=remap(ix,len(v))
    q=encode(v[keep],raw,check)
    ib=meshopt.encode_index_buffer(ix,vertex_count=len(keep))
    raw.extend(ib)
    out=[tex,alpha,len(keep),len(ix),stride,q,len(ib),span]
    if morph:
        table=[]
        for code,scale in shapes:
            data=meshopt.decode_vertex_buffer(n,12,code,np.dtype((np.uint8,12))).reshape(n,-1)
            table.append([encode(data[keep],raw,check),*scale])
        out.append(table)
    ao.extend(visibility[keep].tobytes())
    return out


def visibility(args):
    table,chunks=blocks(args.base)
    frames=json.loads(args.pose.read_text())
    variants,stages,related=defaultdict(list),{},defaultdict(set)
    placements={}
    for shot,frame in frames.items():
        scene=shot[:2]
        with np.load(args.base/'passes'/(scene+'.npz')) as file:
            access={k:file[k] for k in file.files}
        placements[scene]=defaultdict(list)
        for key,ids in frame['items']:
            placements[scene][key].extend(ids)
        stages[scene]={}
        for key,who in placements[scene].items():
            if not table[key]:
                stages[scene][key]=None
                continue
            masks=[]
            p=items[who[0]]
            unrestricted=edge_tolerance(p['name'])==0 or p['path'][0] in ('Cabin • Lavatories','Cabin • Partitions and crew stations','02   Cabin liners') or any(
                word in p['name'] for word in ('TITLES','Moulded tag','curved aft doors','sloped front wall','Door marking'))
            for j,row in enumerate(table[key][3]):
                mask=access.get(key+':'+str(j))
                masks.append(None if unrestricted else mask)
            limit=distant(key,who,scene)*args.thickness
            # Reuse the same packet across stages when the bounds of
            # visibility barely change. A union can only retain more faces.
            candidate=None
            for block in variants[key]:
                if abs(limit-block[1])>.001 or any((a is None)!=(b is None) for a,b in zip(masks,block[2])):
                    continue
                add=sum(np.count_nonzero(a^b) for a,b in zip(masks,block[2]) if a is not None)
                count=sum(np.count_nonzero(a|b) for a,b in zip(masks,block[2]) if a is not None)
                if add<120 or add<.2*count:
                    candidate=block
                    for a,b in zip(masks,block[2]):
                        if b is not None:
                            b|=a
                    break
            if candidate is None:
                candidate=((key,len(variants[key])),limit,masks)
                variants[key].append(candidate)
            token=candidate[0]
            related[token].add(scene)
            stages[scene][key]=token

    dest=args.output
    dest.mkdir(exist_ok=True,parents=True)
    catalog,lookup,files=[],{},[]
    totals=defaultdict(Counter)
    n=0
    raw,ao=bytearray(),bytearray()
    last=None
    def flush():
        nonlocal n
        if not raw:
            return
        packed=zlib.compress(raw,8)
        out=struct.pack("<III",len(packed),len(raw),len(ao))+packed+zlib.compress(ao,8)
        name='view-'+hashlib.sha256(out).hexdigest()[:14]
        (dest/(name+'.bin')).write_bytes(out)
        files.append(name)
        raw.clear()
        ao.clear()
        n+=len(out)
    for name in sorted(related,key=lambda k:(sorted(related[k]),k[0])):
        key,version=name
        if len(raw)>430000 or (last!=related[name] and len(raw)>24000):
            flush()
        last=related[name]
        _,lim,masks=variants[key][version]
        meta=[len(files),len(raw),len(ao),[]]
        camera=min(related[name])
        item=items[placements[camera][key][0]]
        label=item['name'].lower()
        internal=args.covered and (
            '50' in related[name] and any(k in label for k in ('blade stringers','webs','skeletons','wing • ribs','edge ribs','curved tracks'))
            or related[name]<=set(('03','48')) and 'rolled stringers' in label)
        for j,row,v,access,indices,shapes in pieces(table,chunks,key):
            result=reindex(raw,ao,row,v,access,indices,shapes,masks[j],lim,args.verify,internal)
            if result:
                meta[3].append(result)
        if meta[3]:
            lookup[name]=len(catalog)
            catalog.append(meta)
            for scene in related[name]:
                many=placements[scene][key]
                totals[scene][items[many[0]]["path"][0]]+=len(many)*sum(t[3]//3 for t in meta[3])
        else:
            lookup[name]=None
    flush()
    for scene,rows in stages.items():
        for k,t in rows.items():
            rows[k]=lookup.get(t)
        count=sum(len(placements[scene][k]) for k,t in rows.items() if t is not None)
        fileset={files[catalog[t][0]] for t in rows.values() if t is not None}
        size=sum((dest/(file+'.bin')).stat().st_size for file in fileset)
        print(scene,sum(totals[scene].values()),'faces',count,'nodes',round(size/1e6,2),'MB',totals[scene].most_common(5))
    manifest=zlib.compress(json_bytes([files,catalog,stages]),9)
    (dest/'view.bin').write_bytes(manifest)
    print(len(files),'packets',n,'bytes +',len(manifest),'manifest',len(catalog),'LODs',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('pose',type=Path)
    p.add_argument('--covered',action='store_true')
    p.add_argument('--thickness',type=float,default=1.)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--output',type=Path,default=tmp.parent/'dawn'/'horizon')
    visibility(p.parse_args())
