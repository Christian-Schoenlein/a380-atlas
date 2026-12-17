"""Compress the aircraft into independently loadable WebGL parts.

The detail stream retains the full triangle topology. With 16-bit relative or
24-bit fixed-point positions the rounding error per axis stays below 20 microns.
A coarser stream is used to navigate the distant model and change viewpoints.
"""
import json,os,zlib,hashlib,time
import numpy as np
from pathlib import Path
from io import BytesIO
from PIL import Image
from collections import defaultdict
import meshoptimizer as opt
from gltf_read import File
ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
data=Path('build/web');data.mkdir(exist_ok=True,parents=True)
catalogue=json.loads(Path('build/catalogue.json').read_text())
items=catalogue['items'];scenes=catalogue['scenes']
before=time.monotonic()
opt.encode_vertex_version(0)
opt.encode_index_version(1)
def code(a):
    return json.dumps(a,separators=(',',':'),ensure_ascii=False,allow_nan=False)

def reduce_indices(v,idx,error):
    n=len(idx)
    if n<=48:return idx
    out=np.empty_like(idx)
    sz=opt.simplify(out,idx,v,target_index_count=max(24,3*round(n*.026)),
            target_error=error,options=opt.SIMPLIFY_PRUNE|opt.SIMPLIFY_ERROR_ABSOLUTE)
    if not sz and np.ptp(v,axis=0).max()>.069:
        sz=opt.simplify(out,idx,v,target_index_count=max(24,3*round(n*.044)),
            target_error=error,options=opt.SIMPLIFY_ERROR_ABSOLUTE)
    return out[:sz]

def pack(v,n,uv,ids,idx,low,targets=None):
    ordered=np.empty_like(idx)
    opt.optimize_vertex_cache(ordered,idx,vertex_count=len(v))
    order=np.arange(len(v),dtype='u4')
    count=opt.optimize_vertex_fetch(order,ordered,np.arange(len(v),dtype='u4'))
    order=order[:count]
    assert ordered.max()<count
    v=v[order]
    lo=v.min(axis=0);span=v.max(axis=0)-lo
    wide=not low and bool(span.max()>2.56)
    size=12+4*(uv is not None)+4*wide
    buf=np.zeros((len(v),size),'u1')
    short=buf.view('u2')
    if wide:
        step=np.full(3,1/131072,dtype='f')
        q=np.rint((v-lo)/step).astype('u4')
        assert q.max()<16777216
        buf[:,-4:-1]=q>>16
    else:
        step=np.maximum(span/65535,1.e-10)
        q=np.rint((v-lo)/step).astype('u4')
        assert q.max()<=65535
    short[:,:3]=q;short[:,3]=ids[order]
    buf[:,8:11]=np.rint(np.clip(n[order],-1,1)*127).astype('i1').view('u1')
    spec=[*lo.tolist(),*step.tolist()]
    if uv is not None:
        xy=uv[order]
        a=xy.min(axis=0);b=xy.max(axis=0)
        delta=np.maximum((b-a)/65535,1.e-11)
        short[:,6:8]=np.rint((xy-a)/delta).clip(0,65535).astype('u2')
        spec.extend([*a.tolist(),*delta.tolist()])
    vertices=opt.encode_vertex_buffer(buf)
    indices=opt.encode_index_buffer(ordered)
    args=[count,len(idx),size,len(vertices),len(indices),spec]
    blob=vertices+indices
    if targets:
        morph=[]
        for delta,normal in targets:
            pos=delta[order];norm=normal[order]
            scale=np.maximum(np.max(np.abs(pos),axis=0)/32767.,1.e-10)
            enc=np.zeros((len(order),12),'u1')
            enc.view('i2')[:,:3]=np.rint(pos/scale).clip(-32767,32767).astype('i2')
            enc[:,6:9]=np.rint(norm*63.5).clip(-127,127).astype('i1').view('u1')
            payload=opt.encode_vertex_buffer(enc)
            morph.append([len(payload),*scale.tolist()])
            blob+=payload
        args.append(morph)
    return args,blob

def payload(tid,tmp):
    # Bucket tint, finish properties and all untextured materials into one draw.
    # Atlases that use the same bitmap can also share geometry.
    color=tmp['pbrMetallicRoughness']
    emit=tmp.get('emissiveFactor',[0.,0.,0.])
    ex=tmp.get('extensions',{})
    lum=ex.get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1.)
    clear=ex.get('KHR_materials_clearcoat',{}).get('clearcoatFactor',0.)
    return [*color['baseColorFactor'],color['roughnessFactor'],color['metallicFactor'],clear,0.,
            *(e*lum for e in emit),float('emissiveTexture' in tmp)]

