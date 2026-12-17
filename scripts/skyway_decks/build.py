"""Pack the original assembly's deck meshes, local visibility and instance transforms."""
from pathlib import Path
import argparse,sys,subprocess
sys.dont_write_bytecode=True
from surfaces import surfaces,merged
from probes import bake
import base64, json, struct, zlib, io
import meshoptimizer as opt
import numpy as np
from PIL import Image

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--geometry-only',action='store_true',help='write qa/skyway/decks/rays.in for a separate lighting pass')
parser.add_argument('--import-probes',action='store_true',help='adopt a matching 64-sample probes.raw from the Linux renderer')
parser.add_argument('--landing',action='store_true',help='fit both stair landings in the Flight 6 overlay')
args=parser.parse_args()
root=Path(__file__).resolve().parents[2]
src=root/'build/pocket'
dest=root/'build/skyway/decks'
qa=root/'qa/skyway/decks'
if args.landing:
    from forward import refit, surround
    qa=qa.parent/'landing-6/decks'
    dest=dest.parent/'landing-6/site/decks'
dest.mkdir(exist_ok=True,parents=True)
detail=json.loads((src/'Details.json').read_text())
model=json.loads((src/'Aircraft.json').read_text())
assert len(set(detail['seats']))==509
groups='trimL trimR bodyL bodyR wtL wtR btL btR wbL wbR bbL bbR nose av flight pilot stairs spiral main upper Mroof Uroof Mduct Uduct hold crew water box cool bulk power CCroof LDroof LDpanels'.split()
refine=set('flight main upper stairs spiral crew hold pilot LDpanels CCroof water'.split())
opt.encode_vertex_version(0)
opt.encode_index_version(1)

def readImage(data,name):
    return Image.open(io.BytesIO(base64.b64decode(data['maps'][name]))).convert('RGB')

# One atlas for both source palettes. Keep swatches and artwork in separate
# padded tiles to prevent material bleed at long distances.
books=[(readImage(data,rgb),np.asarray(readImage(data,pbr)))
       for data,rgb,pbr in [(model,'Lacquer','Finish'),(detail,'Studio','StudioFinish')]]
