"""Render the complete series in bounded, restartable groups of optical sections."""
from pathlib import Path
import json,os,subprocess,sys,hashlib,time
from PIL import Image,ImageStat
import numpy as np
root=Path(__file__).resolve().parents[1]
os.chdir(root)
folder=Path('build/stations')
index=json.loads((folder/'index.json').read_text())
dest=Path(os.environ.get('DEST',folder/'renders'));dest.mkdir(exist_ok=True,parents=True)
samples=int(os.environ.get('SAMPLES','28'))
pxm=int(os.environ.get('PX_METRE','108'))
master=Path(os.environ.get('STATION_LENS','output/A380 Sections.blend'))
assert master.exists()
batch=int(os.environ.get('BATCH','28'))
status=dest/'verified.json'
done=json.loads(status.read_text())if status.exists()else {}
def sha(file):
    with file.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
setup=dict(step=pxm,samples=samples,lens=sha(master),generator=sha(Path('scripts/scan_render.py')),
           index=sha(folder/'index.json'),depth=index['depth'],noise=os.environ.get('NOISE','.016'))
stamp=dest/'setup.json'
if not stamp.exists():stamp.write_text(json.dumps(setup,indent=2))
assert setup==json.loads(stamp.read_text()),'Choose a new DEST before changing settings'
def save():
    p=dest/'verified.writing'
    p.write_text(json.dumps(done,indent=2,sort_keys=True));p.replace(status)
def valid(rec):
    key=f'{rec["mm"]:05d}'
    f=dest/(key+'.png')
    if not f.exists():return False
    a=sha(f)
    if key in done:
        assert done[key]['sha256']==a,f
        return True
    with Image.open(f)as im:
        im.load()
        assert im.mode=='RGBA'and im.size==(round(pxm*rec['width']),round(pxm*rec['height']))
        ext=im.getchannel('A').getbbox()
        assert ext and ext[0]>0 and ext[1]>0 and ext[2]<im.width and ext[3]<im.height,(key,ext,im.size)
        small=im.crop(ext)
        small.thumbnail((500,500))
        mask=np.asarray(small)[...,3]>64
        pix=np.asarray(small)[...,:3][mask].astype('f')
        assert len(pix)>30 and pix.std()>2.2,(key,len(pix))
        done[key]=dict(sha256=a,w=im.width,h=im.height,bytes=f.stat().st_size,crop=list(ext))
        return True
rows=index['stations']
todo=[q for q in rows if not valid(q)]
save()
if '--check' in sys.argv and todo:raise RuntimeError('Missing stations: '+str(len(todo)))
# Prioritise a spread of representative stations for early inspection.
first=[24064,2810,33160,12450,49605,54100,61290,67100,72100,72618,55,30650,28880]
order={k:i for i,k in enumerate(first)}
todo.sort(key=lambda t:order.get(t['mm'],len(first)))
print('Already verified',len(done),'remaining',len(todo),'resolution',pxm,flush=True)
for k in range(0,len(todo),batch):
    group=todo[k:k+batch]
    before=time.monotonic()
    env=dict(os.environ,STOPS=','.join(str(q['mm'])for q in group),DEST=str(dest),RESUME='1',
           SAMPLES=str(samples),PX_METRE=str(pxm))
    subprocess.run(['scripts/blender',str(master),'-P','scripts/scan_render.py'],env=env,check=True)
    for rec in group:assert valid(rec),rec
    save()
    print('Checked',len(done),'of',len(rows),'group seconds',round(time.monotonic()-before),flush=True)
assert len(done)==len(rows)
print('All 267 matched. Native render pixels',sum(t['w']*t['h']for t in done.values()),flush=True)
