"""Close-up geometry for small, self-contained files.

The tabletop model remains light when orbiting the assembled aircraft.
Opening a room or undercarriage assembly replaces that particular group with
a finer version of the same original surfaces, including all 509 seats.
"""
from pathlib import Path
from collections import Counter,defaultdict
import os,zlib,sys,json,time,base64,hashlib
import numpy as np
import meshoptimizer as opt
from PIL import Image
from io import BytesIO
from pocket_data import code,msg,b64,bake,pack,root,out,M
from miniature import files,objects,Paint,bitmap,shell_geometry,edge_weld,prune

DIST={'stairs':.009,'spiral':.009,'flight':.0027,'crew':.014,'main':.024,'upper':.020,
      'nose':.012,'wtL':.019,'wtR':.019,'btL':.017,'btR':.017,
      'rad':.011,'av':.027,'water':.03,'box':.037,'cool':.035,'bbL':.031,'bbR':.031,
      'wbL':.03,'wbR':.03,'pilot':.019,'LDpanels':.040,'CCroof':.02,'hold':.028}
def independent(key,name,layer):
    if layer.startswith('Seats'):
        if 'Locator' in name:return None
        return .0068 if key=='upper' else .0074
    if key=='flight':
        if not name.startswith('FD '):return .031
        if any(s in name for s in ('trim','slots','shell','console returns','risers','Equipment storage')):return .011
    if key in ('nose','wtL','wtR','btL','btR'):
        if 'Tyre' in name:return .0035
        if 'Split rim' in name:return .007
        if 'Brake lines' in name or 'Parked gear doors' in name:return .005
        if 'Oleo' in name or 'Bogie beam' in name:return .009
        if 'Moulded' in name:return .004
    if key in ('main','upper') and 'floor & side' in layer:return .018
    return DIST[key]

def photo(rgb,lossless=False,q=91):
    a=Image.fromarray(np.ascontiguousarray(rgb))
    buf=BytesIO();a.save(buf,'WEBP',method=6,quality=q,lossless=lossless)
    return b64(buf.getvalue())
def combined(bits):
    vertex,normal,tex,index=[],[],[],[]
    base=0
    for v,n,q,i in bits:
        vertex.append(v);normal.append(n);tex.append(q);index.append(i+base)
        base+=len(v)
    return tuple(np.concatenate(a,axis=0).astype(dt,copy=False)
                 for a,dt in zip((vertex,normal,tex,index),('f','f','f','i')))