palette=[];pal_id={};textures=[];tex_id={};meshes=[]
archive=defaultdict(list)
routes={}
def materials(f):
    handles=[]
    for tex in f.doc.get('textures',[]):
        source=tex['source'];sampler=f.doc['samplers'][tex['sampler']]
        obj=f.doc['images'][source]
        image=f.bytes(obj['bufferView'])
        h=hashlib.sha256(image).hexdigest()+str(sampler['wrapS'])
        if h not in tex_id:
            idx=len(textures);tex_id[h]=idx
            im=f.picture(source)
            mode='RGBA' if 'A' in im.getbands() else 'RGB'
            im=im.convert(mode)
            info=dict(name=obj['name'],repeat=sampler['wrapS']==10497)
            # Original artwork stays at its designed resolution in the GLB and
            # the close-up texture stream. A small preview saves texture memory.
            out=BytesIO()
            im.save(out,format='WEBP',method=4,quality=95,lossless=mode=='RGBA')
            (data/f'art-{idx}.webp').write_bytes(out.getvalue())
            if max(im.size)>1024:
                im.thumbnail((1024,1024),Image.Resampling.LANCZOS)
                im.save(data/f'art-{idx}-s.webp',quality=92,method=4)
                info['small']=True
            textures.append(info)
        handles.append(tex_id[h])
    refs=[]
    for material in f.materials:
        pbr=material['pbrMetallicRoughness']
        tex=pbr.get('baseColorTexture',material.get('emissiveTexture',{})).get('index')
        tid=handles[tex] if tex is not None else -1
        finish=tuple(payload(tid,material))
        if finish not in pal_id:
            pal_id[finish]=len(palette);palette.append(finish)
        alpha={'MASK':1,'BLEND':2}.get(material.get('alphaMode'),0)
        refs.append((tid,alpha,pal_id[finish]))
    return refs

def part(f,me,refs,low,error):
    bins=defaultdict(list)
    for p in me['primitives']:
        tex,alpha,pid=refs[p['material']]
        pos,n,uv,ix,_=f.geometry(p)
        if low and tex<0 and alpha==0:
            ix=reduce_indices(pos,ix,error)
        if len(ix):bins[(tex,alpha)].append((pos,n,uv,ix,pid,p.get('targets',[])))
    group=[];body=bytearray()
    for (tex,alpha),sub in bins.items():
        v=[];n=[];uv=[];ids=[];indices=[]
        offset=0
        for xyz,nrm,st,ix,pid,keys in sub:
            v.append(xyz);n.append(nrm)
            if tex>=0:
                assert st is not None
                uv.append(st)
            ids.append(np.full(len(xyz),pid,'u2'))
            indices.append(ix+offset);offset+=len(xyz)
        targets=[tuple(np.concatenate([f.get(q[5][i][attr]) for q in sub]) for attr in ('POSITION','NORMAL'))
                 for i in range(len(sub[0][5]))]
        meta,buf=pack(np.concatenate(v),np.concatenate(n),np.concatenate(uv) if uv else None,
                      np.concatenate(ids),np.concatenate(indices),low,targets)
        group.append([tex,alpha,*meta])
        body.extend(buf)
    return group,body

