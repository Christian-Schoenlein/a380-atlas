"""Check every seated and lying camera. Compare matching stills over their common sensor."""
from pathlib import Path
from collections import Counter,defaultdict
import argparse,hashlib,json,base64,zlib
import numpy as np
from PIL import Image,ImageDraw,ImageOps
from light_review import still,align,box,evaluate,label,qa

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def identity(folder):
    return dict(manifest=digest(folder/'Atlas/catalogue.js'),web=digest(folder/'Explore A380.html'),
                light=digest(folder/'Atlas/radiance.js'))

def read(root):
    cfg=json.loads((root/'configuration.json').read_text())
    rows=[json.loads(line) for line in (root/'frames.jsonl').read_text().splitlines()]
    names={r['name']:r for r in rows}
    assert len(rows)==len(names)
    return cfg,names

def sample(root,r):
    p=root/(r['name']+'.jpg')
    assert digest(p)==r['sha256'] and p.stat().st_size==r['bytes']
    return still(p),box(r['crop'])

def match(base,roots,records,width=540):
    ref=records[-1]['reference']
    assert all(r['reference']==ref and r['camera']<.001 for r in records)
    f=still(base/ref)
    assert f.size==(1600,920)
    return align([(f,(0,0,*f.size))]+[sample(root,r) for root,r in zip(roots,records)],width)

def catalog(folder):
    raw=(folder/'Atlas/catalogue.js').read_text().split('=',1)[1]
    model=json.loads(zlib.decompress(base64.b64decode(json.loads(raw))))
    seats=model['eyes']
    beds=model['beds']['eyes']
    assert len(seats)==509 and len(beds)==86 and set(beds)<=set(seats)
    result={}
    for light,shot in [('airfield',''),('cruise','24-01'),('twilight','25-01'),('night','27-01')]:
        for posture,positions in [('sit',seats),('bed',beds)]:
            for k,pose in positions.items():
                sitting=posture=='sit'
                name=light+'-'+posture+'-'+k
                title='Seat '+k+' · Seated view' if sitting else 'Bed '+k+(' · 2.07 m' if seats[k]['cabin']=='First' else ' · 1.98 m')
                row=dict(name=name,k=k,light=light,posture=posture,code=posture+'/'+k+('/'+shot if shot else ''),
                         shot=shot or ('06-02' if seats[k]['deck']=='Main' else '05-02'),label=title)
                if light=='airfield' or (not sitting and light=='night'):
                    row['reference']=pose['photo' if sitting else 'night' if light=='night' else 'day']
                result[name]=row
    return result

def inspect(viewer,root,expected,old=None,trial=False):
    cfg,frames=read(root)
    if old:
        baseline,originals=read(old)
        assert cfg['manifest']==baseline['manifest'] and cfg['engine']==baseline['engine']
        assert all(cfg[k]==baseline[k] for k in ('width','height'))
        if not trial:assert len(originals)==681
    for k,v in identity(viewer).items():assert cfg[k]==v,k
    if not trial:assert frames.keys()==expected.keys()
    stats=defaultdict(list)
    errors={}
    low={}
    for name,r in frames.items():
        fields=expected[name]
        assert all(r.get(k)==v for k,v in fields.items()),(name,r)
        assert r['triangles']>40000 and r['draws']>20 and r['camera']<.001,name
        frame,crop=sample(root,r)
        assert frame.size==(cfg['width'],cfg['height'])
        sensor=align([(frame,crop)],256)[0]
        area=np.array(sensor.convert('L'))
        contrast=round(float(area.std()),3)
        brightness=round(float(area.mean()),3)
        assert contrast>1.0 and 1.<brightness<254.,(name,brightness,contrast)
        stats[(r['light'],r['posture'])].append((name,r['sha256'],contrast,brightness))
        low[name]=sensor
        if old and 'reference' in r:
            ref,previous,current=match(viewer,[old,root],[originals[name],r])
            errors[name]=dict(before=evaluate(ref,previous),after=evaluate(ref,current))
    groups=[]
    sheet=Image.new('RGB',(3*256,156*len(stats)),'#182630')
    pen=ImageDraw.Draw(sheet)
    for j,((light,posture),a) in enumerate(stats.items()):
        assert len({x[1] for x in a})==len(a)
        groups.append(dict(light=light,view=posture,unique=len(a),
            contrast=[min(x[2]for x in a),max(x[2]for x in a)],
            brightness=[min(x[3]for x in a),max(x[3]for x in a)]))
        check=[min(a,key=lambda x:x[2]),min(a,key=lambda x:x[3]),max(a,key=lambda x:x[3])]
        for i,v in enumerate(check):
            name=v[0]
            thumb=ImageOps.contain(low[name],(254,131))
            x=i*256
            y=j*156
            sheet.paste(thumb,(x+(256-thumb.width)//2,y+2))
            pen.text((x+4,y+135),name,font=label(12),fill='white')
    sheet.save(root/'extremes.jpg',quality=93)
    result=dict(engine=cfg['engine'],viewport=[cfg['width'],cfg['height']],positions=len(frames),
       maximum_camera_error=max(x['camera']for x in frames.values()),samples=cfg['samples'],
       routes=dict(Counter(r['access']for r in frames.values())),
       image_hash_table_sha256=hashlib.sha256(json.dumps(sorted((k,r['sha256']) for k,r in frames.items())).encode()).hexdigest(),
       states=groups)
    if errors:
        if not trial:assert len(errors)==681
        (root/'passenger-error.json').write_text(json.dumps(errors,indent=2)+'\n')
        def average(k):
            return {v:round(float(np.mean([d[k][v]for d in errors.values()])),5) for v in ('rgb','ssim','delta','luma')}
        result['matched']=dict(images=len(errors),closer=sum(row['after']['rgb']<row['before']['rgb'] for row in errors.values()),
              before=average('before'),after=average('after'),previous_viewer=baseline['web'])
    print(cfg['engine'],len(frames),result.get('matched',''),flush=True)
    return result

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('run')
    args.add_argument('--viewer',type=Path,default=Path('build/Light lab'))
    args.add_argument('--original')
    args.add_argument('--trial',action='store_true')
    opt=args.parse_args()
    base=qa/opt.run
    report=inspect(opt.viewer,base,catalog(opt.viewer),qa/opt.original if opt.original else None,opt.trial)
    (base/'checks.json').write_text(json.dumps(dict(**identity(opt.viewer),**report),indent=2)+'\n')
