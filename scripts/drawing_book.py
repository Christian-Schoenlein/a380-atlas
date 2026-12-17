"""Make one portable drawing table from orthographic Blender plates and Airbus CAD.

Supply the reference DWG converted to DXF under ref/ac.dxf, or the extracted
paths used by ingest.py. Images are cropped, then tiled in world coordinates
so mobile canvas implementations never allocate an 8K backing store.
"""
from pathlib import Path
import base64,hashlib,io,json,sys,os
from PIL import Image,ImageOps
import numpy as np
root=Path(__file__).resolve().parents[1]
os.chdir(root)
import cad,drawing_scans
draft='--draft'in sys.argv
cache=Path('build/table/cache')
cache.mkdir(parents=True,exist_ok=True)
def blob(q):return base64.b64encode(q).decode('ascii')
def count(a):return sum(len(t) for t in a.values())
def encode(a,flip=1):
    commands=[]
    for i,arr in a.items():
        p=arr*np.asarray((flip,1))
        commands.append('M'+' '.join(f'{x:.4f},{y:.4f}'for x,y in p))
    return dict(paths=len(a),samples=count(a),trace=''.join(commands))
def plate(folder,key):
    register=json.loads((folder/'register.json').read_text())
    row=register[key];source=folder/(key+'.png')
    ppm=row['pxm']
    im=Image.open(source)
    w,h=im.size
    assert (w,h)==(ppm*row['width'],ppm*row['height'])
    assert im.mode=='RGBA'
    cx,cy,cz=row['centre']
    projection=key if key in ['Plan','Front','Upper','Main','Lower']else 'Profile'
    if projection=='Front':cx=-cy
    upper=(cy if projection in ('Plan','Upper','Main','Lower') else cz)+row['height']*.5
    left=cx-row['width']*.5
    x0,y0,x1,y1=im.getchannel('A').getbbox()
    x0=max(0,x0-2);x1=min(w,x1+2);y0=max(0,y0-2);y1=min(h,y1+2)
    result=[]
    # Trim transparent space and include a two-pixel filtering guard between tiles.
    siz=2028
    for y in range(y0,y1,siz):
        for x in range(x0,x1,siz):
            r=min(x+siz,x1);b=min(y+siz,y1)
            p=im.crop((x-2,y-2,r+2,b+2))
            if not p.getchannel('A').getbbox():continue
            stamp=hashlib.sha256(p.tobytes()+str(p.size).encode()).hexdigest()[:20]
            name=cache/(stamp+'-97.webp')
            if not name.exists():p.save(name,'WEBP',quality=97,method=5)
            result.append(dict(image=blob(name.read_bytes()),x=left+x/ppm,y=upper-y/ppm,
                w=(r-x)/ppm,h=(b-y)/ppm,edge=2/ppm))
    info=dict(width=w,height=h,ppm=ppm,tiles=result,
        bounds=[left+x0/ppm,upper-y1/ppm,left+x1/ppm,upper-y0/ppm])
    print(key,len(result),'tiles',round(sum(len(a['image']) for a in result)/1.e6,2),'MB',flush=True)
    return info
sheets=Path('build/sheets')
media={}
for n in ('Profile','Front','Plan','Section','Systems','Upper','Main','Lower','Stations'):
    if n in ('Upper','Main','Lower','Stations')or draft:
        if n=='Systems':
            media[n]=dict(sameAs='Section');continue
        media[n]=plate(sheets,'Open' if n=='Section'else n)
    else:media[n]=plate(Path('build/table'),n)
traces=dict(Profile=encode(cad.side),Front=encode(cad.front,-1),Plan=encode(cad.top))
model=json.loads(Path('output/Checks/Aircraft.json').read_text())
check=json.loads(Path('output/Checks/Projections/profile_errors.json').read_text())
for name,q in traces.items():
    s=media[name]
    a=np.asarray(s['bounds']);dims=a[2:]-a[:2]
    ref=np.asarray(model['dimensions'])[[0,2]if name=='Profile'else ([1,2]if name=='Front'else [0,1])]
    print('Orthographic envelope',name,dims.round(3),ref,flush=True)
    assert np.max(abs(ref-dims))<.25
    q['within']=check[name]['pctWithin10cm']
seats=json.loads(Path('build/catalogue.json').read_text())
places=[]
for key in seats['scenes']['01']['items']:
    k=seats['items'][key]
    if 'seat_id' not in k.get('props',{}):continue
    matrix=k['matrix']
    x,y,z=matrix[12:15]
    places.append([k['props']['seat_id'],round(x,4),round(y,4),'Upper' if z>7 else 'Main'])
assert len(places)==len(set(a[0]for a in places))==509 and sum(p[-1]=='Upper' for p in places)==121
scan,streams,inflate=drawing_scans.bundle('--release'in sys.argv)
table=dict(plates=media,airbus=traces,dims=model['dimensions'],seats=places,scan=scan)
markup=Path('viewer/drawing.html').read_text()
markup=markup.replace('<!--ICON-->',blob(Path('assets/aircraft-mark.svg').read_bytes()))
markup=markup.replace('/*CONTENT*/null',json.dumps(table,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/'))
markup=markup.replace('/*STYLE*/',Path('viewer/drawing.css').read_text()+'\n'+Path('viewer/scan.css').read_text())
markup=markup.replace('/*INFLATE*/',inflate)
markup=markup.replace('/*SCAN*/',Path('viewer/section-export.js').read_text()+'\n'+Path('viewer/scan.js').read_text())
markup=markup.replace('<!--STREAMS-->',streams)
markup=markup.replace('/*APPLICATION*/',Path('viewer/drawing.js').read_text())
dest=Path('output/A380 Drawings.html' if '--release' in sys.argv else 'build/table/Draft.html' if draft else 'build/table/Proof.html')
dest.write_text(markup)
print(dest,dest.stat().st_size,'bytes',len(places),'seats',sum(len(a)for a in cad.views),'traces',flush=True)
