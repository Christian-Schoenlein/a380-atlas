"""Verify the extracted offline viewer against its own catalogue, without a network."""
from pathlib import Path
import base64,zlib,json,sys,hashlib,struct,zipfile,os,subprocess
from collections import Counter
from PIL import Image,ImageStat

def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def data(p):
    t=p.read_text()
    return json.loads(t.split('=',1)[1])
def blob(file):
    s=file.read_text()
    a,b=json.loads('['+s[s.index('(')+1:s.rindex(')')]+']')
    return a,base64.b64decode(b,validate=True)
def core(d):
    atlas=d/'Atlas'
    m=json.loads(zlib.decompress(base64.b64decode(data(atlas/'catalogue.js'),validate=True)))
    pics=data(atlas/'photos.js');spheres=data(atlas/'panoramas.js')
    plate=data(atlas/'Cutaway/map.js')
    assert all((d/k).is_file()for k in ('Explore A380.html','Inside A380.html'))
    streams=set(m['blocks'])|{'art-'+str(i)+s for i,t in enumerate(m['textures'])for s in (['','-s']if t.get('small')else [''])}
    streams|={'pano-'+k for k in spheres}|{'airfield','cruise','twilight','night','night-axis','night-light'}
    radiance=set()
    lighting=None
    if (atlas/'radiance.js').exists():
        from verify_light import verify
        radiance,lighting=verify(atlas,m)
    assert {p.stem for p in atlas.glob('*.js')}==streams|radiance|{'photos','panoramas','catalogue'}
    expected={f'{name}-{camera["frame"]:02d}'for name,scene in m['scenes'].items()for camera in scene['cameras']}
    assert expected==set(pics) and len(expected)==485
    assert len(m['eyes'])==509 and len(m['beds']['eyes'])==86
    assert set(m['beds']['eyes'])<=set(m['eyes'])
    keys=Counter()
    for x in m['items']:
        p=x.get('props',{})
        if 'seat_id'in p:keys[p['seat_id']]+=1
    assert set(keys)==set(m['eyes'])
    optics=d/'Checks/Seat cameras.json'
    if optics.exists():
        poses=json.loads(optics.read_text())
        assert (poses['seats'],poses['camera_objects'],poses['bindings'])==(509,509,2036)
        assert poses['max_position_error_mm']<.01 and poses['max_direction_error']<.00001
        assert poses['max_lens_error_mm']<.0001
        for code,seat in poses['views'].items():
            ref=m['eyes'][code]
            for k in ('eye','direction'):
                assert len(seat[k])==len(ref[k])==3
                assert max(abs(u-v)for u,v in zip(seat[k],ref[k]))<1e-5
            assert seat['lens']==ref['lens'] and seat['cabin']==ref['cabin'] and seat['deck']==ref['deck']
    files=set()
    for k,item in pics.items():
        assert k==Path(item['file']).name[:5]
        for field in ('file','print','shell'):
            if field in item:files.add(item[field])
    for shot in m['eyes'].values():files.add(shot['photo'])
    for shot in m['beds']['eyes'].values():files.update((shot['day'],shot['night']))
    counts=Counter()
    def photo(p,expected=None):
        with Image.open(p)as im:
            if expected:assert im.size==expected,(p,im.size)
            im.load()
            im.thumbnail((64,40))
            st=ImageStat.Stat(im.convert('RGB'))
            assert max(st.stddev)>1.3,(p,st.stddev)
        counts[p.relative_to(d).parts[0]]+=1
    assert {p.relative_to(d).as_posix() for folder in ('Gallery','4K','Sightlines','Rest','Atlas/Outside')
        for p in (d/folder).rglob('*')if p.suffix.lower() in ('.jpg','.png')}==files
    for name in sorted(files):
        dims={'Gallery':(1920,1104),'4K':(3840,2208),'Sightlines':(1600,920),'Rest':(1600,920),'Atlas':(1920,1104)}
        photo(d/name,dims[name.split('/')[0]])
    assert counts=={'Gallery':485,'4K':110,'Sightlines':509,'Rest':172,'Atlas':11},counts
    hashes={digest(p) for p in (d/'Panoramas').glob('*.jpg')}
    other=set()
    for stem in sorted(streams):
        tag,b=blob(atlas/(stem+'.js'))
        assert tag==stem and len(b)>0
        if tag.startswith('pano-'):other.add(hashlib.sha256(b).hexdigest())
    assert len(hashes)==16 and other==hashes
    for p in (d/'Panoramas').glob('*.jpg'):photo(p,(6144,3072))
    cut=atlas/'Cutaway'
    assert len(plate['markers'])==40 and plate['width']==24000 and plate['height']==13800
    assert {p.stem for p in cut.glob('*.jpg')}==set(plate['image'])
    assert {p.stem for p in cut.glob('H*.js')}=={'H'+k for k in plate['pick']}
    for k in plate['image']:
        with Image.open(cut/(k+'.jpg'))as f:f.load()
    for k in plate['pick']:
        tag,b=blob(cut/('H'+k+'.js'))
        assert k==tag and len(zlib.decompress(b))>0
    count=dict(photographs=dict(counts),landmarks=len(plate['markers']),image_tiles=len(plate['image']),
               selection_tiles=len(plate['pick']),selectable=plate['visible'],mesh_streams=len(m['blocks']),
               textures=len(m['textures']),panoramas=len(spheres),seats=len(keys),pillow_views=len(m['beds']['eyes']))
    if lighting:count['lighting']=lighting
    print(count,flush=True)
    return count

