"""Render the 86 resting views in daylight and after dark, in resumable batches."""
from pathlib import Path
import os,json,sys
root=Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root/'src'))
from berths import plan
views={b.station:f for f,b in enumerate(plan(),17)}
assert len(views)==86
folder=Path('output/Rest')
def photo(kind,code):return folder/kind/(code+'.jpg')
def take():
    import bpy,rig,time
    kind=os.environ['REST']
    tag={'day':'46','night':'47'}[kind]
    s=next(s for s in bpy.data.scenes if s.name.startswith(tag+' '))
    assert s.frame_end==102
    bpy.context.window.scene=s
    (folder/kind).mkdir(exist_ok=True,parents=True)
    rig.configure(s,int(os.getenv('SAMPLES','26' if kind=='night' else '22')))
    s.cycles.adaptive_threshold=.019 if kind=='night' else .023
    s.render.resolution_x=1600;s.render.resolution_y=920
    s.render.image_settings.file_format='JPEG'
    s.render.image_settings.quality=95
    s.render.use_persistent_data=True
    for code in os.environ['PLACES'].split(','):
        s.frame_set(views[code])
        assert s.camera['View from']==code and abs(s.view_settings.exposure-s.camera['exposure'])<.002
        dest=photo(kind,code)
        working=dest.with_name('.'+code+'-part.jpg')
        s.render.filepath=str(working)
        start=time.monotonic()
        bpy.ops.render.render(write_still=True,scene=s.name)
        assert s.camera['View from']==code
        working.replace(dest)
        print(f'Bed   {kind}  {code:>3}   frame {s.frame_current:03d}   {time.monotonic()-start:6.2f}s',flush=True)

def photograph():
    from PIL import Image,ImageStat
    import hashlib,subprocess
    def check(kind,code):
        with Image.open(photo(kind,code)) as im:
            assert im.mode=='RGB' and im.size==(1600,920),(kind,code)
            mono=im.resize((120,69)).convert('L')
            info=ImageStat.Stat(mono)
            assert info.stddev[0]>9 and 13<info.mean[0]<230,(kind,code,info.mean,info.stddev)
            return hashlib.sha256(mono.tobytes()).hexdigest()
    def exists(kind,code):
        try:return bool(check(kind,code))
        except (OSError,AssertionError):return False
    model=os.getenv('SLEEP_FILE','output/A380-Complete.blend')
    catalogue=json.loads(Path('build/turndown.json').read_text())
    assert {k:e['frame'] for k,e in catalogue['eyes'].items()}==views
    group=int(os.environ.get('BATCH','23'))
    priority='1A,1D,2K,10C,10D,10K,11A,12G,16G,20C,21D,24K'.split(',')
    codes=os.environ['PLACES'].split(',') if os.getenv('PLACES')else list(dict.fromkeys([*priority,*views]))
    kinds=[os.environ['REST']] if os.getenv('REST') else ['day','night']
    jobs={kind:[k for k in codes if os.getenv('REDO')=='1' or not exists(kind,k)]for kind in kinds}
    if '--verify' not in sys.argv:
        for i in range(0,max(map(len,jobs.values())),group):
            for kind,todo in jobs.items():
                batch=todo[i:i+group]
                if not batch:continue
                print('Beds',kind,i+1,'to',i+len(batch),'of',len(todo),batch,flush=True)
                subprocess.run(['scripts/blender',model,'-P','scripts/pillow_views.py'],
                    env=dict(os.environ,REST=kind,PLACES=','.join(batch)),check=True)
                for k in batch:check(kind,k)
    hashes={check(kind,k) for k in codes for kind in kinds}
    assert len(hashes)==len(kinds)*len(codes)
    if not os.getenv('PLACES'):
        for kind in kinds:assert {p.stem for p in (folder/kind).glob('*.jpg')}==views.keys()
    print(len(hashes),'distinct views from the pillows verified',flush=True)

if __name__=='__main__':
    if 'bpy' in sys.modules:take()
    else:photograph()
