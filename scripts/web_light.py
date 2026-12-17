"""Bundle the flown model's real lighting rigs, not per-camera colour presets.

Run after light_stages.py in Blender and display_agx.py in the project venv.
The original display-encoded maps remain available to older offline galleries.
"""
from pathlib import Path
import math,os,argparse,json,io,zlib,sys,hashlib,base64,shutil
import numpy as np
from PIL import Image
import cv2
root=Path(__file__).resolve().parents[1]
os.chdir(root)
data=Path('build/photometry')
def publish(dst,key,payload):
    text='window.aircraftBlock("'+key+'","'+base64.b64encode(payload).decode('ascii')+'")'
    path=dst/(key+'.js')
    if not path.is_file() or path.stat().st_size!=len(text) or path.read_text()!=text:
        path.write_text(text)
    return dict(bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest())
def dump(v):
    return json.dumps(v,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def seq(v):
    return [round(float(x),8) for x in v]
def harmonic(probe):
    # Lambertian irradiance / pi in Z-up light space. Integrate each pixel
    # according to its solid angle. Use nine real polynomial coefficients.
    h,w=probe.shape[:2]
    j,i=np.mgrid[0:h,0:w]
    lon=(.5-(i+.5)/w)*(2*np.pi)
    col=(j+.5)/h*np.pi
    x=np.cos(lon)*np.sin(col);y=np.sin(lon)*np.sin(col);z=np.cos(col)
    weight=(np.cos(j*np.pi/h)-np.cos((j+1)*np.pi/h))/(2*w)
    T=np.stack([np.ones_like(x),x,y,z,x*y,y*z,z*x,x*x-y*y,3*z*z-1],axis=2)
    T*=np.array([1,2,2,2,3.75,3.75,3.75,.9375,.3125])
    return [seq(x) for x in (weight[:,:,None]*T).reshape(-1,9).T@probe.reshape(-1,3)]
def make_sky(sky,src,dst,cached):
    name='sky-'+sky
    cfg=data/(name+'.json')
    if cached and cfg.exists() and all((dst/(name+k+'.js')).exists() for k in ('-hdr','-sky','-small')):
        return json.loads(cfg.read_text())
    probe=cv2.imread(str(data/src['file']),-1)
    assert np.isfinite(probe).all() and probe.ndim==3 and probe.shape[2]==3
    assert hashlib.sha256((data/src['file']).read_bytes()).hexdigest()==src['sha256']
    h,w=probe.shape[:2]
    result=dict(source=src['sha256'],size=[w,h])
    # Full dynamic range, no clipping or change of colour primaries.
    small=cv2.resize(probe,(1024,512),interpolation=cv2.INTER_AREA)[:,:,::-1].copy()
    result['diffuse']=harmonic(cv2.resize(small,(256,128),interpolation=cv2.INTER_AREA))
    blob=small.astype('<f2').view('u1').reshape(-1,6).T.copy()
    result['hdr']=publish(dst,name+'-hdr',zlib.compress(blob.tobytes(),7))
    # A separate high-resolution log-encoded sky retains the sun glow and
    # much smaller cloud features than an environment reflection pyramid.
    for suffix,width in [('small',2048),('sky',min(w,8192))]:
        buf=probe if width==w else cv2.resize(probe,(width,width//2),interpolation=cv2.INTER_AREA)
        offset,stops=(4096,16) if sky=='night' else (128,11)
        jpeg=np.empty(buf.shape,np.uint8)
        for i in range(0,len(buf),64):
            sample=buf[i:i+64,:,::-1]
            jpeg[i:i+64]=np.clip(.5+np.log2(1+sample*offset)*(255/stops),0,255).astype('u1')
        tmp=io.BytesIO()
        Image.fromarray(jpeg).save(tmp,'JPEG',subsampling=0,optimize=True,quality=95 if width>2048 else 94)
        result[suffix]=publish(dst,name+'-'+suffix,tmp.getvalue())
        result['code']=[offset,stops]
        rec=np.asarray(Image.open(tmp))[::8,::8].astype('f')
        light=np.exp2(rec*(stops/255.))
        ratio=light/(1.+buf[::8,::8,::-1]*offset)
        result[suffix]['rel95']=round(float(np.quantile(np.abs(ratio-1),.95)),6)
    cfg.write_text(json.dumps(result,indent=2))
    print(sky,result['size'],result['sky']['bytes'],'bytes',result['sky']['rel95'],flush=True)
    return result

def profiles(stages,lamps,worlds):
    res={}
    for sid,s in sorted(stages.items()):
        world=worlds[s['world']]
        sky=world['image'].split('.')[0]
        kind='airfield' if sky=='afternoon' and s['stage'] and s['stage'][0][0]=='Cast slab grid' else 'backdrop' if s['stage'] else 'sky' if not 'rgb' in world else 'gallery'
        main=[lamps[k] for k in s['lights'] if lamps[k]['type']=='SUN']
        assert len(main)<=1
        area=[lamps[k] for k in s['lights'] if lamps[k]['type']=='AREA' and (lamps[k]['power']>140 or k.startswith('Baggage transfer light'))]
        detail=[lamps[k] for k in s['lights'] if lamps[k]['type']=='AREA' and (k.startswith(('E1 ','E2 ','E3 ','E4 ','APU doors','Rig •','Radome')))]
        logos=[lamps[k] for k in s['lights'] if k.endswith('Logo flood')]
        def area_data(v):
            return dict(p=seq(v['p']),x=seq(v['x']),y=seq(v['y']),z=seq(v['z']),spread=v['spread'],w=v['size'],h=v['height'],power=v['power'],rgb=seq(v['rgb']))
        info=dict(name=s['name'],sky=sky,energy=world.get('strength',1),kind=kind,
                  rotation=world.get('r',[0,0,0])[2],areas=[area_data(t)for t in area],
                  work=[] if sid in ('48','49') else [area_data(t)for t in detail],flood=logos,
                  # The departure gallery is rendered by flight_render.py.
                  # Its rig.configure() uses AgX Medium High. Only the
                  # moving film and the native .blend use High here.
                  high=sid!='50' and 'Medium' not in s['look'])
        if main:info['sun']=main[0]
        if 'rgb' in world:info['background']=world['rgb']
        if kind=='backdrop':info['floor']=s['stage'][0][1]
        # Area lamps are invisible from the camera but visible to a
        # reflected ray. Preserve the actual disks and rectangles for
        # the silvered surfaces in the passenger and crew washrooms.
        vanities={}
        for name in s['lights']:
            if name.startswith('WC '):room=name.split()[1]
            elif name.startswith('Pilot lavatory light'):room='pilot'
            elif name.startswith('CCRC • vanity'):room='crew'
            else:continue
            t=lamps[name]
            if t['type']!='AREA' or t['power']<=0:continue
            disk=t['shape']=='DISK'
            w,h=t['size'],t['height']
            area_m2=w*h*(math.pi*.25 if disk else 1.)
            angle=min(t['spread'],math.pi)*.5
            edge=1./math.tan(angle)
            flux=t['power']/(math.pi*area_m2*max(.001,1.-angle*edge))
            x=seq(np.array(t['x'])*(w*.5))
            y=seq(np.array(t['y'])*(h*.5))
            colour=seq(np.array(t['rgb'])*flux)
            vanities.setdefault(room,[]).append([*seq(t['p']),int(disk),*x,edge,*y,0,*colour,1])
        if vanities:
            assert max(map(len,vanities.values()))<=5
            info['vanities']=vanities
        if sid in ('46','47'):
            # These additional camera markers are part of the passenger
            # catalogue, separate from the 16 turndown gallery lenses.
            pillows={cam['name'].split(' • Pillow ',1)[1]:round(cam['ev'],6)
                     for cam in s['cameras'].values() if ' • Pillow ' in cam['name']}
            assert len(pillows)==86
            info['pillows']=pillows
        res[sid]=info
    return res

def pressure_shell():
    # Compact radial sections for metering transitions in free-camera mode.
    # Sample the original crowned barrel, including the formed cockpit nose.
    sys.path.insert(0,str(root/'src'))
    from section import point,section
    result=[]
    polar=np.linspace(-np.pi/2,np.pi/2,129)
    for station in range(1,249):
        x=station*.25
        mid=section(x)[3]
        p=np.asarray([point(x,t) for t in polar])
        y,z=p[:,1],p[:,2]-mid
        r=np.interp(polar[::4],np.arctan2(z,y),np.hypot(y,z))
        result.append(np.rint(np.r_[mid,r]*1000).astype(int).tolist())
    return result

def build(dst,cached=True,partial=False):
    dst.mkdir(parents=True,exist_ok=True)
    cfg=json.loads((data/'stages.json').read_text())
    world,stages,lamps=cfg['sky'],cfg['stages'],cfg['lamps']
    desc=profiles(stages,lamps,world)
    skies={v['image'].split('.')[0]:v for v in world.values()}
    sky={k:make_sky(k,v,dst,cached)for k,v in skies.items()}
    files={};index={}
    for key in ('agx','high'):
        blob=(data/(key+'-64.bin')).read_bytes()
        files[key]=publish(dst,'response-'+key,zlib.compress(blob,9))
    # One ambient stream per geometry file. Vertex order is the original
    # meshoptimizer stream order, including all of its primitive groups.
    manifest=json.loads(Path('build/web/manifest.json').read_text())
    counts={k:0 for k in manifest['blocks']}
    for m in manifest['meshes']:
        for tier in ('h','l'):
            if not m.get(tier+'f'):continue
            key,off=m[tier+'f']
            counts[key]+=sum(x[2] for x in m[tier])
    for key,n in counts.items():
        p=Path('build/atlas-ao')/(key+'.bin')
        if not p.exists() and partial:continue
        blob=p.read_bytes()
        assert len(zlib.decompress(blob))==n*2,key
        index[key]=publish(dst,'ao-'+key,blob)
    apron={}
    for p in Path('build/apron-light/Atlas').glob('apron-*.js'):
        dstfile=dst/p.name
        if not dstfile.exists() or dstfile.read_bytes()!=p.read_bytes():shutil.copyfile(p,dstfile)
        apron[p.name]=p.stat().st_size
    if not partial:assert {'apron-'+k+'.js' for k in ('field','stand','light','noise','sun')}<=set(apron)
    aprons=[key for key in ('19','22','48') if all('apron-'+k+'-'+key+'.js' in apron for k in ('light','sun'))]
    trim=data/'diffusers.json'
    extended=json.loads(trim.read_bytes()) if trim.is_file() else {}
    additional={}
    for folder,prefix in [('plinth-light','plinth'),('exterior-bounce','bounce'),('outer-gloss','gloss'),('outer-gloss','panels'),('cabin-light','cabin'),('coatings-light','coating'),('exhibit-light','exhibit'),('service-light','service'),('travel-light','travel')]:
        for p in (Path('build')/folder/'Atlas').glob(prefix+'-*.js'):
            if p.stem.startswith('cabin-strips-') and p.stem.split('strips-',1)[1] in extended:
                p=Path('build/diffusers/Atlas')/p.name
            dstfile=dst/p.name
            if not dstfile.exists() or dstfile.read_bytes()!=p.read_bytes():shutil.copyfile(p,dstfile)
            additional[p.name]=p.stat().st_size
    if not partial:assert {'plinth-02.js','plinth-03.js'}<=set(additional)
    meta={'stages':desc,'sky':sky,'ambient':list(index),'aprons':aprons,'shell':pressure_shell()}
    for fn,key in [('coatings.json','coatings'),('panes.json','panes'),('response.json','standards'),('volumes.json','volumes'),('reflection.json','reflection'),('fittings.json','fittings'),('flight.json','flight'),('luminaires.json','luminaires'),('surface.json','surface'),('hull-gloss.json','gloss'),('panel-light.json','panels'),('studies.json','studies'),('casing.json','casing'),('scatter.json','scatter'),('harness.json','harness'),('travel-light.json','travelLight'),('pavement.json','pavement'),('foils.json','foils'),('drums.json','drums')]:
        if (data/fn).is_file():meta[key]=json.loads((data/fn).read_text())
    for part,profile in extended.items():
        ref=meta['luminaires'][part]
        assert all(profile[k]==ref[k] for k in ('origin','size','source','step','part'))
        meta['luminaires'][part]=profile
    meta['schemas']=1
    files['index']=publish(dst,'radiance',zlib.compress(dump(meta),9))
    report=dict(films=files,skies=sky,ambient_index=index,vertices=sum(n for k,n in counts.items() if k in index),apron=apron,additional=additional)
    print(len(index),'visibility maps',report['vertices'],'vertex pairs',len(desc),'stages')
    (data/'resources.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--dest',default='build/Light lab')
    p.add_argument('--partial',action='store_true')
    p.add_argument('--fresh',action='store_true')
    args=p.parse_args()
    build(Path(args.dest)/'Atlas',not args.fresh,args.partial)