def media(d):
    checks=d/'Checks'
    def read(name):return json.loads((checks/(name+'.json')).read_bytes())
    pocket=read('Pocket')
    assert (pocket['assemblies'],pocket['refined_groups'],pocket['seats'],pocket['photos'],pocket['cutaways'])==(60,24,509,36,11)
    assert pocket['sha256']==digest(d/'A380 Pocket.html')
    assert pocket['bytes']==(d/'A380 Pocket.html').stat().st_size
    if (d/'Portable/Orbit.html').is_file():
        orbit=read('Orbit')
        assert (orbit['photos'],orbit['assemblies'],orbit['refined_groups'],orbit['seats'])==(12,60,24,509)
        assert orbit['sha256']==digest(d/'Portable/Orbit.html')
        assert orbit['bytes']==(d/'Portable/Orbit.html').stat().st_size
    films={}
    for title,frames in [('Assembly',384),('In motion',1320),('Departure',576),('Cabin walk',2301)]:
        check=read(title+' film' if title=='Departure'else title)
        file=d/('A380 - '+title+'.mp4')
        assert file.name==Path(check['file']).name
        assert check['decoded']==frames and check['image_checks']>=20 and check['maximum_image_mae'][0]<5.5
        info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries',
          'stream=codec_name,width,height,nb_frames,duration,r_frame_rate,pix_fmt:chapter=start_time,end_time:chapter_tags=title','-of','json',file]))
        assert info['streams']==[check['stream']] and info.get('chapters',[])==check['chapters']
        assert frames==int(check['stream']['nb_frames'])
        films[title]=dict(sha256=digest(file),frames=frames,chapters=len(check['chapters']),comparisons=check['image_checks'])
    quality=read('Reproduction')
    assert quality['delivered_sha256']==digest(d/'A380.blend')
    assert quality['equal_records']['meshes']==4909 and quality['equal_records']['scenes']==50
    assert quality['source_stamp']==read('Source build')['sha256']
    assert read('Section camera')['source']=='//A380.blend'and (d/'A380 Sections.blend').stat().st_size>100000
    assert read('Section edges')['vectors']==5900948 and read('Section edges')['peak_error_mm']<.0071
    print('Checked 4 films, independent rebuild, camera and pocket edition',flush=True)
    return dict(pocket_sha256=pocket['sha256'],films=films,native_sha256=quality['delivered_sha256'],
                section_camera_sha256=digest(d/'A380 Sections.blend'))

