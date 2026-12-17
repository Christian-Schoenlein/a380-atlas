"""Make a local zoom pyramid and lossless pick tiles from the cutaway.
Images and geometry are read independently. The 4K gallery shot can act
as a draft until the 331-megapixel Cycles photograph is complete.
"""
from pathlib import Path
import math,sys,os,json,base64,zlib,hashlib
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1]
os.chdir(root)
scratch=Path('build/inspection')
def inspect_data():
    meta=json.load(open(scratch/'index-24000.json'))
    w,h=meta['resolution']
    assert (w,h)==(24000,13800)
    index=np.memmap(scratch/'index-24000.bin','<u2','r',shape=(h,w))
    sections=json.load(open('assets/cutaway.json'))
    parts=meta['partNames']
    markers=[]
    catalogue=json.load(open('build/web/manifest.json'))
    assert parts==[catalogue['items'][idx]['name'] for idx in catalogue['scenes']['41']['items']]
    for group,rows in sections:
        for label,x,y,mag,view,note,key in rows:
            i=int(index[int(y*15),int(x*15)])
            assert i and key in parts[i-1],(key,i,parts[i-1])
            k,n=view.split('-')
            assert catalogue['scenes'][k]['cameras'][int(n)-1]['frame']==int(n)
            markers.append(dict(group=group,label=label,x=x*15,y=y*15,zoom=mag,view=view,note=note,index=i))
    assert len(markers)==40 and len(set(a['label'] for a in markers))==40
    return meta,index,markers

def pyramid(dest,draft=False,refresh=False,labels_only=False):
    meta,index,markers=inspect_data()
    w,h=meta['resolution']
    unit=1000;pad=4
    folder=dest/'Atlas'/'Cutaway'
    folder.mkdir(exist_ok=True,parents=True)
    spec=folder/'map.js'
    file=Path('output/4K/41 Nose to tail.png') if draft else Path('output/A380 - Cutaway.png')
    if not file.exists() and draft:return
    cache=scratch/('draft.json' if draft else 'colour.json')
    signature=[meta['digest'],unit,pad,file.stat().st_size,file.stat().st_mtime_ns,3]
    previous=json.loads(cache.read_text()) if cache.exists() else {}
    populated=previous.get('layers',{})
    valid=(not refresh and signature==previous.get('key') and populated and
           all((folder/(p+'.jpg')).is_file() for p in populated['image']) and
           all((folder/('H'+p+'.js')).is_file() for p in populated['pick']))
    if not valid:
        if labels_only:raise FileNotFoundError('Build the colour and ID tiles once before editing labels.')
        assert hashlib.sha256(index).hexdigest()==meta['digest']
        populated={'image':[],'pick':[]}
        for y in range(0,h,unit):
            for x in range(0,w,unit):
                part=index[y:y+unit,x:x+unit]
                if not np.any(part):continue
                key=f'{x//unit}_{y//unit}'
                populated['pick'].append(key)
                packed=zlib.compress(part.tobytes(),6)
                encoded=base64.b64encode(packed).decode()
                (folder/('H'+key+'.js')).write_text(f'window.a380Pick("{key}","{encoded}")')
        print(len(populated['pick']),'nonempty native hit tiles',flush=True)
        Image.MAX_IMAGE_PIXELS=w*h+1
        im=Image.open(file)
        if not draft:assert im.size==(w,h)
        if im.mode!='RGB':im=im.convert('RGB')
        im.load()
        for level in ([2,3,4] if draft else [0,1,2,3,4]):
            step=2**level
            size=(math.ceil(w/step),math.ceil(h/step))
            if im.size!=size:im=im.resize(size,Image.Resampling.LANCZOS)
            width,height=im.size
            for y in range(0,height,unit):
                for x in range(0,width,unit):
                    if not np.any(index[max(0,(y-pad)*step):(y+unit+pad)*step,
                                        max(0,(x-pad)*step):(x+unit+pad)*step]):continue
                    k=f'{level}_{x//unit}_{y//unit}'
                    box=(max(0,x-pad),max(0,y-pad),min(width,x+unit+pad),min(height,y+unit+pad))
                    patch=im.crop(box)
                    patch.save(folder/(k+'.jpg'),quality=96,subsampling=0,optimize=True)
                    populated['image'].append(k)
            print('Level',level,im.size,'total tiles',len(populated['image']),flush=True)
        cache.write_text(json.dumps(dict(key=signature,layers=populated)))
    include=dict(width=w,height=h,unit=unit,pad=pad,finest=2 if draft else 0,
            visible=meta['visible'],markers=markers,**populated)
    spec.write_text('window.a380Plate='+json.dumps(include,ensure_ascii=False,separators=(',',':')))
    print('Inspection',len(markers),'locations,',meta['visible'],'visible objects,',
          sum(p.stat().st_size for p in folder.iterdir() if p.is_file())//1024,'KiB',flush=True)
if __name__=='__main__':
    draft='--draft' in sys.argv
    pyramid(Path('build/preview') if draft else Path('output'),draft,'--force' in sys.argv,'--markers' in sys.argv)
