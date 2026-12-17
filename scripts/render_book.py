"""Render the published view index in batches. Requires Pillow and the packaged file.
Use MODE=print for 4K selections or MODE=gallery for the remaining stills.
"""
from pathlib import Path
import os,json,subprocess
from PIL import Image,ImageStat
root=Path(__file__).resolve().parents[1]
os.chdir(root)
model=Path(os.getenv('MODEL','output/A380-841.blend'))
scenes=json.loads(model.with_suffix('.json').read_text())
PICKS=['02/1','01/48','01/21','01/43','03/4','03/1','04/1','20/2','01/3','01/10','01/30','01/35','01/25','01/59','01/65','01/67','08/1','09/1','10/1','19/2','22/2']
PICKS+=['01/18','01/23','01/27','01/39','01/47','01/49','01/52','01/61','01/68','01/75',
        '03/6','05/3','10/4','11/5','13/2','14/1','15/2','19/7','19/11','23/1']
guide=[dict(id=f"{scene[:2]}/{entry['frame']}",key=f"{scene[:2]}-{entry['frame']:02d}",scene=scene[5:],name=entry['camera']) for scene,views in sorted(scenes.items()) for entry in views]
def raw(film,printing):
    return Path('output/4K' if printing else 'build/plates')/(film['key'][:2]+' '+film['name']+'.png')
def photo(film):return Path('output/Gallery')/(film['key']+'  '+film['name']+'.jpg')

def compress(row):
    p=photo(row)
    src=raw(row,True)
    if not src.exists():src=raw(row,False)
    if not src.exists():return False
    if p.exists() and p.stat().st_mtime>src.stat().st_mtime:return True
    with Image.open(src) as f:
        im=f.convert('RGB')
        assert im.width>=1920 and im.height>=1104
        im.thumbnail((1920,1104),Image.Resampling.LANCZOS)
        assert im.size==(1920,1104)
        assert max(ImageStat.Stat(im.resize((148,85))).stddev)>2.,src
        im.save(p,quality=95,subsampling=0,optimize=True,progressive=True)
    return True

def batch(rows,printing):
    shots=','.join(f['id'] for f in rows)
    d=raw(rows[0],printing).parent
    sample=int(os.environ.get('SAMPLES',60 if printing else 30))
    width=3840 if printing else 1920
    params=dict(os.environ,SHOTS=shots,OUT=str(d),WIDTH=str(width),RESUME='1',SAMPLES=str(sample),NOISE='.013' if printing else '.019')
    print('GROUP',shots,width,sample,flush=True)
    subprocess.run(['scripts/blender',str(model),'-P','scripts/tour.py'],check=True,env=params)
    for f in rows:
        assert raw(f,printing).exists()
        assert compress(f)
    print('PUBLISHED',len(rows),flush=True)

def main():
    mode=os.getenv('MODE','both')
    for d in ('build/plates','output/4K','output/Gallery'):
        Path(d).mkdir(exist_ok=True,parents=True)
    wanted=os.getenv('VIEWS','').split(',')
    movies=[r for r in guide if wanted==[''] or r['id'] in wanted]
    group=int(os.environ.get('PRINT_BATCH','4'))
    if mode in ('both','print'):
        include={d['id']:d for d in movies if d['id'] in PICKS}
        records=[include[key] for key in PICKS if key in include]
        for j in range(0,len(records),group):
            selected=[r for r in records[j:j+group] if not raw(r,True).exists()]
            if selected:batch(selected,True)
            for record in records[j:j+group]:assert compress(record)
    if mode in ('both','gallery'):
        todo=[r for r in movies if r['id'] not in PICKS and not photo(r).exists()]
        group=int(os.environ.get('GALLERY_BATCH','25'))
        for j in range(0,len(todo),group):
            batch(todo[j:j+group],False)
    if mode in ('both','verify'):
        for r in movies:
            assert compress(r),r
            if r['id'] in PICKS:
                with Image.open(raw(r,True)) as f:assert f.size==(3840,2208)
            with Image.open(photo(r)) as f:
                assert f.size==(1920,1104)
                f.verify()
        print(len(movies),'images accounted for')
if __name__=='__main__':main()

