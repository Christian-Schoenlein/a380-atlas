"""Validate the light fields using only files in an extracted viewer."""
import base64,collections,hashlib,io,json,math,struct,zlib
from pathlib import Path
from PIL import Image

def packet(path):
    name,payload=json.loads('['+path.read_text().split('(',1)[1].rsplit(')',1)[0]+']')
    assert name==path.stem,name
    return base64.b64decode(payload,validate=True)

def verify(atlas,model):
    packed=set()
    total=0
    def load(key,meta=None):
        nonlocal total
        assert key not in packed,key
        b=packet(atlas/(key+'.js'))
        if isinstance(meta,dict):
            assert hashlib.sha256(b).hexdigest()==meta['sha256'],key
            meta=meta['bytes']
        assert len(b)>0 and (meta is None or len(b)==meta),key
        packed.add(key)
        total+=len(b)
        return b
    def inflated(b,length,offset=0):
        raw=zlib.decompress(b[offset:])
        assert len(raw)==length,(length,len(raw))
        return raw
    def raster(b,w=None,h=None):
        with Image.open(io.BytesIO(b)) as img:
            if w:assert (w,h)==img.size
            img.load()
    s=json.loads(zlib.decompress(load('radiance')))
    assert s['schemas']==1 and set(model['scenes'])<=set(s['stages'])=={f'{i:02}' for i in range(1,51)}
    assert len(model['finishes'])==s['standards']['count']==len(s['coatings']['rows'])
    assert s['standards']['width']==80
    for stage in ('46','47'):
        pillow=s['stages'][stage]['pillows']
        assert len(pillow)==86 and pillow.keys()==model['beds']['eyes'].keys()
        assert all(math.isfinite(ev) for ev in pillow.values())
    inflated(base64.b64decode(s['standards']['data']),len(model['finishes'])*80*10)
    for name in ('high','agx'):inflated(load('response-'+name),64**3*3)
    assert set(s['sky'])=={'afternoon','twilight','cruise','night'}
    for key,sky in s['sky'].items():
        name='sky-'+key+'-'
        inflated(load(name+'hdr',sky['hdr']),1024*512*6)
        for size,w in (('small',2048),('sky',min(8192,sky['size'][0]))):
            raster(load(name+size,sky[size]),w,w//2)
    counts=collections.Counter()
    for mesh in model['meshes']:
        for tier in ('h','l'):
            if mesh.get(tier+'f'):counts[mesh[tier+'f'][0]]+=sum(row[2] for row in mesh[tier])
    assert set(s['ambient'])==set(counts)==set(model['blocks'])
    for k,n in counts.items():inflated(load('ao-'+k),2*n)
    for key,links in s['harness']['links'].items():
        n=model['meshes'][int(key[:-1])][key[-1]][0][2]
        data=base64.b64decode(links,validate=True)
        assert len(data)%6==0
        indices=struct.unpack_from('<%dH'%(len(data)//6),data)
        assert sorted(set(indices))==list(indices) and indices[-1]<n
    assert len(base64.b64decode(s['harness']['fibre']))==256**2

    def volume(key,header=48):
        raw=zlib.decompress(load(key))
        w,h,d,tiles=struct.unpack_from('<4f',raw)
        assert all(0<u<=256 and int(u)==u for u in (w,h,d))
        assert len(raw)==header+w*h*d*4,key
        if header==1616:assert tiles==8
        else:assert tiles==struct.unpack_from('<f',raw,40)[0]
    for k in ('02','03'):raster(load('plinth-'+k))
    assert set(s['aprons'])=={'19','22','48'}
    for k in ['stand','noise','light','sun']+[j+'-'+a for j in ('light','sun')for a in s['aprons']]:
        raster(load('apron-'+k))
    for k,row in s.get('pavement',{}).items():
        n,a,h=row['side'],row['azimuths'],row.get('levels',4)
        assert 32<=n<=1024 and 4<=a<=64 and h in (4,5) and row['angles']==a*(h-1)+1
        data=load('apron-gloss'+('' if k=='01' else '-'+k),row)
        raw=inflated(data,8+80*5*2*8+a*h*9*8+n*n*12)
        assert struct.unpack_from('<2I',raw)==(n,a)
    field=zlib.decompress(load('apron-field'))
    assert all(n>0 for n in struct.unpack_from('<3I',field))
    assert set(s['gloss'])==set(s['panels'])=={'01','19','22','24','25','27'}
    for k,r in s['gloss'].items():
        volume('bounce-'+k,128)
        b=load('gloss-'+k,r)
        *_,w,h,side,across=struct.unpack_from('<12f',b)
        assert w==1024 and 1<h<=256 and 4<=side<=64
        inflated(b,w*w*h*4,48)
        b=load('panels-'+k,s['panels'][k])
        _,x,y,z,table,n=struct.unpack_from('<6I',b)
        assert table==x*y+y*z+z*x and 0<n<8388608 and n==s['panels'][k]['count']
        inflated(b,2*table+7*n,32)
    volume('service-48',1616)
    for k in list(range(3,19))+[20,21,23,26,37,38,39,40,41,44,45,'39-open','44-up']:
        volume('exhibit-'+str(k).zfill(2))
    for name in ('foil','drum'):
        row=s.get(name+'s')
        if not row:continue
        assert len(row['rows'])==21
        dim=row['width']*row['tiles']
        assert 32<=dim<=256 and 0<row['depth']<=256
        count=0
        for profile,taper,field in sorted(row['rows'].values(),key=lambda entry:entry[2][0]):
            assert len(profile)==len(taper)==len(field)==4 and count==field[0]
            count+=(2 if name=='foil' else 1)*field[1]*row['span']
        assert count*row['chord']<=row['depth']*row['tiles']**2
        inflated(load('exhibit-'+name+'-37',row),dim*dim*row['depth']*3)
    for k,row in s['studies'].items():
        x,y,z=row['grid']
        c=x*y+y*z+z*x
        width=row.get('countBytes',1)
        assert width in (1,2)
        size=2*width*c+(18+2*row['sources'])*row['n']
        b=inflated(load('exhibit-detail-'+k,row),size)
        assert sum(memoryview(b)[:2*width*c].cast('H' if width==2 else 'B'))==row['n']

        assert c+((18+2*row['sources']+7)//8)*row['n']<=4096**2,k

    glazing=s['panes']
    panes=glazing['panes']
    assert len(panes)==len({(p[0],p[1],p[6]) for p in panes})==202
    assert collections.Counter((p[6],p[1]>7) for p in panes)=={(k,u):46 if u else 55 for k in (-1,1) for u in (False,True)}
    assert all(len(p)==7 and all(map(math.isfinite,p)) for p in panes)
    assert set(glazing['fields'])=={k+suffix for k in ('01','02','24','25','27','46','47') for suffix in ('','-small')}
    for k,row in glazing['fields'].items():
        w=row['nx']*row['side']*row['cols']
        h=row['nz']*row['side']*math.ceil(len(panes)/row['cols'])
        assert (w,h)==(row['w'],row['h']) and max(w,h)<=4096
        raster(load('cabin-pane-'+k,row),w,h)

    for k,row in s.get('scatter',{}).items():
        n=row['n']
        end=row['length']
        top=math.prod(row['shape'])
        count=end-7*n
        assert top<count and (count-top)%64==0 and end<=4096**2
        data=memoryview(inflated(load('exhibit-scatter-'+k,row),4*end)).cast('I')
        assert sorted(v for v in data[:top] if v)==list(range(top,count,64))
        assert sorted(v for v in data[top:count] if v)==list(range(count,end,7))

    for k,row in s.get('casing',{}).items():
        study=s['studies'][k]
        x,y,z=study['grid']
        n,count=row['n'],row['count']
        assert row['columns']==x*y+y*z+z*x and study['n']==n
        assert row['bank']==3 and row['strata']>=1 and 0<count<n
        decoded=inflated(load('exhibit-sky-'+k,row),4*(n+count)+3*1024**2)
        assert decoded.count(2,0,n)==count and max(memoryview(decoded)[:n])<=2
        assert max(memoryview(decoded)[4*n:4*(n+count)].cast('I'))<2**30

    row=s['travelLight']
    x,y,z=row['grid']
    n,frames=row['n'],row['frames']
    assert 1<row['reference']<model['travel']['frames']
    assert frames==sorted(set(frames)) and frames[0]==1 and frames[-1]==model['travel']['frames']
    c=x*y+y*z+z*x
    width=row['countBytes']
    assert width in (1,2) and c+(1+(len(frames)+1)//2)*n<=4096**2
    table=2*width*c
    data=inflated(load('travel-light',row),table+(6+4*len(frames))*n)
    assert sum(memoryview(data)[:table].cast('H' if width==2 else 'B'))==n
    assert max(a|(b<<8) for a,b in zip(data[table+4*n:table+5*n],data[table+5*n:table+6*n]))<=len(model['travel']['tracks'])

    arrangements={'upright':{'01','24','25','27'},'bed':{'46','47','bed24','bed25'},'portal':{'19'}}
    assert set(s['surface'])==set(arrangements)
    assert set(s['volumes'])==set(s['reflection'])==set(s['fittings'])==set.union(*arrangements.values())
    washrooms=set(s['stages']['01']['vanities'])
    assert len(washrooms)==19 and {'crew','pilot'}<=washrooms
    for stage in s['stages'].values():
        for room,lights in stage.get('vanities',{}).items():
            assert room in washrooms and 1<=len(lights)<=5
            assert all(len(v)==16 and v[3] in (0,1) and v[-1]==1 and all(map(math.isfinite,v)) for v in lights)
    for k,row in s['volumes'].items():
        inflated(load('cabin-'+k,row),math.prod(row['size'])*12)
        r=s['reflection'][k]
        b=load('cabin-reflect-'+k,r)
        length=struct.unpack_from('<I',b)[0]
        inflated(b[4:4+length],4*(r['n']+math.prod(r['shape']))+58*58*r['n'])
        raster(b[4+length:],r['w'],r['h'])
        q=s['fittings'][k]
        assert q['n']==38 and set(q['rooms'])==washrooms and len(q['rooms'])==19
        assert q['w']==r['w'] and q['h']==228 and q['tiles']==r['tiles']==23
        rows=math.prod(r['shape'])/r['w']
        assert q['h']+r['h']+1+math.ceil(rows)+math.ceil(rows/4)<=4096
        b=load('cabin-fittings-'+k,q)
        length=struct.unpack_from('<I',b)[0]
        inflated(b[4:4+length],(4+58*58)*q['n'])
        raster(b[4+length:],q['w'],q['h'])
    for k,row in s['luminaires'].items():
        x,y,z=row['size']
        emitters=row.get('diffusers',0)
        assert 0<=emitters<=1023 and 8+math.ceil(emitters/32)<=y
        size=4*x*y
        raw=inflated(load('cabin-strips-'+k,row),size*(z*(4 if emitters else 2)+1))
        if emitters:
            high=memoryview(raw)[2*size*z+3:3*size*z:4]
            assert 0<max(high)<64 and any(raw[3*size*z:4*size*z])
    row=s['flight']
    inflated(load('cabin-lamps',row),row['size']**2*81*2)
    sites={}
    for bank,skies in arrangements.items():
        rec=s['surface'][bank]
        assert set(rec['lights'])==skies
        cols=rec['geometry']['cols']
        sectors=[k for k in rec if k.isdigit()]
        sites[bank]=0
        for sector in sectors:
            row=rec[sector]
            n=row['count']
            assert n and set(row)==skies|{'geom','max','count'}
            def asset(suffix,key):
                return load('cabin-detail-'+suffix+'-'+sector,row[key])
            raw=inflated(asset(bank,'geom'),2*cols+5*n)
            lengths=raw[:2*cols]
            assert sum(lengths)==n and max(lengths)==row['max']
            for sky in skies:inflated(asset(sky,sky),7*n)
            sites[bank]+=n
        assert sites[bank]>0
    stats=dict(bytes=total,streams=len(packed),skies=len(s['sky']),stages=len(s['stages']),
        vertices=sum(counts.values()),gear_sites=s['travelLight']['n'],gear_frames=s['travelLight']['frames'],
        passenger_panes=len(panes),window_fields=len(glazing['fields']),
        fallback_points={k:v['n'] for k,v in s.get('scatter',{}).items()},
        directional_points={k:v['n'] for k,v in s.get('casing',{}).items()},
        study_points={k:v['n'] for k,v in s['studies'].items()},
        sampler_records_including_seams=sites,washrooms=len(washrooms),
        fitting_probes=sum(r['n'] for r in s['fittings'].values()),
        reflection_probes=sum(r['n'] for label in ('reflection','fittings') for r in s[label].values()))
    return packed,stats

if __name__=='__main__':
    import sys
    d=Path(sys.argv[1])/'Atlas'
    model=json.loads(zlib.decompress(base64.b64decode(json.loads((d/'catalogue.js').read_text().split('=',1)[1]))))
    print(json.dumps(verify(d,model)[1],indent=2))
