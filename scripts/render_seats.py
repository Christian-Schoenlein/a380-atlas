"""Publish and audit a seated view for each place. The batches are resumable."""
from pathlib import Path
import hashlib,os,json,subprocess,sys
from PIL import Image,ImageStat
from collections import defaultdict,Counter
root=Path(__file__).resolve().parents[1]
os.chdir(root)
folder=Path('output/Sightlines')
folder.mkdir(exist_ok=True,parents=True)
index=json.loads(Path('output/Seat views.json').read_text())
assert len(index)==509
def check_one(key):
    with Image.open(folder/(key+'.jpg')) as f:
        assert f.mode=='RGB' and f.size==(1600,920),key
        b=f.resize((114,65)).convert('L')
        s=ImageStat.Stat(b)
        assert s.stddev[0]>11.5 and 26<s.mean[0]<230,(key,s.mean,s.stddev)
        return b.tobytes()
def shoot():
    priority='1A,10D,24K,50A,53K,60A,64F,71A,74B,94K,98A,99G'.split(',')
    priority+=list(dict.fromkeys([k for k in index if k.endswith('A')]))
    keys=os.getenv('PLACES')
    order=keys.split(',') if keys else list(dict.fromkeys(priority+list(index)))
    todo=[]
    for k in order:
        if os.getenv('REDO')!='1':
            try:check_one(k)
            except (OSError,AssertionError):pass
            else:continue
        todo.append(k)
    group=int(os.environ.get('BATCH','40'))
    for i in range(0,len(todo),group):
        batch=todo[i:i+group]
        print('Photographing',i+1,'to',i+len(batch),'of',len(todo),'.',','.join(batch),flush=True)
        subprocess.run(['scripts/blender','output/Seat views.blend','-P','scripts/seat_photos.py'],
                       env=dict(os.environ,PLACES=','.join(batch)),check=True)
        for k in batch:check_one(k)

def verify():
    by_image=defaultdict(list)
    for k in index:by_image[hashlib.sha256(check_one(k)).hexdigest()].append(k)
    duplicates=[p for p in by_image.values() if len(p)>1]
    assert not duplicates,duplicates
    assert {p.stem for p in folder.glob('*.jpg')}==set(index)
    print('All',len(index),'distinct photographs validated.',Counter(i['cabin'] for i in index.values()),flush=True)
if __name__=='__main__':
    if '--verify' not in sys.argv:shoot()
    if not os.getenv('PLACES'):verify()

