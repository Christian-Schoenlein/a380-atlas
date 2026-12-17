"""Make the offline media, without remote requests or a local server.
--draft uses existing Blender proofs for any views being re-rendered.
"""
from pathlib import Path
import base64,zlib,json,sys,os,io
from PIL import Image,ImageOps
root=Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root/'src'))
from seatview import eye
draft='--draft' in sys.argv
bundled=Path('output')
dest=Path('build/preview') if draft else bundled
media=dest/'Atlas'
data=Path('build/web')
for d in [dest,media,dest/'Gallery',dest/'Panoramas']:d.mkdir(exist_ok=True,parents=True)
js=json.loads((data/'manifest.json').read_text())
def b64(buf):return base64.b64encode(buf).decode()
def dump(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
def save(label,buf):
    (media/(label+'.js')).write_text('window.aircraftBlock("'+label+'","'+b64(buf)+'")')
def tile(im,width):
    im=ImageOps.fit(im.convert('RGB'),(width,round(width*.575)),method=Image.Resampling.LANCZOS)
    out=io.BytesIO();im.save(out,format='WEBP',method=4,quality=83)
    return 'data:image/webp;base64,'+b64(out.getvalue())

def prepare_geometry():
    eyes={}
    for i in js['scenes']['01']['items']:
        obj=js['items'][i];props=obj.get('props',{})
        if 'seat_id' not in props:continue
        mat=obj['matrix']
        ident=props['seat_id']
        eyes[ident]=eye(ident,props['travel_class'],[mat[k::4] for k in range(4)])
    assert len(eyes)==509
    js['eyes']=eyes
    gauges=Path('output/Checks/Dimensions.json')
    if gauges.exists():js['dimensions']=json.loads(gauges.read_text())
    motionpath=Path('build/walk_path.json')
    if motionpath.exists():
        js['walk']=json.loads(Path('build/walk.json').read_text())
        js['walk']['route']=json.loads(motionpath.read_text())
    for ident,shot in eyes.items():
        name=Path('Sightlines')/(ident+'.jpg')
        path=bundled/name
        # The small draft is allowed to expose only completed seats.
        if not path.is_file() and draft:continue
        with Image.open(path) as f:
            assert f.size==(1600,920),ident
        if draft:
            import shutil
            (dest/'Sightlines').mkdir(exist_ok=True)
            if not (dest/name).is_file() or (dest/name).stat().st_mtime<path.stat().st_mtime:
                shutil.copy2(path,dest/name)
        shot['photo']=name.as_posix()
    print(sum('photo' in e for e in eyes.values()),'individual sightlines')
    if 'beds' in js:
        for ident,shot in js['beds']['eyes'].items():
            for kind in ('day','night'):
                name=Path('Rest')/kind/(ident+'.jpg')
                path=bundled/name
                if draft and not path.is_file():continue
                with Image.open(path) as f:
                    assert f.size==(1600,920),(kind,ident)
                if draft:
                    import shutil
                    (dest/name).parent.mkdir(exist_ok=True,parents=True)
                    if not (dest/name).is_file() or (dest/name).stat().st_mtime<path.stat().st_mtime:
                        shutil.copy2(path,dest/name)
                shot[kind]=name.as_posix()
        print(sum('day' in e and 'night' in e for e in js['beds']['eyes'].values()),'pairs of pillow views')
    sky=Path('build/airfield.jpg')
    if sky.is_file():
        save('airfield',sky.read_bytes())
        js['horizon']=True
    elif not draft:raise FileNotFoundError(sky)
    if 'night' in js:
        for field in ('night-axis','night-light'):
            save(field,(Path('build')/(field+'.webp')).read_bytes())
    if 'flight' in js:
        for name in set(js['flight']['skies'].values()):
            save(name,(Path('build')/(name+'.jpg')).read_bytes())
    if 'motion' in js:
        # The filmstrip uses one actual Cycles still per camera segment.
        frames=(1,69,117,131,185,235,264,307,336,380,417,444,474,501,570,584,638,662,686,733,781,841,873,970,1024,1068,1116,1212,1303)
        if 'complete' in js['motion']:
            frames+=(1383,1424,1458,1521,1564,1609,1647,1677,1712,1726)
        assert len(frames)==len(js['motion']['shots'])
        for shot,frame in zip(js['motion']['shots'],frames):
            pic=Path('build/reel')/f'{frame:04d}.png'
            if frame>1320:
                pic=Path('build/rig-cards')/f'49-{frame}.png'
                if not pic.is_file() and draft:
                    pic=Path(os.getenv('RIG_PROOF','qa/full-rig-c'))/f'49-{frame}.png'
            if not pic.is_file() and draft:
                previous=list(Path('qa/cowl1').glob('*.png'))+list(Path('qa/moving').glob('*.png'))
                if not previous:continue
                pic=min(previous,key=lambda f:abs(int(f.stem)-frame))
            if not pic.is_file():pic=Path('build/motion-cards')/f'{frame:04d}.png'
            with Image.open(pic) as f:shot['thumb']=tile(f,242)
    for key in js['blocks']:
        save(key,(data/(key+'.bin')).read_bytes())
    for i,info in enumerate(js['textures']):
        for suffix in (['','-s'] if info.get('small') else ['']):
            name=f'art-{i}'+suffix
            save(name,(data/(name+'.webp')).read_bytes())
    (media/'catalogue.js').write_text('window.aircraftManifest="'+b64(zlib.compress(dump(js).encode(),7))+'"')

def prepare_photos():
    # Keep path lookup independent of the order of object keys in JavaScript.
    index={};missing=[];count=0
    proofs=sorted(Path('qa').glob('*/[0-9][0-9] *.png'),key=lambda p:p.stat().st_mtime)
    trials={p.name:p for p in proofs}
    for sec,scene in js['scenes'].items():
        for shot in scene['cameras']:
            name=shot['name'];id=f"{sec}-{shot['frame']:02d}"
            filename=id+'  '+name+'.jpg'
            result=dest/'Gallery'/filename
            canonical=bundled/'Gallery'/filename
            image=canonical if canonical.exists() else None
            raw=sec+' '+name+'.png';printpath=bundled/'4K'/raw
            if draft:
                if image is None:
                    image=printpath if printpath.exists() else trials.get(raw)
                if image is None and sec=='27':
                    for proof in sorted(Path('qa').glob('night*/'+f'{shot["frame"]:02}.png')):
                        image=proof
                if image is None and 37<=int(sec)<=40:
                    for proof in sorted(Path('qa').glob('rotor*/'+f'{int(sec):02}-{shot["native"]:02}.png')):
                        image=proof
                if image is None and int(sec) in (41,42):
                    for proof in sorted(Path('qa').glob('anatomy*/'+f'{int(sec):02}-{shot["frame"]:02}.png')):
                        image=proof
                if image is None and sec in ('46','47'):
                    for proof in sorted(Path('qa').glob('sleep-*/'+f'{int(sec):02}-{shot["frame"]:02}.png')):
                        image=proof
                if image is None and sec=='50':
                    name_id=f'50-{shot["native"]:02}.png'
                    folder=os.environ.get('FLY_PROOF')
                    proofs=([Path(folder)/name_id] if folder else
                            sorted(Path('qa').glob('climb-*/'+name_id),key=lambda path:path.stat().st_mtime))
                    if proofs and proofs[-1].is_file():image=proofs[-1]
                if image is None and sec=='48':
                    name_id=f'48-{shot["native"]:02}.png'
                    folder=os.environ.get('SHOP_PROOF')
                    proofs=([Path(folder)/name_id] if folder else
                            sorted(Path('qa').glob('shop-*/'+name_id),key=lambda path:path.stat().st_mtime))
                    if proofs and proofs[-1].is_file():image=proofs[-1]
                if image is None and sec=='45':
                    for proof in sorted(Path('qa').glob('explode-*/'+f'45-{shot["native"]:02}.png')):
                        image=proof
                if image is None and int(sec) in (43,44):
                    for proof in sorted(Path('qa').glob('travel*/'+f'{int(sec):02}-{shot["native"]:02}.png')):
                        image=proof
                if image is None and 24<=int(sec)<27:
                    for proof in sorted(Path('qa').glob('fly*/'+f'{int(sec)-23:02}-{shot["frame"]:02}.png')):
                        image=proof
                if image is None and result.is_file():image=result
                if image is None:
                    missing.append(raw)
                    continue
                if not result.exists() or result.stat().st_mtime<image.stat().st_mtime:
                    with Image.open(image) as f:
                        f.thumbnail((1920,1104),Image.Resampling.LANCZOS)
                        f.convert('RGB').save(result,quality=91)
            assert result.is_file(),result
            with Image.open(result) as f:
                if not draft:assert f.size==(1920,1104)
                info=dict(file='Gallery/'+filename,thumb=tile(f,242))
            if sec=='41':
                closed=Path('build/reveal')/(id[-2:]+'.png')
                shell=dest/'Atlas/Outside'/(id+'.jpg')
                if closed.is_file():
                    shell.parent.mkdir(exist_ok=True,parents=True)
                    if not shell.is_file() or closed.stat().st_mtime>shell.stat().st_mtime:
                        with Image.open(closed) as cover:
                            assert cover.size==(3840,2208)
                            cover=cover.convert('RGB').resize((1920,1104),Image.Resampling.LANCZOS)
                            cover.save(shell,quality=95,subsampling=0,optimize=True)
                    info['shell']=shell.relative_to(dest).as_posix()
                elif not draft:raise FileNotFoundError(closed)
            if printpath.is_file() and not draft:info['print']='4K/'+raw
            index[id]=info;count+=1
    print(count,'ready, missing',missing)
    if not draft:assert count==sum(len(v['cameras']) for v in js['scenes'].values())
    (media/'photos.js').write_text('window.aircraftPhotos='+dump(index))
    return index

def prepare_spheres():
    entries=[]
    options=['Flight deck','Entrance','Stairs','Welcome','Saloon','First washroom','Business aisle','Aft stair','Premium aisle','Main panorama','Seat 71A','Carts','Crew rest','LD3','Trent 970','Wing gear']
    for name in options:
        src=Path('build/panoramas')/(name+'.png')
        if not src.is_file() and draft:src=Path('qa/panotest2')/src.name
        if not src.is_file():
            if not draft:raise FileNotFoundError(src)
            continue
        file=dest/'Panoramas'/(name+'.jpg')
        cam=next(c for c in js['scenes']['01']['cameras'] if c['name']==name)
        id=f"01-{cam['frame']:02d}"
        if not file.exists() or file.stat().st_mtime<src.stat().st_mtime:
            with Image.open(src) as f:
                assert f.width==f.height*2
                if not draft:assert f.width>=5760
                # XMP enables spherical recognition in viewers that read GPano.
                w,h=f.size
                xmp=(f'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                     f'<rdf:Description xmlns:GPano="http://ns.google.com/photos/1.0/panorama/" '
                     f'GPano:ProjectionType="equirectangular" GPano:UsePanoramaViewer="True" '
                     f'GPano:FullPanoWidthPixels="{w}" GPano:FullPanoHeightPixels="{h}" '
                     f'GPano:CroppedAreaImageWidthPixels="{w}" GPano:CroppedAreaImageHeightPixels="{h}" '
                     f'GPano:CroppedAreaLeftPixels="0" GPano:CroppedAreaTopPixels="0"/>'
                     f'</rdf:RDF></x:xmpmeta>').encode()
                f.convert('RGB').save(file,quality=94,subsampling=0,optimize=True,xmp=xmp)
        save('pano-'+id,file.read_bytes())
        entries.append(id)
    print(len(entries),'spherical views')
    (media/'panoramas.js').write_text('window.aircraftPanoramas='+dump(entries))

if __name__=='__main__':
    if '--media-only' not in sys.argv:prepare_geometry()
    prepare_photos()
    prepare_spheres()
    from inspection import pyramid
    pyramid(dest,draft)
