"""Assemble the local catalogue beside the Blender model and the offline viewer."""
import argparse,base64,io,json,os,subprocess
from pathlib import Path
from urllib.parse import quote
from PIL import Image

root=Path(__file__).resolve().parents[1]
os.chdir(root)
folder=Path(os.environ.get('ATLAS_DIR',root/'output')).resolve()
def href(p):
    return quote(p.as_posix() if isinstance(p,Path) else p,safe="/#")
def size(p):
    n=p.stat().st_size
    return (f'{n/1e9:.2f} GB' if n>=1e9 else f'{n/1e6:.0f} MB' if n>1e6 else f'{n/1e3:.0f} KB')
def jpeg(f,cap):
    out=io.BytesIO()
    with Image.open(f)as source:
        im=source.convert('RGB')
        im.thumbnail((cap,cap),Image.Resampling.LANCZOS)
        im.save(out,'JPEG',quality=91,subsampling=0,optimize=True)
    return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()
def page(name):
    tmp=Path('tmp/pdfs')
    tmp.mkdir(exist_ok=True,parents=True)
    src=folder/name
    out=tmp/(src.stem+'-preview')
    p=out.with_suffix('.png')
    if not p.exists()or p.stat().st_mtime<src.stat().st_mtime:
        subprocess.run(['pdftoppm','-singlefile','-scale-to','1260','-png',str(src),str(out)],check=True)
    return dict(preview=jpeg(p,1260),link=href(name),size=size(src))
def build(draft=False,small=False):
    galleries={}
    for p in (folder/'Gallery').glob('*.jpg'):
        tag=p.name[:5]
        assert tag not in galleries,tag
        galleries[tag]=p
    assert len(galleries)==485
    files={}
    def photo(tag):return href(galleries[tag].relative_to(folder))
    shots=[
        ('41-01','Cutaway','41-01'),
        ('01-48','Flight deck','01-48'),
        ('01-21','First Class','01-21'),
        ('01-43','Walk the cabin','walk'),
        ('45-01','Assembly','45-01'),
        ('50-01','Departure','50-01'),
        ('37-01','Trent 970','37-01'),
        ('48-07','Open panels','48-07'),
        ('01-40','Seat 71A','sit/71A'),
        ('47-01','Night flight','bed/1A/27-01'),
        ('43-06','Gear travel','43-06'),
        ('01-59','Crew rest','01-59'),
        ('04-01','All decks','04-01'),
        ('48-04','Weather array','48-04'),
        ('01-35','Aft stair','01-35'),
        ('50-14','Over the clouds','50-14')]
    rail=[dict(img=jpeg(galleries[tag],445),name=name,link=href('Explore A380.html#'+dest))for tag,name,dest in shots]
    if not small:
        rail.insert(4,dict(img=jpeg(galleries['20-02'],445),name='Scan sections',link=href('A380 Drawings.html#Scan')))
    cover=Path('build/Twilight.png')
    header=folder/'Atlas'/'Twilight.jpg'
    if cover.exists() and (not header.exists() or cover.stat().st_mtime>header.stat().st_mtime):
        with Image.open(cover) as r:
            assert r.size==(4096,3584)
            r.convert('RGB').save(header,quality=95,subsampling=0,optimize=True,progressive=True)
    if not draft and not header.exists():raise FileNotFoundError('Render scripts/cover.py first')
    data=dict(rail=rail,cover=href(header.relative_to(folder)) if header.exists()else photo('25-21'),films=[],docs=[],files=files)
    def item(name,path,kind,tag):
        p=folder/path
        if not p.exists() and not draft:raise FileNotFoundError(p)
        return dict(name=name,file=path,link=href(path),kind=kind,size=size(p) if p.is_file()else '',img=jpeg(galleries[tag],388))
    if not small:
        for label,tag,key,seconds in [
            ('Departure','50-01','Departure',24),('Assembly','45-01','Assembly',16),
            ('Aircraft controls','01-14','In motion',55),('Cabin walk','01-43','Cabin walk',96)]:
            p='A380 - '+key+'.mp4'
            movie=folder/p
            if not movie.exists()and not draft:raise FileNotFoundError(movie)
            data['films'].append(dict(name=label,poster=photo(tag),thumb=jpeg(galleries[tag],352),
                src=href(p) if movie.exists() else '',duration=f'{seconds//60}:{seconds%60:02}'))
        data['docs']=[dict(name='Cutaway',caption='A0  ·  40 linked details',**page('pdf/A380 Cutaway.pdf')),
                dict(name='Plans & sections',caption='A2  ·  4 sheets',**page('pdf/A380 Atlas.pdf'))]
        files['Main files']=[item('All 50 scenes','A380.blend','BLEND','02-01'),
                              item('Section camera','A380 Sections.blend','BLEND','20-01'),
                              item('Pocket 3D edition','A380 Pocket.html','HTML','41-01')]
        files['Animated models']=[
            item('Aircraft controls','A380.glb','GLB','48-01'),
            item('Departure','Portable/Departure.glb','GLB','50-14'),
            item('Exploded assembly','A380 Atlas.glb','GLB','45-01'),
            item('Trent 970','Portable/Trent 970.glb','GLB','37-01'),
            item('Landing gear','Portable/Landing gear.glb','GLB','43-06')]
        files['Apple Quick Look']=[
            item('Aircraft · 1∶100','Quick Look/A380.usdz','USDZ','02-01'),
            item('Cutaway · 1∶100','Quick Look/A380 Cutaway.usdz','USDZ','41-01'),
            item('Assembly · 1∶250','Quick Look/A380 Assembly.usdz','USDZ','45-01')]
        files['Reference']=[
            item('24K cutaway','A380 - Cutaway.png','PNG','41-02'),
            item('Source project','A380 Sources.zip','ZIP','21-01'),
            item('References','Sources.md','MD','04-01')]
    mark='data:image/svg+xml;base64,'+base64.b64encode(Path('assets/aircraft-mark.svg').read_bytes()).decode()
    data.update(small=small)
    text=Path('viewer/entry.html').read_text()
    text=text.replace('<!--cover-->',data['cover']).replace('<!--mark-->',mark)
    text=text.replace('/*MODEL*/null',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
    out=folder/('Welcome proof.html' if draft else 'Start here.html')
    if small:out=Path('build/Explorer start.html')
    out.write_text(text)
    print(out,size(out),'views',len(rail),'films',len(data['films']),'files',sum(map(len,files.values())))
if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--draft',action='store_true')
    args.add_argument('--small',action='store_true')
    config=args.parse_args()
    build(config.draft,config.small)
