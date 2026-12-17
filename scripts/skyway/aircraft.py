"""Build the three-dimensional flight stage, with independently movable assemblies.

Every component starts with the in-flight Blender rig (including flight flex,
door positions and engine datums). The component inventory and separating
translations come from the full-size exploded model.
"""
from collections import defaultdict, Counter
import re
import struct
import argparse
import time

from irradiance import Bounce
import sight
import markings
import rims
from source import (tmp, dest, qa, catalog, items, meshes, assignment, originals,
                    assembly, flying, stages, geometry, matrix, lights, meshopt, np, json_bytes)

meshopt.encode_vertex_version(0)
meshopt.encode_index_version(1)
levels = ("cruise","machinery")
def describe(k):
    item = items[k]
    name = item["name"]
    collection = item["path"][0]
    sub = item["path"][-1]
    group = assignment.get(k, originals.get(name))
    fan, stowed = 0, False
    if '• Pocket • Liners' in name:
        return 'keel'+name[3],0,False
    if collection=="Engines":
        station = name[1]
        part = name[4:6]
        if part in ("06","07"):
            group = "engine"+station
            fan = int(station)
        elif part in ("08","03","09","10"):
            group = "cowl"+station
        elif part in ("11","12","13","14","15","16","19"):
            group = "engine"+station
            stowed = True
        elif part in ("Wi","Fa"):
            group = "pylon"+station
        elif part in ("04","05","18"):
            stowed = False
        assert group,name
    elif collection=="Engine accessories":
        stowed = True
    elif "Wheels up" in collection or "Forward fold" in collection:
        if "Door" not in name or "hinges" in name or "Inner reinforcing" in name:
            return
        group = ("skin" if name.startswith("NU") else "keel")+("R" if "RH" in name or "–R" in name else "L")
    elif not group or not group.startswith(("skin","keel","wing","cap","tail","fin","rad","aerial","exh")):
        return
    elif "Flush fasteners" in sub:
        return
    # Internal ribs inside closed surfaces are available with the detailed
    # viewer. Only the wing's upper skin lifts away from its spar structure.
    elif collection=="Tailplane structure" or "Edge structure" in sub or "control mechanisms" in sub:
        return
    elif "blade stringers" in name:
        return
    elif "Integral tank" in sub or "Wing structure" in sub:
        stowed = True
    elif group=="rad":
        stowed = True
    elif "High-lift mechanisms" in sub:
        stowed = True
    return group,fan,stowed

def downsize(p,n,ix,error):
    flat = np.ascontiguousarray(ix).ravel()
    if len(flat) <= 48 or not error:
        return flat
    dst = np.empty_like(flat)
    size = meshopt.simplify(dst,flat,np.ascontiguousarray(p),target_index_count=max(24,3*round(.016*len(flat))),
                            target_error=error,options=meshopt.SIMPLIFY_PRUNE|meshopt.SIMPLIFY_ERROR_ABSOLUTE)
    if size==0 and np.ptp(p,axis=0).max()>.09:
        size = meshopt.simplify(dst,flat,np.ascontiguousarray(p),target_index_count=max(24,3*round(.016*len(flat))),
                                target_error=error,options=meshopt.SIMPLIFY_ERROR_ABSOLUTE)
    return dst[:size]

def fidelity(k,level):
    name = items[k]["name"]
    path = items[k]["path"][-1]
    master,error = False,.0015
    if not level:
        # Keep the actual cover, hinge and door contours. Fine markings are
        # filtered separately from their full source in panels.py.
        match = (
            ('Field, seams',.002),('Pocket • Liners',.003),
            ('upper cover',.0017),('lower cover',.0017),
            ('Belly fairing',.0019),('Pack outlets',.0021),
            ('Hinge detailing',.0028),('Fixed tailplane',.0016),('elevator',.0016),
            ('Vertical • bonding',.0018),('Air data probes',.0033),
            ('Wingtip fence',.00175),('plug door',.004),('Fixed portal',.004),('Freight portal',.004),
        )
        for phrase,tolerance in match:
            if phrase in name:
                return True,tolerance
        if items[k]['path'][0]=='03   Wings' and any(v in name for v in ('Slat','Droop','• Aileron','• Spoiler','flap')):
            return True,.0022
        if 'Latches' in name and items[k]['path'][0]=='Engines':
            return True,.003
    if "Cut skin" in name:
        master,error = True,.00278
    elif "Windshield" in name:
        error = .006
    elif "door" in name or "Door" in name:
        error = .009 if "Door LH" in name or "Door RH" in name else .004
    elif items[k]["path"][0]=="Engines":
        master = any(q in name for q in ["Intake","Fan cowls","Exhaust plug","Core fairing","Spinner"])
        error = .0032 if master else .007 if "Latches" in name or "Fasteners" in name else .0028
    elif name.endswith("stabiliser"):
        master,error = True,.0017
    elif "•" not in name and "·" in name:
        error = .0003
    elif "Finish & stencils" in path:
        error = .0017
    if level:
        error = max(error,.016)
    return master,error