def light_evidence(d,provenance):
    checks=d/'Checks'
    def read(name):return json.loads((checks/(name+'.json')).read_bytes())
    catalogue=provenance['catalogue_sha256']
    web=provenance['viewer_sha256']
    assert catalogue==digest(d/'Atlas/catalogue.js')
    offline=read('Offline viewpoints')
    assert offline['file_sha256']==web and offline['catalogue_sha256']==catalogue
    assert offline['lighting_sha256']==provenance['lighting_sha256']
    assert set(offline['browsers'])=={'Chromium','WebKit'}
    assert sum(t['positions'] for t in offline['browsers'].values())==offline['total_views']==4760
    for engine,t in offline['browsers'].items():
        assert t['web']==web and t['manifest']==catalogue and t['positions']==2380
        assert t['light']==offline['lighting_sha256'] and t['engine']==engine
        assert sum(r['unique'] for r in t['states'])==2380
    data=read('Lighting/Catalogue')
    for pictures,key,n in [(data,'catalogue',485),(read('Lighting/Passengers'),'passengers',681)]:
        summary=provenance[key]
        assert summary['images']==len(pictures)==n
        assert summary['closer']==sum(row['after']['rgb']<row['before']['rgb'] for row in pictures.values())
        for column in ('before','after'):
            for metric,mean in summary[column].items():
                assert abs(sum(v[column][metric] for v in pictures.values())/n-mean)<.000001
    for browser,prefix in [('Chromium',''),('WebKit','Mobile ')]:
        alignment=read('Camera views/'+prefix+'WebGL alignment')
        assert alignment['views'].keys()==data.keys() and alignment['engine']==browser
        assert alignment['bundle']==web and alignment['catalogue']==catalogue
        assert max(alignment[k] for k in ('mm','forward','up','right'))<.02
    launches=read('Lighting/Fresh launches')
    assert all(t['web']==web for t in launches)
    assert {t['engine'] for t in launches}=={'chromium','webkit'}
    assert any(t['interrupt'] for t in launches)
    for name in ('Aircraft','Interior','Mechanisms','Passenger views','Row 76 lighting','Every seat'):
        with Image.open(checks/'Lighting'/(name+'.jpg'))as image:
            image.load()
    print('Checked 485 saved cameras, 681 matched passenger views and both offline browser runs',flush=True)


def documents(d):
    from drawing_check import checks
    from pypdf import PdfReader
    report=checks(d/'A380 Drawings.html')
    assert report==json.loads((d/'Checks/Drawings.json').read_text())
    refs={}
    for name,pages,dims in [('A380 Atlas',4,(594,420)),('A380 Cutaway',1,(1189,841))]:
        file=d/'pdf'/(name+'.pdf')
        reader=PdfReader(file)
        assert len(reader.pages)==pages
        for p in reader.pages:
            measured=[float(x)*25.4/72 for x in (p.mediabox.width,p.mediabox.height)]
            assert all(abs(n-w)<.1 for n,w in zip(measured,dims)),(file,measured)
        refs[name]=dict(sha256=digest(file),pages=pages)
    with (d/'A380 - Cutaway.png').open('rb') as stream:
        assert stream.read(8)==b'\x89PNG\r\n\x1a\n'
        assert struct.unpack('>I4sII',stream.read(16))==(13,b'IHDR',24000,13800)
    with zipfile.ZipFile(d/'A380 Sources.zip')as bundle:
        assert bundle.testzip()is None
        assert all('A380 Sources/'+v in bundle.namelist()for v in (
            'README.md','SOURCES.md','assets/station_stops.json','viewer/section-export.js',
            'scripts/blender','scripts/drawing_check.py','scripts/rebuild.py','src/formation.py'))
        assert bundle.read('A380 Sources/SOURCES.md')==(d/'Sources.md').read_bytes()
        assert bundle.read('A380 Sources/docs/Studio.txt')==(d/'Read me.txt').read_bytes()
        assert bundle.read('A380 Sources/inspector/A380_Inspector.py')==(d/'Tools/A380_Inspector.py').read_bytes()
        assert bundle.read('A380 Sources/inspector/Open A380.command')==(d/'Open A380.command').read_bytes()
        revision=bundle.comment.decode('ascii')
        rep=json.loads((d/'Checks/Reproduction.json').read_text())
        light=d/'Checks/Light edition.json'
        if light.exists():
            provenance=json.loads(light.read_text())
            assert provenance['source_snapshot']==revision
            assert provenance['native_source_snapshot']==rep['source_snapshot']
            assert provenance['viewer_sha256']==digest(d/'Explore A380.html')
            assert provenance['lighting_sha256']==digest(d/'Atlas/radiance.js')
            assert provenance['native_sha256']==digest(d/'A380.blend')==rep['delivered_sha256']
            assert 'A380 Sources/scripts/rt/trace.cpp' in bundle.namelist()
            light_evidence(d,provenance)
        else:assert rep['source_snapshot']==revision
        if 'seat_camera_bindings' in rep['equal_records']:
            assert rep['equal_records']['seat_camera_bindings']==2036
            assert (d/'Checks/Seat cameras.json').exists()
    return dict(drawings_sha256=report['sha256'],calibrated_sections=report['positions'],pages=refs,
                cutaway_sha256=digest(d/'A380 - Cutaway.png'),source_revision=revision)

