"""Decode every frame and compare samples with the actual Cycles stills."""
from pathlib import Path
import math,sys,os,json,subprocess
import numpy as np
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parents[1]
os.chdir(root)
jobs={'Assembly':(384,'display-loop'),'In motion':(1320,'reel'),'Cabin walk':(2301,'walk-reel'),'Departure':(576,'climb-reel')}
def inspect(key):
    count,directory=jobs[key]
    file=Path('output')/('A380 - '+key+'.mp4')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries',
        'stream=codec_name,width,height,nb_frames,duration,r_frame_rate,pix_fmt:chapter=start_time,end_time:chapter_tags=title','-of','json',file]))
    movie=info['streams'][0]
    assert int(movie['nb_frames'])==count and abs(float(movie['duration'])-count/24)<.0001
    assert (movie['width'],movie['height'],movie['r_frame_rate'])==(1920,1104,'24/1')
    assert (movie['codec_name'],movie['pix_fmt'])==('h264','yuv420p')
    if key=='Cabin walk':assert len(info['chapters'])==14
    w,h=320,184
    sub=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-i',file,
       '-map','0:v:0','-an','-vf',f'scale={w}:{h}:flags=area','-pix_fmt','rgb24','-fps_mode','passthrough',
       '-f','rawvideo','-'],stdout=subprocess.PIPE)
    sheet=Image.new('RGB',(4*w,4*(h+17)),'#1c344b')
    draw=ImageDraw.Draw(sheet)
    samples=list(map(int,np.rint(np.linspace(1,count,16))))
    mean=[];signal=[];changes=[];comparison=[];last=None
    for i in range(1,count+1):
        block=sub.stdout.read(w*h*3)
        assert len(block)==w*h*3,(i,len(block))
        m=np.frombuffer(block,'u1').reshape((h,w,3)).astype('f')
        if last is not None:changes.append((float(abs(m-last).mean()),i))
        last=m
        Y=m@np.array([.2126,.7152,.0722],dtype='f')
        signal.append((float(Y.std()),i));mean.append((float(Y.mean()),i))
        if i in samples:
            j=samples.index(i);x,y=j%4*w,j//4*(h+17)
            sheet.paste(Image.frombytes('RGB',(w,h),block),(x,y))
            draw.text((x+3,y+h+1),f'{i:04d}    {(i-1)/24:05.2f}s',fill='white')
        ref=Path('build')/directory/f'{i:04d}.png'
        if ref.is_file()and(i in samples or not(i-1)%48 or i==count):
            with Image.open(ref)as im:
                source=np.asarray(im.convert('RGB').resize((w,h),Image.Resampling.BOX),dtype='f')
            comparison.append((float(np.abs(source-m).mean()),i))
    assert not sub.stdout.read(1) and sub.wait()==0
    assert min(signal)[0]>2 and min(mean)[0]>3 and max(mean)[0]<252
    assert len(comparison)>=8 and max(comparison)[0]<5.5,max(comparison)
    qa=dict(file=str(file),stream=movie,decoded=count,chapters=info.get('chapters',[]),image_checks=len(comparison),
        maximum_image_mae=max(comparison),least_contrast=min(signal),darkest=min(mean),brightest=max(mean),changes=sorted(changes,reverse=True)[:10])
    sheet.save('qa/frames-'+key+'.jpg',quality=92)
    dest=Path('output/Checks');dest.mkdir(exist_ok=True,parents=True)
    (dest/('Departure film.json' if key=='Departure' else key+'.json')).write_text(json.dumps(qa,indent=2,ensure_ascii=False)+'\n')
    print(key,count,'decoded.',len(comparison),'reference checks. Worst mean error',max(comparison),'largest cut',max(changes),flush=True)
for k in sys.argv[1:] or jobs:inspect(k)