def physical_meshes(k,group,master):
    # The coating, engraved lines and thin bezels are carried by the
    # owning surface. Keep raised fixtures and the wingtip static wicks.
    name=items[k]['name']
    if 'Movement caution' in name:
        return
    if 'Polished rims' in name or 'Pressure panes' in name:
        yield from rims.loft(k,group)
        return
    for p,n,f,ao,ix,alpha,tex,uv in geometry(k,master):
        if tex>=0:
            yield p,n,f,ao,ix,alpha,tex,uv
            continue
        code=f[ix[:,0]]
        if 'Pocket • Liners' in name:
            ix=ix[code==365]
        elif 'Field, seams' in name:
            x=p[ix,0].mean(1)
            y=np.abs(p[ix,1].mean(1))
            ix=ix[((code==2)&(y>27.)&(x>35.+.38*y))|(code==5)]
        elif 'Pack outlets' in name:
            ix=ix[~np.isin(code,[10,17,4,9])]
        elif 'Hinge detailing' in name:
            ix=ix[(code!=4)&((code!=10)|(np.abs(p[ix,1].mean(1))<1.6))]
        elif 'Vertical • bonding' in name:
            ix=ix[(code!=4)&(code!=18)]
        elif 'Air data probes' in name:
            ix=ix[~np.isin(code,[17,18,10])]
        elif 'Fan cowls' in name:
            ix=ix[code!=51]
        elif 'Latches' in name and group.startswith('cowl'):
            ix=ix[~np.isin(code,[51,62,56])]
        if not len(ix):
            continue
        # Remove the baked occlusion of the submillimetre outer layers
        # replaced above. Long triangles otherwise spread tiny shadows
        # across uninterrupted panels of enamel.
        if group.startswith('cowl'):
            ao=ao.copy()
            face=np.isin(f,[52,59])
            ao[face]=np.maximum(ao[face],245)
        if 'fixed wing upper cover' in name:
            ao=ao.copy()
            outside=np.abs(p[:,1])>4.31
            ao[outside]=np.maximum(ao[outside],250)
        if 'Cut skin' in name:
            ao=ao.copy()
            patch=(p[:,0]>3.5)&(p[:,0]<24)&(p[:,2]<5.1)
            ao[patch]=np.maximum(ao[patch],242)
        yield p,n,f,ao,ix,alpha,tex,uv

def reduction(idx,p,n,f,ao):
    order = np.arange(len(p),dtype="u4")
    cache = np.empty_like(idx)
    meshopt.optimize_vertex_cache(cache,idx,vertex_count=len(p))
    count = meshopt.optimize_vertex_fetch(order,cache,np.arange(len(p),dtype="u4"))
    order = order[:count]
    assert len(order) and cache.max()<count
    return (p[order],n[order],f[order],ao[order],cache)

def encode(key,segments,lighting,palette,extents):
    group,spin = key
    lengths = [len(q[0]) for q in segments]
    starts = np.cumsum([0]+lengths[:-1])
    pos,norm,finish,ao = (np.concatenate(q) for q in list(zip(*segments))[:4])
    index = np.concatenate([ix+np.uint32(base) for base,(*_,ix) in zip(starts,segments)])
    # Restrict quantisation to this mechanism's own bounds, including the
    # shifted outboard engines. No frustum- or camera-dependent coordinates.
    source = extents[key]
    lo = source.min(axis=0)
    step = np.maximum(1e-10,(source.max(axis=0)-lo)/65535)
    buf = np.zeros((len(pos),16),"B")
    shorts = buf.view("<u2")
    q = np.rint((pos-lo)/step)
    assert q.min()>=0 and q.max()<=65535, (key,q.min(),q.max())
    shorts[:,:3] = q
    shorts[:,3] = finish
    normal = norm/np.maximum(np.abs(norm).sum(axis=1,keepdims=True),1.e-9)
    uv = normal[:,:2]
    uv = np.where(normal[:,2,None]<0,(1-np.abs(uv[:,::-1]))*np.where(uv<0,-1.,1.),uv)
    buf[:,8:12].view("<i2")[:] = np.rint(uv*8191)
    # Independent visibility with and without enclosing panels.
    openness = ao[:,1].astype("f")/255
    energy = lighting.evaluate(pos,norm)
    channels = np.rint(np.sqrt(np.clip(energy,0,1))*255)
    buf[:,12:15] = channels
    buf[:,15] = np.rint(openness*255)
    paint = finish>=32768
    buf[paint,12:14] = ao[paint]
    buf[paint,14:16] = 0
    vb = meshopt.encode_vertex_buffer(buf)
    ib = meshopt.encode_index_buffer(index)
    return [group,spin,len(pos),len(index),len(vb),len(ib),*lo.tolist(),*step.tolist()],vb+ib