def model(d):
    checks=d/'Checks'
    aircraft=json.loads((checks/'Aircraft.json').read_text())
    scenes=json.loads((checks/'Scenes.json').read_text())
    assert len(scenes)==50 and [int(t['scene'][:2]) for t in scenes]==list(range(1,51))
    assert aircraft['triangles']==50214903 and aircraft['gear_tyres']==22 and sum(aircraft['seats'].values())==509
    assert not (d/'A380.blend').is_symlink() and (d/'A380.blend').stat().st_size>850000000
    glbs=['A380.glb','A380 Atlas.glb','Portable/Departure.glb','Portable/Landing gear.glb','Portable/Trent 970.glb']
    stats={}
    for name in glbs:
        f=d/name
        with f.open('rb')as stream:
            magic,version,size,length,kind=struct.unpack('<4sIIII',stream.read(20))
            assert magic==b'glTF'and version==2 and size==f.stat().st_size and kind==0x4e4f534a
            meta=json.loads(stream.read(length))
        n=sum('seat_id'in q.get('extras',{})for q in meta['nodes'])
        shots=len(meta.get('cameras',[]))
        clips=len(meta.get('animations',[]))
        stats[name]=dict(bytes=size,nodes=len(meta['nodes']),meshes=len(meta['meshes']),seats=n,cameras=shots,clips=clips)
        assert clips>=1
        if name in glbs[:3]:assert n==509,(name,n)
        report=json.loads((checks/'glTF'/(f.name+'.report.json')).read_text())
        assert report['issues']['numErrors']==report['issues']['numWarnings']==0
    seatmap=json.loads((checks/'Seat map.json').read_text())
    assert seatmap['travel_classes']==aircraft['seats'] and seatmap['decks']=={'Main':388,'Upper':121}
    assert (seatmap['seat_symbols'],seatmap['assigned_from_labels'],seatmap['rows'])==(509,506,63)
    assert seatmap['inferred_seat_ids']==['99D','99E','99G']
    assert set(seatmap['matched_exports'])==set(glbs[:3])
    for name,row in seatmap['matched_exports'].items():
        assert stats[name]['seats']==row['seat_tags']==row['classes_checked']==row['decks_checked']==509
        assert row['transverse_orders_checked']==63
    assert stats['A380.glb']['clips']==19 and stats['Portable/Departure.glb']['cameras']==14
    for f in (d/'Quick Look').glob('*.usdz'):
        with zipfile.ZipFile(f)as z:
            assert z.testzip()is None and all(t.compress_type==zipfile.ZIP_STORED for t in z.infolist())
            assert z.namelist()[0].endswith('.usdc')
    assert len(list((d/'Quick Look').glob('*.usdz')))==3
    return dict(models=stats,scenes=len(scenes),aircraft=aircraft,**media(d),**documents(d))
if __name__=='__main__':
    root=Path(sys.argv[1] if len(sys.argv)>1 else 'output').resolve()
    stats=core(root)
    if (root/'A380.blend').exists():stats.update(model(root))
    if os.getenv('DELIVERY_REPORT'):
        Path(os.getenv('DELIVERY_REPORT')).write_text(json.dumps(stats,indent=2,ensure_ascii=False)+'\n')
    print('Local files agree with the viewer index.',flush=True)