atlas=Image.new('RGB',(1024,1024))
masks,roofs,swatches=surfaces()
books.append(swatches)
tiles={}
probeInput=[]
qa.mkdir(exist_ok=True,parents=True)
def mapSurface(uv,source):
    if source==3:
        # Keep the instrument pages and display glass legible in the cockpit.
        tile=readImage(detail,'Screens').resize((512,512),Image.Resampling.LANCZOS)
        atlas.paste(tile,(0,512))
        return np.column_stack((uv[:,0]*.5,1.-uv[:,1]*.5)),np.tile(np.array([[60,0]],'u1'),(len(uv),1))
    xy=np.column_stack([uv[:,0],1-uv[:,1]])*2048
    pixels=xy.astype('i').clip(0,2047)
    rgb,pbr=books[source]
    mr=pbr[pixels[:,1],pixels[:,0],1:]
    exposed=np.zeros_like(xy)
    for palette in (True,False):
        idx=np.where((pixels[:,1]<128)==palette)[0]
        if not len(idx):continue
        side,size,start=(16,8,0) if palette else (192,96,128)
        origin=np.array([0,start])
        blocks=(pixels[idx]-origin)//side
        for bx,by in np.unique(blocks,axis=0):
            local=idx[(blocks[:,0]==bx)&(blocks[:,1]==by)]
            corner=origin+np.array([bx,by])*side
            key=(source,palette,bx,by)
            if key not in tiles:
                j=sum(k[1]==palette for k in tiles)
                nx=1024//size
                target=(j%nx*size,j//nx*size+(0 if palette else 64))
                assert target[1]+size<=(64 if palette else 512)
                tiles[key]=target
                atlas.paste(rgb.crop((*corner,*(corner+side))).resize((size,size),Image.Resampling.LANCZOS),target)
            exposed[local]=tiles[key]+(xy[local]-corner)*(size/side)
    return exposed/1024,mr

def streams(raw,meshes):
    cursor=0
    for m in meshes:
        _,_,n,k,stride,vb,ib,box=m['stream']
        chunk=raw[cursor:cursor+vb+ib]
        cursor+=vb+ib
        yield m,chunk
    assert cursor==len(raw)

def content():
    raw=zlib.decompress(base64.b64decode(model['geometry']))
    for m,chunk in streams(raw,model['meshes']):
        if m['group'] in groups and m['group'] not in refine and m['group'] not in roofs:
            yield m['group'],0,m,chunk
    for key in groups:
        if key not in refine:continue
        group=detail['groups'][key]
        raw=zlib.decompress(base64.b64decode(group['data']))
        for m,chunk in streams(raw,group['records']):
            if m['material']=='Screens':
                yield key,3,m,chunk
                continue
            if m['material'].startswith('Text-'):continue
            assert m['material']=='Studio'
            yield key,1,m,chunk

def raw(key,srcId,m,chunk):
    _,_,n,k,stride,vb,ib,b=m['stream']
    d=opt.decode_vertex_buffer(n,stride,chunk[:vb]).view('u1')
    i=opt.decode_index_buffer(k,4,chunk[vb:]).view('u4')
    p=(d.view('u2')[:,:3]*np.array(b[3:6])+b[:3]).astype('f')
    uv=d.view('u2')[:,6:8]*np.array(b[8:])+b[6:8]
    poses=m.get('placements',[])
    if key in ['main','upper'] and poses and k>2000:
        # The local seat origin and all transforms remain the Blender ones.
        short=np.empty_like(i)
        nout=opt.simplify(short,i,p,target_index_count=int(k*.24)//3*3,
              target_error=.019,options=opt.SIMPLIFY_PRUNE|opt.SIMPLIFY_ERROR_ABSOLUTE)
        if nout>k*.17:i=np.concatenate([short[:nout],i])
    if key in ['main','upper'] and not poses:
        # The 3 mm inset drawn over an identical backing on the central
        # galley return breaks down at flight distances. Keep the backing.
        z=(5.15 if key=='main' else 7.90)+np.array([.51,1.95])
        tri=i.reshape(-1,3)
        overlay=(np.abs(p[tri,2][:,:,None]-z).min(2)<.002).all(1)&(np.ptp(p[tri,2],axis=1)>1.43)
        i=tri[~overlay].ravel()
    if key=='flight' and srcId==1:
        short=np.empty_like(i)
        nout=opt.simplify(short,i,p,target_index_count=int(k*.50)//3*3,
              target_error=.009,options=opt.SIMPLIFY_PRUNE|opt.SIMPLIFY_ERROR_ABSOLUTE)
        i=short[:nout]
    if key in ['bodyL','bodyR']:
        # Weld coincident hard edges on the structural ribs. The renderer
        # reconstructs sharp normals per facet so they stay crisp.
        _,unique,inv=np.unique(np.c_[d[:,:6],d[:,12:]],axis=0,return_index=True,return_inverse=True)
        light=d[:,6:8]
        d=d[unique]
        d[:,8:11]=0
        for c in range(2):
            d[:,6+c]=np.rint(np.bincount(inv,light[:,c])/np.bincount(inv)/16)*15
        p=p[unique]
        uv=uv[unique]
        i=inv[i].astype('u4')
        sortedIndices=np.empty_like(i)
        opt.optimize_vertex_cache(sortedIndices,i,vertex_count=len(p))
        i=sortedIndices
        n=len(p)
    return d,i,p,b[:6],uv,np.zeros(n,dtype=bool)

def pack(key,srcId,poses,data,original=0):
    d,i,p,b,uv,emission=data
    n=len(p)
    coarse=max(0,len(i)-original) if original else 0
    peel=np.zeros(n,dtype=bool)
    if key in masks:
        peel=masks[key].query(p,distance_upper_bound=.001)[0]<.001
        tri=i.reshape(-1,3)
        peel[tri[peel[tri].sum(1)>=2]]=True
    skip=0
    if key in ('upper','main') and peel.all() and poses:
        # The same cart may also sit in a central galley that stays on view.
        for j,t in enumerate(poses):
            a=np.reshape(t,(4,4)).astype('f')
            if not (masks[key].query(p@a[:3,:3]+a[3,:3],distance_upper_bound=.001)[0]<.001).any():
                skip|=1<<j
    if key in ['main','upper','Mroof','Uroof','stairs','spiral','flight','pilot']:
        tri=i.reshape(-1,3)
        tri=tri[coarse//3:]
        valid=~peel[tri].any(1)
        if key in roofs:valid&=np.abs(p[tri,1].mean(1))<1.17
        q=p[tri[valid]]
        probeInput.append(q)
        for j,t in enumerate(poses):
            a=np.reshape(t,(4,4)).astype('f')
            world=p[tri] if (skip>>j)&1 else q
            probeInput.append(world@a[:3,:3]+a[3,:3])
    order=np.arange(n,dtype='u4')
    count=opt.optimize_vertex_fetch(order,i,np.arange(n,dtype='u4'))
    ids=order[:count]
    tex,mr=mapSurface(uv[ids],srcId)
    out=np.zeros((count,16),dtype='u1')
    # Match the quantization grid to the projection scale. This preserves
    # sub-mm seat and cockpit detail without burning bits on unused ranges.
    step=np.maximum(np.array(b[3:]),.001 if 'body' in key else .00032 if key=='flight' else .00055)
    q=np.rint((p[ids]-b[:3])/step).clip(0,65535).astype('u2')
    assert np.abs(q*step+b[:3]-p[ids]).max()<.0006
    out.view('u2')[:,:3]=q
    b=b[:3]+step.tolist()
    out[:,6:8]=np.rint(d[ids,6:8]/16).astype('u1')
    out[:,7]|=peel[ids].astype('u1')*64+emission[ids].astype('u1')*128
    if key=='hold':
        fittings=masks['cargoDoors'].query(p[ids],distance_upper_bound=.001)[0]<.001
        out[fittings,7]|=128
    if srcId==3:out[:,7]|=192
    out[:,8:11]=np.rint(d.view('i1')[ids,8:11]*(63/127)).astype('i1').view('u1')
    out[:,11]=(mr[:,0]>>4) + (mr[:,1]&240)
    out.view('u2')[:,6:8]=np.rint(tex*4096).astype('u2')
    assert count<65536 and i.max()<count
    vb=opt.encode_vertex_buffer(out)
    ib=opt.encode_index_buffer(i)
    return [count,len(i),len(vb),len(ib),b[:6],skip,poses,coarse],vb+ib

records={g:[] for g in groups}
refitted=set()
for key,srcId,m,chunk in content():
    data=raw(key,srcId,m,chunk)
    if args.landing and not m.get('placements') and key in ('stairs','main'):
        if refit(key,data):
            refitted.add(key)
    records[key].append(pack(key,srcId,m.get('placements',[]),data,m['stream'][3]))
for key,parts in roofs.items():
    records[key].append(pack(key,2,[],merged(parts)))
if args.landing:
    assert refitted=={'main','stairs'},'Could not identify both stairways in the compact source'
    records['main'].append(pack('main',1,[],merged(surround(*books[1]))))
np.concatenate(probeInput).astype('<f4').tofile(qa/'rays.in')
meta={}
chunks=[]
triangles=0
for key,parts in records.items():
    assert len(parts)
    meta[key]=[d for d,_ in parts]
    payload=b''.join(chunk for _,chunk in parts)
    chunks.append(payload)
    tris=sum((d[1]-d[7])//3*(1+len(d[6])) for d,_ in parts)
    triangles+=tris
    print(key,len(parts),tris,len(zlib.compress(payload,4)))
header=json.dumps(meta,separators=(',',':')).encode()
out=zlib.compress(struct.pack('<I',len(header))+header+b''.join(chunks),6)
(dest/'decks.bin').write_bytes(out)
atlas.save(dest/'deck.webp',method=4,quality=92)
print('Triangles',triangles,'geometry',len(out),'atlas',(dest/'deck.webp').stat().st_size)

if not args.landing:
    subprocess.run([root/'viewer/node_modules/.bin/esbuild', root/'viewer/skyway/decks/decks-worker.js',
                    '--bundle','--minify','--outfile='+str(dest/'decks-worker.js')],check=True)

if not args.geometry_only:
    bake(root,qa,dest,args.import_probes)
    print('Total package',sum(p.stat().st_size for p in dest.glob('*') if p.is_file()),'bytes')