def partition(batches):
    # The first camera's entire orbit stays within the sampled eye cone.
    # Include adjacent faces for conservative coverage at thin silhouettes.
    flat=[(g,v) for g,values in batches.items() for v in values]
    hits=sight.select(flat,"cruise")
    result={k:defaultdict(list) for k in ("cruise","orbit")}
    pos=0
    for group,values in flat:
        p,n,f,a,index=values
        ix=index.reshape(-1,3)
        mask=hits[pos:pos+len(ix),0].copy()
        pos+=len(ix)
        selected=np.zeros(len(p),bool)
        selected[ix[mask].ravel()]=True
        mask|=np.any(selected[ix],axis=1)
        if group[1]:
            mask[:]=True
        for key,area in (("cruise",mask),("orbit",~mask)):
            if area.any():
                result[key][group].append(reduction(ix[area].ravel(),p,n,f,a))
    assert pos==len(hits)
    return result

def build(parts,quality):
    start = time.monotonic()
    light = Bounce()
    inventory = {level:defaultdict(list) for level in parts}
    rotors = {}
    counts = Counter()
    ink = markings.build(describe)
    seen = set()
    for k in flying:
        spec = describe(k)
        if not spec:
            continue
        group,spin,extra = spec
        if spin and spin not in rotors:
            rotor = matrix(k)
            rotors[spin] = [*rotor[:3,3].tolist(),*rotor[:3,0].tolist()]
        level = levels[int(extra)]
        if level not in inventory:
            continue
        master,error = fidelity(k,extra)
        kept = 0
        for p,n,f,ao,ix,alpha,tex,uv in physical_meshes(k,group,master):
            if tex>=0:
                # Use the material and visibility columns for UVs on markings.
                # This keeps decals registered as the parent mechanism moves.
                coords = markings.encoded(tex,uv,ink)
                f = 32768 | coords[:,0]
                ao = coords[:,1].copy().view("u1").reshape(-1,2)
            ring = 'Polished rims' in items[k]['name'] or 'Pressure panes' in items[k]['name']
            index = downsize(p,n,ix,0 if tex>=0 or ring else error*quality)
            if not len(index):
                continue
            values = reduction(index,p,n,f,ao)
            inventory[level][group,spin].append(values)
            kept += len(index)//3
        counts[group] += kept
        seen.add(k)
    extents={level:{k:np.concatenate([row[0] for row in values]) for k,values in table.items()}
             for level,table in inventory.items()}
    if "cruise" in inventory:
        extents["orbit"]=extents["cruise"]
        sight.program()
        inventory.update(partition(inventory["cruise"]))
    for level,table in inventory.items():
        packed = bytearray()
        meta = {"meshes":[]}
        if level=="cruise":
            assert len(rotors)==4
            meta.update({"assembly":assembly["groups"],"fans":rotors,
                         "camera":next(c for c in stages["25"]["cameras"] if c['frame']==21),
                         "sun":lights["stages"]["25"]["sun"],
                         "sh":light.sky.tolist(),"finishes":catalog["finishes"]})
        for key,bucket in sorted(table.items()):
            row,chunk = encode(key,bucket,light,catalog["finishes"],extents[level])
            meta["meshes"].append(row)
            packed.extend(chunk)
        plain = json_bytes(meta)
        raw = struct.pack("<I",len(plain))+plain+packed
        import zlib
        out = zlib.compress(raw,8)
        (dest/(level+".jet")).write_bytes(out)
        (qa/(level+".json")).write_bytes(plain)
        print(level,len(table),"draws",sum(row[3]//3 for row in meta["meshes"]),"triangles",
              sum(row[2] for row in meta["meshes"]),"vertices",len(raw),"bytes before entropy coding",
              len(out),"bytes",flush=True)
    print(round(time.monotonic()-start,2),"seconds",len(seen),"placements",counts.most_common(5))

if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--components",nargs="+",choices=levels,default=levels)
    p.add_argument("--tolerance",type=float,default=1.)
    args = p.parse_args()
    build(args.components,args.tolerance)
