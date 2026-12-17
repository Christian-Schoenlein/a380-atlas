"""Package the physical slices as independent compressed records within one HTML.

A browser decodes at most a few adjacent sections at once. The position of each
raster fragment is represented in metres so it shares the line renderer's lens.
"""
from pathlib import Path
import base64,hashlib,io,json,os,subprocess
from PIL import Image,ImageOps
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parents[1]
folder=root/'build/stations'
lines=root/'build/native-cuts'
cache=folder/'cache'
cache.mkdir(exist_ok=True,parents=True)
def blob(q):return base64.b64encode(q).decode('ascii')
def compact(data):return json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def fragment(im,key):
    stamp=hashlib.sha256(im.tobytes()+str(im.size).encode()).hexdigest()[:26]
    file=cache/(key+'-'+stamp+'.webp')
    if not file.exists():
        buf=io.BytesIO()
        im.save(buf,'WEBP',method=4,quality=95,exact=True)
        file.write_bytes(buf.getvalue())
    return blob(file.read_bytes())
def one(args):
    record,strict=args
    key=f'{record["mm"]:05d}'
    binary=lines/(key+'.z')
    probe=folder/'renders'/(key+'.png')
    test=root/'qa/section-proof-d'/(key+'.png')
    value=dict(packed=blob(binary.read_bytes()),tiles=[])
    if not probe.exists() and not strict:probe=test
    if probe.is_file():
        sourcehash=hashlib.sha256(probe.read_bytes()).hexdigest()
        memo=cache/f'{key}-{sourcehash[:26]}-95.json'
        if memo.exists():value['tiles']=json.loads(memo.read_text())
        else:
            im=Image.open(probe)
            assert im.mode=='RGBA'
            ppm=im.width/record['width']
            assert ppm==im.height/record['height']
            if strict:assert ppm==108
            W,H=im.size
            top=record['base']+record['height']
            left=-record['width']*.5
            # Trim each tile down to the actual section. For aircraft tips
            # this avoids allocating transparent strips tens of metres long.
            alpha=im.getchannel('A')
            for tx in range(0,W,2016):
                for ty in range(0,H,2016):
                    end,bottom=min(tx+2016,W),min(ty+2016,H)
                    clip=alpha.crop((tx,ty,end,bottom)).getbbox()
                    if not clip:continue
                    a,b,c,d=clip
                    x=max(tx,tx+a-2);y=max(ty,ty+b-2)
                    r=min(end,tx+c+2);s=min(bottom,ty+d+2)
                    core=im.crop((x-2,y-2,r+2,s+2))
                    value['tiles'].append(dict(x=left+x/ppm,y=top-y/ppm,w=(r-x)/ppm,h=(s-y)/ppm,
                                             image=fragment(core,key)))
            assert len(value['tiles'])
            memo.write_text(compact(value['tiles']))
    elif strict:raise ValueError('Missing plate '+key)
    return ('<script id="plane-'+key+'" type="application/json">'+compact(value)+'</script>',len(value['tiles']))
def bundle(strict=False):
    from section_dxf import template
    manifest=json.loads((lines/'index.json').read_text())
    manifest['cad']=template(manifest['groups'])
    rows=manifest['stations']
    assert len(rows)==267 and len(manifest['parts'])==4250
    with ThreadPoolExecutor(max_workers=3)as pool:elements=list(pool.map(one,[(p,strict)for p in rows]))
    n=sum(bool(size) for _,size in elements)
    print(n,'of',len(rows),'colour plates',sum(t for _,t in elements),'tiles',flush=True)
    if strict:assert n==267
    with Image.open(root/'build/table/Profile.png')as im:
        dims=im.getchannel('A').getbbox()
        thumb=im.crop(dims)
        thumb.thumbnail((750,308),Image.Resampling.LANCZOS)
        manifest['thumb']=fragment(thumb,'index')
    dep=root/'viewer/node_modules/fflate'
    source='import {unzlibSync} from "fflate";window.unpackSection=unzlibSync;'
    unpack=subprocess.run(['node_modules/.bin/esbuild','--bundle','--minify','--platform=browser',
           '--target=es2020','--legal-comments=none'],input=source,text=True,cwd=root/'viewer',
           stdout=subprocess.PIPE,check=True)
    license_=(dep/'LICENSE').read_text().strip()
    return manifest,'\n'.join(e[0]for e in elements),'/*! fflate\n'+license_+'\n*/\n'+unpack.stdout
if __name__=='__main__':bundle()
