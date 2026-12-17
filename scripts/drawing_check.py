"""Read the standalone drawings back without a browser or source geometry.

Check every compressed line record against its digest and each registered
colour tile against its advertised physical extents. At the near clipping
plane, a line endpoint should project onto a visible sample or very near one.
Record this last comparison as a diagnostic, since thin, transparent and
open surfaces need not contribute opacity on the aft side of the plane.
"""
from pathlib import Path
import argparse,base64,io,json,re,hashlib,zlib
from collections import Counter
import numpy as np
from PIL import Image

def checks(file,partial=False):
    markup=file.read_bytes()
    filehash=hashlib.sha256(markup).hexdigest()
    a=markup.index(b'<script>const book=')+len(b'<script>const book=')
    book=json.loads(markup[a:markup.index(b'</script>',a)])
    assert set(book)=={'scan','outlines','dims','seats','plates'}
    assert np.allclose(book['dims'],[72.73,79.75211,24.10],atol=.00002)
    cad=book['outlines']
    assert set(cad)=={'Profile','Plan','Front'}
    for v in cad.values():
        trace=v['trace']
        assert trace.count('M')==v['paths'] and trace.count(',')==v['samples']
        assert re.fullmatch(r'[M0-9 ,.\-]+',trace)
    paths=sum(v['paths']for v in cad.values())
    samples=sum(v['samples']for v in cad.values())
    assert all(v['paths'] > 100 and v['samples'] >= 2*v['paths'] for v in cad.values())
    places={p[0]:p[1:]for p in book['seats']}
    assert len(places)==len(book['seats'])==509
    seats=Counter(o[-1]for o in places.values())
    assert seats=={'Main':388,'Upper':121}
    def image(content):
        blob=base64.b64decode(content,validate=True)
        im=Image.open(io.BytesIO(blob))
        assert im.format=='WEBP' and max(im.size)<=2048
        im.load()
        return im
    def tile(t,ppm):
        im=image(t['image'])
        assert abs(im.width-4-ppm*t['w'])<.00001
        assert abs(im.height-4-ppm*t['h'])<.00001
        a=im.convert('RGBA').getchannel('A')
        assert a.getbbox()
        return a.crop((2,2,im.width-2,im.height-2))
    sheets=book['plates']
    assert set(sheets)=={'Upper','Main','Lower','Stations','Section','Systems','Profile','Front','Plan'}
    q=0
    for sheet,p in sheets.items():
        assert p['tiles'] and p['width']>0 and p['height']>0
        x0,y0,x1,y1=p['bounds']
        for t in p['tiles']:
            assert t['x']>=x0-1e-6 and t['y']<=y1+1e-6
            assert t['x']+t['w']<=x1+1e-6 and t['y']-t['h']>=y0-1e-6
            tile(t,p['ppm'])
            q+=1
    assert q==54
    scan=book['scan']
    assert scan['triangles']==50214903
    assert scan['depth']==2.30 and scan['units_per_m']==100000
    assert len(scan['groups'])==60 and len(scan['parts'])==4250
    assert len(scan['families'])==8
    assert len(set(scan['cad']['layers']))==60
    assert scan['cad']['prefix'].endswith('ENTITIES\n')
    assert scan['cad']['suffix'].rstrip().endswith('EOF')
    for name,i in scan['parts']:assert name and 0<=i<60
    assert image(scan['thumb']).width>=700
    stations=scan['stations']
    order=[s['mm']for s in stations]
    assert len(stations)==267 and order==sorted(set(order))
    frames={s['frame']for s in stations if s.get('frame')}
    assert len(frames)==94
    seen=set()
    ids=set()
    totals=Counter()
    rate=[]
    pat=rb'<script id="plane-([0-9]{5})" type="application/json">([^<]+)</script>'
    for row,match in zip(stations,re.finditer(pat,markup),strict=True):
        mm=int(match.group(1))
        assert mm==row['mm']
        pack=json.loads(match.group(2))
        binary=zlib.decompress(base64.b64decode(pack['packed'],validate=True))
        delta=np.frombuffer(binary,dtype='u1').reshape(20,-1).T
        raw=np.cumsum(np.ascontiguousarray(delta).view('<i4'),axis=0,dtype='<i4')
        assert hashlib.sha256(raw.tobytes()).hexdigest()==row['hash'],mm
        assert raw.shape==(row['segments'],5)
        assert np.all(raw[1:,0]>=raw[:-1,0]) and raw[0,0]>=0 and raw[-1,0]<4250
        assert np.all(np.any(raw[:,1:3]!=raw[:,3:5],axis=1))
        parts=np.unique(raw[:,0])
        assert len(parts)==row['objects']
        ids.update(map(int,parts))
        names={scan['parts'][k][0].split(' · ')[0]for k in parts}
        for seat in row.get('seats',()):
            assert seat in names and seat not in seen and abs(places[seat][0]*1000-mm)<.61,(mm,seat)
            seen.add(seat)
        totals['segments']+=len(raw)
        if not pack['tiles']:
            assert partial,mm
            continue
        ppm=108
        if partial:
            item=pack['tiles'][0]
            ppm=round((image(item['image']).width-4)/item['w'])
        left=-row['width']*.5
        upper=row['base']+row['height']
        width=round(row['width']*ppm)
        height=round(row['height']*ppm)
        mask=Image.new('L',(width,height))
        for t in pack['tiles']:
            pic=tile(t,ppm)
            x=(t['x']-left)*ppm
            y=(upper-t['y'])*ppm
            assert abs(x-round(x))<.00001 and abs(y-round(y))<.00001
            x,y=round(x),round(y)
            assert x>=0 and y>=0 and x+pic.width<=width and y+pic.height<=height
            mask.paste(pic,(x,y))
            totals['section_tiles']+=1
        box=mask.getbbox()
        assert box and 0<box[0]<box[2]<width and 0<box[1]<box[3]<height
        pts=raw[:,1:].reshape(-1,2)/scan['units_per_m']
        xs=np.floor((pts[:,0]-left)*ppm).astype(int)
        ys=np.floor((upper-pts[:,1])*ppm).astype(int)
        assert xs.min()>=0 and ys.min()>=0 and xs.max()<width and ys.max()<height
        # Probe a small neighbourhood of each endpoint without growing the
        # whole raster. A furthest diagonal of two pixels allows for AA.
        alpha=np.asarray(mask)
        good=alpha[ys,xs]>0
        for dx in (-2,-1,0,1,2):
            for dy in (-2,-1,0,1,2):
                if dx or dy:
                    remaining=np.flatnonzero(~good)
                    good[remaining]=alpha[(ys[remaining]+dy).clip(0,height-1),
                                          (xs[remaining]+dx).clip(0,width-1)]>0
        totals['section_native_pixels']+=width*height
        totals['section_images']+=1
        totals['visible_endpoints']+=int(good.sum())
        totals['endpoints_tested']+=len(good)
        rate.append((float(good.mean()),mm))
    assert seen==set(places)
    assert totals['segments']==scan['segments']==5900948
    assert len(ids)==scan['visible']==3220
    assert partial or totals['section_images']==267
    ratio=totals['visible_endpoints']/max(1,totals['endpoints_tested'])
    info=dict(file=file.name,sha256=filehash,bytes=len(markup),comparison_tiles=q,
              projections=len(cad),cad_paths=paths,cad_points=samples,plates=len(sheets),
              positions=len(stations),frames=len(frames),seats=dict(seats),parts=len(ids),
              assemblies=len(scan['groups']),source_triangles=scan['triangles'],
              calibrated_endpoints_fraction=ratio,low_coverage_sections=[list(q)for q in sorted(rate)[:5]],
              **dict(totals))
    print('Drawings',len(stations),'sections',dict(totals),'coverage',round(ratio,7),sorted(rate)[:5])
    return info

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',nargs='?',type=Path,default=Path('output/A380 Drawings.html'))
    p.add_argument('--partial',action='store_true')
    p.add_argument('--report',type=Path)
    args=p.parse_args()
    checks_out=checks(args.file,args.partial)
    if args.report:args.report.write_text(json.dumps(checks_out,indent=2)+'\n')