def make():
    start=time.monotonic()
    opt.encode_vertex_version(0);opt.encode_index_version(1)
    atlas=Paint()
    # Group any repeated geometry by source mesh, with the original placement
    # kept in the vertex buffer so that lighting sees its actual surroundings.
    bymesh=defaultdict(list)
    for k,name,layers,lib,i,T in objects('42'):
        if k not in DIST:continue
        eps=independent(k,name,layers[0])
        if eps is None:continue
        det=np.linalg.det(T[:3,:3])
        assert abs(det)>.000001
        # Mirrored fittings and width variants get independent geometry.
        gram=tuple(np.round((T[:3,:3].T@T[:3,:3]).ravel(),5))
        bymesh[k,lib,i,eps,np.sign(det),gram].append((name,T))
    bygroup=defaultdict(list);units=[];aux=[];placements=[];totals=Counter()
    meta={};chairs=[]
    def record(k,label,bits,seen):
        v,n,st,tr=combined(bits)
        units.append((k,label,v,n,st,tr))
        totals[k]+=len(tr)*len(seen)
        poses=[]
        if len(seen)>1:
            inv=np.linalg.inv(seen[0][1])
            for name,T in seen[1:]:
                rel=T@inv
                assert np.allclose(np.eye(3),rel[:3,:3]@rel[:3,:3].T,atol=.00002)
                poses.append(np.round(rel.T,7).ravel().tolist())
                pos=(v@rel[:3,:3].T+rel[:3,3]).astype('f')
                nn=(n@rel[:3,:3].T).astype('f')
                aux.append((k,label,pos,nn,st,tr))
        placements.append(poses)
    instrument_maps={}
    for (k,lib,i,eps,side,gram),seen in bymesh.items():
        name,T=seen[0]
        if k in ('main','upper') and name[:1].isdigit():
            chairs.extend(n for n,mat in seen)
        f=files[lib]
        tile=defaultdict(list)
        for primitive in f.meshes[i]['primitives']:
            v,n,uv,tr,mat=f.geometry(primitive)
            # The wheel-well seal belongs on the belly, which is absent
            # while inspecting the leg on its own. Leave its perimeter
            # strip and fasteners on the complete aircraft.
            if 'Parked gear doors' in name and mat['name'] in ('A380 • Joint','A380 • Titanium'):continue
            colour=mat['pbrMetallicRoughness']
            external=colour.get('baseColorTexture',{}).get('index')
            screen=mat.get('emissiveTexture',{}).get('index')
            if k=='flight' and uv is not None and (external is not None or screen is not None):
                key='Screens' if screen is not None else 'Legends'
                ref=(lib,screen if screen is not None else external)
                assert instrument_maps.setdefault(key,ref)==ref
                kept=tr
                label='Screens' if key=='Screens' else 'Text-'+mat['name'].split()[-1]
            else:
                if np.max(np.ptp(v,axis=0))<eps*.6:continue
                if uv is None and len(tr)>36:kept=edge_weld(v,n,tr,eps)
                else:kept=prune(v,tr,eps)
                label='Studio'
            if not len(kept):continue
            used,ix=np.unique(kept,return_inverse=True)
            if label!='Studio':
                q=uv[used].copy();q[:,1]=1-q[:,1]
            else:q=atlas.map(lib,mat,uv[used] if uv is not None else None,len(used))
            tile[label].append(shell_geometry(v[used],n[used],q,ix.reshape((-1,3)),T))
        for label,bits in tile.items():
            if len(seen)==1:bygroup[k,label].extend(bits)
            else:record(k,label,bits,seen)
    for (k,label),bits in bygroup.items():record(k,label,bits,[('all',None)])
    assert set(totals)==DIST.keys() and len(set(chairs))==len(chairs)==509
    msg('Prepared',len(units),'buffers',len(aux),'copies',totals.total(),'triangles',sum(len(q[-1])for q in units),'unique')
    msg('Parts',dict(totals.most_common()))
    samples=int(os.environ.get('PASSES','48'))
    light=bake(units+aux,{},samples,visible=len(units))
    textures={'Studio':photo(atlas.rgb,True),'StudioFinish':photo(atlas.pbr,True)}
    assert set(instrument_maps)=={'Screens','Legends'}
    for label,(lib,i) in instrument_maps.items():
        f=files[lib]
        im=f.picture(f.doc['textures'][i]['source'])
        im.thumbnail((2560,2560),Image.Resampling.LANCZOS)
        if label=='Legends':
            assert im.mode=='RGBA'
            # The source contains white ink on a transparent ground.
            # Keep full RGB under the mask when minifying at grazing angles.
            a=np.array(im);a[:,:,:3]=255
            textures[label]=photo(a,True)
        else:textures[label]=photo(np.array(im),q=93)
    msg('Texture payload',[(k,len(a))for k,a in textures.items()])
    blocksize=Counter();worst=0;offset=0
    for (k,label,v,n,q,tr),poses in zip(units,placements):
        m=light[offset:offset+len(v)];offset+=len(v)
        assert np.isfinite(m).all()and m.min()>=0 and m.max()<=1
        args,blob,error=pack(v,n,q,m,tr)
        worst=max(worst,error)
        row=meta.setdefault(k,dict(records=[],chunks=[],faces=totals[k]))
        row['records'].append(dict(material=label,stream=args,placements=poses))
        row['chunks'].append(blob)
    assert np.all(light[offset:]<0)
    for k,row in meta.items():
        blob=zlib.compress(b''.join(row.pop('chunks')),7)
        row['data']=b64(blob)
        blocksize[k]=len(blob)
    msg('Packed',blocksize.total(),'geometry bytes',dict(blocksize.most_common()))
    assert worst<.00065
    result=dict(groups=meta,maps=textures,worst_m=worst,seats=sorted(chairs),triangles=totals.total(),
                unique=sum(len(q[-1])for q in units),draws=len(units),samples=samples)
    path=out/'Details.json'
    path.write_text(code(result))
    msg('Wrote',path.name,path.stat().st_size,'bytes',round(time.monotonic()-start,1),'seconds')
if __name__=='__main__':make()
