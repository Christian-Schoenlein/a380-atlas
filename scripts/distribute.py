"""Build the portable source tree and two offline editions from an approved build.

Packaging reads already rendered assets. Every packed byte is checked against the
source using an independent pass through the ZIP. Each edition has one top-level
folder. Use --extract with a new directory to test a relocated copy.
"""
import argparse,hashlib,os,shutil,stat,subprocess,unicodedata,zipfile
from pathlib import Path
from check_delivery import digest

root=Path(__file__).resolve().parents[1]
os.chdir(root)
out=Path(os.environ.get('ATLAS_DIR',root/'output')).resolve()
archives=out/'Packages'
here='Start here.html'
guide='Read me.txt'
sources='A380 Sources.zip'
manifest='SHA256SUMS.txt'
base=['Explore A380.html','Inside A380.html','Sources.md']
media=['Atlas','4K','Gallery','Panoramas','Rest','Sightlines']
models=['Open A380.command','A380.blend','A380.glb','A380.json','A380 Atlas.glb','A380 Pocket.html',
        'A380 Drawings.html','A380 Sections.blend',
        'Portable/Departure.glb','Portable/Departure.json','Portable/Landing gear.glb',
        'Portable/Trent 970.glb','A380 - Cutaway.png',sources]
movies=['A380 - '+name+'.mp4' for name in ('Departure','Assembly','In motion','Cabin walk')]

def source():
    status=subprocess.check_output(['git','status','--porcelain','--untracked-files=normal'],text=True)
    if status:raise RuntimeError('Commit source edits before taking the snapshot.\n'+status)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    f=out/sources
    tmp=f.with_suffix('.partial.zip')
    subprocess.run(['git','archive','--format=zip','--prefix=A380 Sources/','--output',str(tmp),commit],check=True)
    with zipfile.ZipFile(tmp)as reader:
        assert reader.testzip()is None and reader.comment.decode()==commit
        entries={t.filename.removeprefix('A380 Sources/'):t for t in reader.infolist() if not t.is_dir()}
        assert {'README.md','SOURCES.md','scripts/blender','scripts/rebuild.py','src/formation.py',
                'inspector/A380_Inspector.py','viewer/index.html'}<=entries.keys()
        for name,info in entries.items():
            assert not name.startswith(('ref/','qa/','build/','output/','.venv/')),name
            assert reader.read(info)==(root/name).read_bytes(),name
        assert entries['scripts/blender'].external_attr >>16 & 0o111
    tmp.replace(f)
    print('Source',commit,len(entries),'files',f.stat().st_size,'bytes',flush=True)
    return f

def collect(small):
    table={}
    def add(name,p):
        name=unicodedata.normalize('NFC',name)
        assert not any(t in name.split('/') for t in ('','.','..')) and '\n' not in name
        assert name not in table and p.is_file()and not p.is_symlink()and p.stat().st_size>0,(name,p)
        table[name]=p
    add(here,Path('build/Explorer start.html')if small else out/here)
    add(guide,Path('docs/Explorer.txt')if small else out/guide)
    for name in base+([]if small else models+movies):add(name,out/name)
    if not small and (out/'Portable/Orbit.html').exists():add('Portable/Orbit.html',out/'Portable/Orbit.html')
    for folder in media+([]if small else ['pdf','Quick Look','Tools','Checks']):
        for p in sorted((out/folder).rglob('*')):
            if not p.is_file()or any(x.startswith('.')for x in p.relative_to(out).parts):continue
            add(p.relative_to(out).as_posix(),p)
    assert 'Atlas/Twilight.jpg' in table
    assert len({k.casefold() for k in table})==len(table)
    return table

def edition(small):
    light=(out/'Atlas/radiance.js').is_file()
    if light:return 'A380 Light Explorer' if small else 'A380 Light'
    return 'A380 Explorer' if small else 'A380 Atlas'

def pack(small=False):
    archives.mkdir(exist_ok=True)
    title=edition(small)
    dest=archives/(title+'.zip')
    tmp=dest.with_suffix('.partial.zip')
    prefix=title+'/'
    files=collect(small)
    digestmap={}
    print('Packaging',title,len(files),'files',sum(f.stat().st_size for f in files.values()),'bytes',flush=True)
    with zipfile.ZipFile(tmp,'w',allowZip64=True)as z:
        for i,(name,p)in enumerate(files.items(),1):
            compress=p.suffix.lower() in {'.txt','.html','.js','.json','.md','.py','.command','.glb','.usdz','.svg'}
            kind=zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
            digestmap[name]=digest(p)
            z.write(p,prefix+name,compress_type=kind,compresslevel=2 if compress else None)
            if i%500==0:print('Packed',i,'/',len(files),flush=True)
        checks=''.join(v+'  '+k+'\n' for k,v in sorted(digestmap.items())).encode('utf-8')
        z.writestr(prefix+manifest,checks,compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
    verify(tmp)
    tmp.replace(dest)
    print('Published',dest,dest.stat().st_size,'bytes',flush=True)
    return dest

def verify(p,extract=None):
    if extract is not None:
        extract=extract.resolve()
        extract.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(p)as z:
        prefix=z.namelist()[0].split('/')[0]+'/'
        assert prefix in ('A380 Atlas/','A380 Explorer/','A380 Light/','A380 Light Explorer/'),prefix
        rows=z.read(prefix+manifest).decode('utf-8').splitlines()
        table={name:expected for expected,name in (r.split('  ',1)for r in rows)}
        assert len(z.infolist())==1+len(rows)==1+len(table)
        assert set(z.namelist())=={prefix+t for t in set(table)|{manifest}}
        for entry in z.infolist():
            name=entry.filename.removeprefix(prefix)
            assert not any(t in name.split('/')for t in ('','.','..'))
            assert not stat.S_ISLNK(entry.external_attr>>16)
            if name=='Open A380.command':assert entry.external_attr>>16&0o111
            with z.open(entry)as stream:
                if extract is not None:
                    f=extract/entry.filename
                    f.parent.mkdir(exist_ok=True,parents=True)
                    with f.open('xb')as handle:shutil.copyfileobj(stream,handle,length=2**20)
                    if name=='Open A380.command':f.chmod(0o755)
                    real=digest(f)
                else:real=hashlib.file_digest(stream,'sha256').hexdigest()
                if name!=manifest:assert real==table[name],name
    print('All',len(rows),'payload hashes and ZIP checks match',flush=True)
    if extract is not None:print('Fresh copy at',extract/prefix,flush=True)

def index():
    paths=[out/sources]+[archives/(edition(small)+'.zip') for small in (False,True)]
    content=''.join(digest(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in paths)
    (out/'Package checksums.txt').write_text(content)
    print(content,end='')

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('tasks',nargs='+',choices=['sources','explorer','atlas','index','verify-explorer','verify-atlas'])
    a.add_argument('--extract',type=Path)
    opt=a.parse_args()
    for task in opt.tasks:
        if task=='sources':source()
        elif task=='index':index()
        elif task.startswith('verify-'):
            verify(archives/(edition(task.endswith('explorer'))+'.zip'),opt.extract)
        else:pack(task=='explorer')