def bundle(file,entry,label):
    global meshes
    f=File(file);refs=materials(f)
    totals=[0]*6
    base=len(meshes)
    for i,me in enumerate(f.meshes):
        j=base+i
        config=entry[j]
        group=config['path'][0]
        if label=='departure':group='Departure • '+group
        if label=='shop':group='Workshop • '+group
        if label=='cut':
            group=group[:2]+'-display'
        if label=='rig':group='Motion • '+group
        if label=='anatomy':group='Section • '+group
        if label=='beds':group='Sleeping • '+group
        if label=='flight':group='In flight • '+group
        key=routes.setdefault(group,len(routes))
        v=[f.acc[p['attributes']['POSITION']] for p in me['primitives']]
        lo=np.min([a['min'] for a in v],axis=0);hi=np.max([a['max'] for a in v],axis=0)
        mid=dict(b=lo.tolist()+hi.tolist(),g=key)
        fine,buf=part(f,me,refs,False,0.)
        tri=sum(a[3]//3 for a in fine)
        assert tri==sum(f.acc[p['indices']]['count']//3 for p in me['primitives'])
        totals[0]+=tri;totals[1]+=len(buf);totals[2]+=sum(a[2] for a in fine)
        # Keep geometric control of the silhouette, thin cut edges and artwork.
        error=.0098
        if group.startswith(('01 ','03 ','04 ','05 ')):error=.0068
        if group.startswith('Flight deck'):error=.006
        if group.startswith('Seats'):error=.015
        if group.startswith('11 '):error=.016
        if label=='rotor':error=.003
        if label=='departure':error=.004
        if label in ('travel','shop'):error=.002
        if tri<330:low,lbuf=fine,buf
        else:low,lbuf=part(f,me,refs,True,error)
        if sum(a[3] for a in low)>.85*tri*3:
            low,lbuf=fine,buf
            mid['same']=True
        if low==[]:
            # Empty far proxy for components smaller than a pixel. Their
            # original meshes are always present in the detail stream.
            mid['tiny']=True
        totals[3]+=sum(a[3]//3 for a in low);totals[4]+=len(lbuf);totals[5]+=sum(a[2] for a in low)
        for tag,details,body in [('l',low,lbuf),('h',fine,buf)]:
            if tag=='h' and mid.get('same'):continue
            mid[tag]=details
            if body:archive[(key,tag)].append((j,bytes(body)))
        meshes.append(mid)
        if i%400==399:print(label,i+1,totals[0],'→',totals[3],round(time.monotonic()-before,1),'s',flush=True)
    print(label,'tri,bytes,verts',totals,'ratio',round(totals[3]/totals[0],3),flush=True)

def write(previous=None):
    summaries=previous.copy() if previous else {}
    for (key,tag),src in sorted(archive.items()):
        blob=bytearray();n=0;curr=[]
        def finish():
            name=f'{key:02}{tag}{n}'
            if name in summaries:raise ValueError(f'Block {name} already contains base airframe geometry')
            packed=zlib.compress(bytes(blob),5)
            (data/(name+'.bin')).write_bytes(packed)
            summaries[name]=[len(packed),len(blob),len(curr)]
            for j,offset in curr:
                meshes[j][tag+'f']=[name,offset]
        for j,buf in src:
            if len(blob)>1950000:
                finish()
                blob.clear();curr.clear();n+=1
            curr.append((j,len(blob)));blob.extend(buf)
        if blob:finish()
    for layer in ['h','l']:
        keys=[v for k,v in summaries.items() if k[2]==layer]
        print(layer,len(keys),'files',sum(sz for sz,_,_ in keys),'compressed',sum(sz for _,sz,_ in keys),'raw')
    print('materials',len(palette),'textures',len(textures),'meshes',len(meshes))
    expected=json.loads(Path('assets/measurements.json').read_text())
    groups=('extra','motion','flight','night','rotor','anatomy','travel','beds','workshop','departure')
    budget={k:catalogue.get(k,{}).get('meshes',0)for k in groups}
    assert len(meshes)==expected['unique_meshes']+sum(budget.values()),(len(meshes),budget)
    def faces(ids):
        return sum(sum(x[3]//3 for x in meshes[items[i]['mesh']].get('h',meshes[items[i]['mesh']]['l'])) for i in ids)
    assert faces(catalogue.get('anatomy',{}).get('reference',scenes['01']['items']))==expected['triangles']
    assert faces(scenes['01']['items'])==scenes['01'].get('placed',expected['triangles'])
    catalogue.update(groups=list(routes),textures=textures,finishes=palette,meshes=meshes,blocks=list(summaries))
    (data/'manifest.json').write_text(code(catalogue))
    if not previous:
        (data/'parked.json').write_text(code(catalogue))
        (data/'parked_stats.json').write_text(json.dumps(summaries))
    (data/'stats.json').write_text(json.dumps(summaries))
    print('Web geometry',round(time.monotonic()-before,1),'s',flush=True)
def main():
    lookup={}
    for ob in items:lookup.setdefault(ob['mesh'],ob)
    bundle('output/A380-841.glb',lookup,'aircraft')
    bundle('build/cuts.glb',lookup,'cut')
    write()

if __name__=='__main__':main()
