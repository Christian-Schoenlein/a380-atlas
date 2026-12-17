"""Render the control companion at 24p, verify each shot and encode a silent film."""
from pathlib import Path
import subprocess as sp,os,json,sys,hashlib,time,shutil
from PIL import Image,ImageStat
root=Path(__file__).resolve().parents[1]
os.chdir(root)
rig=Path('output/Aircraft controls.blend')
movie=Path('output/A380 - In motion.mp4')
directory=Path(os.getenv('REEL','build/reel'))
directory.mkdir(exist_ok=True,parents=True)
posters=(1,69,117,131,185,235,264,307,336,380,417,444,474,501,570,584,638,662,686,733,781,841,873,970,1024,1068,1116,1212,1303)
def filename(i):return directory/f'{i:04d}.png'
frames=1320
W=int(os.getenv('WIDTH','1920'));H=round(W*.575)
samples=int(os.getenv('SAMPLES','20'))
budget=int(os.getenv('BATCH','28'))
env={**os.environ,'CHECK':'0','WIDTH':str(W),'HEIGHT':str(H),'SAMPLES':str(samples),'NOISE':'.036',
     'DEST':str(directory),'RESUME':'1','CAMERA_MOVES':'1'}
def test(i,deep=False):
    p=filename(i)
    if not p.exists():return False
    try:
        with Image.open(p) as im:
            assert im.size==(W,H)
            if deep:
                im.thumbnail((128,74))
                assert max(ImageStat.Stat(im.convert('RGB')).stddev)>9
            else:im.verify()
        return True
    except Exception as e:
        print(i,repr(e),flush=True)
        return False

def batch(items,script='scripts/motion_check.py'):
    items=list(items)
    missing=[i for i in items if not test(i)]
    for i in missing:
        f=filename(i)
        if f.exists():f.replace(f.with_suffix('.partial'))
    if not missing:return
    print('SHOOT',len(missing),missing[0],missing[-1],time.ctime(),flush=True)
    sp.run(['scripts/blender',str(rig),'-P',script],env={**env,'FRAMES':','.join(map(str,missing))},check=True)
    assert all(test(i,True) for i in missing)

def encode(title='In motion',comment='29 views of the editable Blender model'):
    out=movie.with_suffix('.building.mp4')
    assert all(test(i,True) for i in range(1,frames+1))
    sp.run(['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-y','-framerate','24','-start_number','1',
            '-i',str(directory/'%04d.png'),'-frames:v',str(frames),'-map','0:v','-an','-c:v','libx264','-preset','slow',
            '-crf','15','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709','-color_primaries','bt709',
            '-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',
            '-metadata','title=A380-841   /   '+title,'-metadata','comment='+comment,
            str(out)],check=True)
    d=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries',
        'stream=width,height,duration,nb_frames,r_frame_rate','-of','json',str(out)]))['streams'][0]
    assert (int(d['nb_frames']),d['width'],d['height'],d['r_frame_rate'])==(frames,W,H,'24/1')
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(out),'-f','null','-'],check=True)
    out.replace(movie)
    print(movie,movie.stat().st_size,d,flush=True)

if __name__=='__main__':
    mode=os.getenv('MODE','all')
    if mode=='encode':encode()
    else:
        batch(posters)
        print('Posters ready',flush=True)
        if mode!='posters':
            for n in range(1,frames+1,budget):
                batch(range(n,min(frames+1,n+budget)))
            encode()
