"""Assemble a new, independent lighting edition from the unchanged native release.

Only the viewer, single-file companions, guides, checks and source snapshot
change. The native source revision remains recorded in Reproduction.json.
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,zipfile
from check_delivery import digest

root=Path(__file__).resolve().parents[1]
os.chdir(root)
launcher='Explore A380.html'
pocket='A380 Pocket.html'
native='A380.blend'
master=Path('output/A380 Atlas')
qa=Path('qa/photometry')
proofs=Path('build/pocket-ready')
out=Path('build/delivery/A380 Light')


def report(file,results):
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')


def read(file):
    return json.loads(file.read_bytes())


def clone(src,dst):
    if dst.exists():raise FileExistsError(dst)
    if src.is_symlink():raise ValueError(src)
    if sys.platform=='darwin':
        subprocess.run(['/bin/cp','-cR',src,dst],check=True)
    elif src.is_dir():
        shutil.copytree(src,dst)
    else:
        shutil.copy2(src,dst)


def stage(viewer):
    if out.exists():raise FileExistsError(out)
    if not (viewer/'Atlas/radiance.js').is_file():raise ValueError(viewer)
    old=master/'Checks'
    dest=out/'Checks'
    dest.mkdir(parents=True)
    copies={}
    skip={launcher,pocket,'Packages','Package checksums.txt','Atlas','Checks',
          'A380 Sources.zip','Read me.txt','Sources.md'}
    for src in master.iterdir():
        if src.name in skip or src.name.startswith('.'):continue
        clone(src,out/src.name)
        if src.is_file():copies[src.name]=digest(src)
    skip={'Edition.json','Offline viewpoints.json','Camera views','Pocket.json','Viewer.jpg',
          'Row 76 lighting.jpg','Row 76.jpg','Every seat.jpg','Edition differences.json'}
    for src in old.iterdir():
        if src.name in skip or src.name.startswith('.'):continue
        clone(src,dest/src.name)
    clone(old/'Edition differences.json',dest/'Native edition history.json')
    clone(viewer/'Atlas',out/'Atlas')
    clone(viewer/launcher,out/launcher)
    for book,key,holder in [(pocket,'Pocket',out),('Orbit.html','Orbit',out/'Portable')]:
        clone(proofs/book,holder/book)
        clone(proofs/(key+'.json'),dest/(key+'.json'))
        assert digest(holder/book)==read(dest/(key+'.json'))['sha256']
    for src,name in [('docs/Studio.txt','Read me.txt'),('SOURCES.md','Sources.md')]:
        shutil.copyfile(src,out/name)
    # Check every shared scene, geometry packet, eye, image, model and film.
    common={}
    for folder in ('Atlas','Gallery','4K','Panoramas','Rest','Sightlines','Portable','Quick Look','Tools','pdf'):
        count=0
        h=hashlib.sha256()
        for f in sorted((master/folder).rglob('*')):
            if not f.is_file()or f.name.startswith('.'):continue
            local=f.relative_to(master)
            value=digest(f)
            assert digest(out/local)==value,local
            h.update(local.as_posix().encode()+b'\0'+bytes.fromhex(value))
            count+=1
        common[folder]=dict(files=count,tree_sha256=h.hexdigest())
    for name,value in copies.items():assert value==digest(out/name)
    assert copies[native]==read(dest/'Reproduction.json')['delivered_sha256']
    report(dest/'Unchanged assets.json',dict(folders=common,files=copies))
    print(sum(r['files']for r in common.values())+len(copies),'unchanged payloads verified in',out)


def record(screens,mobile,desktop,lenses,startups):
    dest=out/'Checks'
    with zipfile.ZipFile(out/'A380 Sources.zip')as bundle:
        revision=bundle.comment.decode('ascii')
        assert len(revision)==40
        assert bundle.read('A380 Sources/docs/Studio.txt')==(out/'Read me.txt').read_bytes()
        assert bundle.read('A380 Sources/SOURCES.md')==(out/'Sources.md').read_bytes()
    base=read(dest/'Reproduction.json')
    web=digest(out/launcher)
    light=digest(out/'Atlas/radiance.js')
    catalog=digest(out/'Atlas/catalogue.js')
    assert base['delivered_sha256']==digest(out/native)
    assert digest(master/'Atlas/catalogue.js')==catalog
    info=dict(source_snapshot=revision,native_source_snapshot=base['source_snapshot'],
              native_sha256=base['delivered_sha256'],viewer_sha256=web,
              lighting_sha256=light,catalogue_sha256=catalog,original_viewer_sha256=digest(master/launcher),
              source_scope='The native aircraft and photographed reference views come from the original Atlas release. The source archive includes the lighting engine and comparison tools for this edition.',
              lighting='Traced surface and directional fields, dynamic highlights, shadows and exposure. Live 3D was tested separately from the photographs.')
    previous=read(qa/'before-rtx/run.json')
    browser=read(qa/screens/'run.json')
    assert previous['source']==info['original_viewer_sha256']
    assert previous['model']==browser['model']==catalog
    assert browser['source']==web and browser['light']==light
    assert previous['engine']==browser['engine'] and previous['viewport']==browser['viewport']
    assert previous['gpu']==browser['gpu']
    metrics=read(qa/screens/'error.json')
    assert metrics.keys()==previous['views'].keys()==browser['views'].keys() and len(metrics)==485
    shots={}
    for name,results in metrics.items():
        eye=browser['views'][name]
        assert int(eye['samples'])==9 and int(eye['triangles'])>0 and eye['view']==name
        for key,row in [('before-rtx',previous['views'][name]),(screens,eye)]:
            assert digest(qa/key/(name+'.jpg'))==row['hash']
        shots[name]=dict(before=results['before-rtx'],after=results[screens],camera=eye['camera'],
                         old_image=previous['views'][name]['hash'],image=eye['hash'])
    def summary(data):
        def means(version):
            return {k:round(sum(r[version][k]for r in data.values())/len(data),6)for k in ('rgb','ssim','delta','luma')}
        return dict(images=len(data),closer=sum(row['after']['rgb']<row['before']['rgb'] for row in data.values()),
                    before=means('before'),after=means('after'))
    info['catalogue']=summary(shots)
    photos=read(qa/desktop/'passenger-error.json')
    assert len(photos)==681
    info['passengers']=summary(photos)
    info['comparison']='Each saved lens is compared with its corresponding Cycles still on the common sensor area. RGB measures mean absolute channel error on a 0 to 255 scale. Lower is closer. Averages give each view equal weight. The comparison does not measure modelling accuracy.'
    info['browser']=browser['engine']
    info['gpu']=browser['gpu']
    info['viewport']=browser['viewport']
    for suffix,browser_name,filename in [('', 'Chromium', 'WebGL alignment.json'),
                                         ('-mobile', 'WebKit', 'Mobile WebGL alignment.json')]:
        aligned=read(qa/(lenses+suffix)/'results.json')
        assert aligned['bundle']==web and aligned['catalogue']==catalog
        assert aligned['engine']==browser_name and aligned['views'].keys()==metrics.keys()
        if suffix:assert aligned['viewport']==[390,844]
        assert aligned['mm']<.02 and max(aligned[k] for k in ('forward','up','right'))<.02
        report(dest/'Camera views'/filename,aligned)
    tests=[]
    for name in startups:
        path=qa/name
        checks=read(path/'start.json')
        assert checks['web']==web and len(checks['views'])>=3
        for route,eye in checks['views'].items():
            assert route==eye['route']
            assert digest(path/(route.replace('/','-')+'.jpg'))==eye['sha256']
            events=[e for _,e in eye['drops']]
            assert events==['webglcontextlost','webglcontextrestored']*(len(events)//2)
            if checks['interrupt']:assert len(events)>=2
        tests.append(checks)
    report(dest/'Lighting'/'Fresh launches.json',tests)
    report(dest/'Lighting'/'Catalogue.json',shots)
    report(dest/'Lighting'/'Passengers.json',photos)
    results={}
    for name in (desktop,mobile):
        checked=read(qa/name/'checks.json')
        assert checked['web']==web and checked['manifest']==catalog and checked['light']==light
        assert checked['positions']==2380 and checked['maximum_camera_error']<.001
        assert checked['routes']=={'URL':2380}
        assert checked['samples']==(9 if name==desktop else 5)
        if name==desktop:
            assert checked['matched']['previous_viewer']==info['original_viewer_sha256']
            assert checked['matched']['closer']==info['passengers']['closer']
        results[checked['engine']]=checked
    assert results.keys()=={'Chromium','WebKit'}
    report(dest/'Offline viewpoints.json',dict(file_sha256=web,catalogue_sha256=catalog,lighting_sha256=light,
           seats=509,beds=86,browsers=results,total_views=4760,
           procedure='All seated and reclined views opened from disk with networking disabled. Each image, URL, lighting state, camera and draw count was checked. WebKit ran in an emulated 390 x 844 touch viewport.'))
    report(dest/'Light edition.json',info)
    print(info['catalogue'],info['passengers'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task',choices=['stage','record'])
    parser.add_argument('--viewer',type=Path,default=Path('build/Surface trials'))
    parser.add_argument('--master',type=Path,default=master)
    parser.add_argument('--dest',type=Path,default=out)
    parser.add_argument('--pocket',type=Path,default=proofs)
    parser.add_argument('--screens',default='edition-cameras')
    parser.add_argument('--mobile',default='edition-touch')
    parser.add_argument('--desktop',default='edition-people')
    parser.add_argument('--lenses',default='edition-lenses')
    parser.add_argument('--startups',nargs='+',default=['edition-direct','edition-kit','edition-interrupt'])
    args=parser.parse_args()
    master,out,proofs=args.master,args.dest,args.pocket
    if args.task=='stage':stage(args.viewer)
    else:record(args.screens,args.mobile,args.desktop,args.lenses,args.startups)
