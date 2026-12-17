"""Build the seatback media from the original A380 films and cabin scores."""
from pathlib import Path
import subprocess as sp
import sys
import json

import numpy as np
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from summit import summit

root=Path(__file__).resolve().parents[2]
work=root/'build/skyway'
out=work/'entertainment'
out.mkdir(parents=True,exist_ok=True)
clean=root/'qa/skyway/review-7/seat-movie/Explore.mp4'
boarding=work/'landing-6/site/A380 - Cabin walk.mp4'
rng=np.random.default_rng(388)


def sleeve(i):
    # Three related pressings in the colours of the sky at different hours.
    n=1024
    y,x=np.mgrid[0:n,0:n]/n
    top,bot,sun,land=[
        ('100f36','d85752','ffdaa3','311636'),
        ('081332','11a8bc','cfffe9','07314c'),
        ('754f84','ffbf79','fff6cf','482942')][i]
    def rgb(h):
        return np.array([int(h[j:j+2],16) for j in (0,2,4)])
    base=rgb(top)+(rgb(bot)-rgb(top))*y[:,:,None]**(.72+i*.2)
    light=rgb(sun)
    d=np.hypot(x-[.61,.39,.62][i],y-[.46,.333,.39][i])
    halo=(.25*np.exp(-d*4))[:,:,None]
    base=(base*(1-halo)+light*halo)
    v=d<[.226,.112,.166][i]
    base[v]=light*(1-.18*y[v,None])
    a=Image.fromarray(base.astype('uint8'))
    draw=ImageDraw.Draw(a,'RGBA')
    if i==0:
        for j in range(18):
            r=165+j*9
            draw.ellipse((624-r,471-r,624+r,471+r),outline=(255,209,165,90),width=2)
        for j in range(170):
            xj=int(rng.uniform(0,n)); yj=int(rng.uniform(0,400))
            draw.ellipse((xj,yj,xj+2,yj+2),fill=(255,249,230,135))
    if i==1:
        for j in range(76):
            xx=np.linspace(0,1.04,200)
            yy=.215+.159*np.sin(xx*5+j*.011)+.13*np.cos(xx*8+j*.04)-.0023*j
            draw.line([(int(n*u),int(n*v)) for u,v in zip(xx,yy)],fill=(90,235,222,round(75*(1-j/76))),width=2)
    if i==2:
        for j in range(9):
            y1=int(n*(.19+j*.028))
            draw.polygon([(-20,y1),(695,y1-185),(0,y1+4)],fill=(255,231,211,91))
    xx=x[0]
    for j in range(7):
        sill=.572+.055*j+.042*np.cos(8*xx+.6*j)+.032*np.sin(23*xx+j*.7)
        for q in [14,29,81,184,376]:
            sill+=np.interp(xx,np.linspace(0,1,q),rng.normal(size=q))*.070/(q/14)**.79
        floor=(rgb(land)*(.8-.5*j/7)+rgb(bot)*(.5-.48*j/6)).astype(int)
        draw.polygon([(k,int(n*v)) for k,v in enumerate(sill)]+[(n,n),(0,n)],fill=tuple(floor))
    if i==2:
        draw.polygon([(700,520),(651,925),(940,925)],fill=(236,155,117,69))
        for j in range(23):
            dy=(j/22)**1.86
            for sign in (-1,1):
                u=700+dy*(94+sign*126)
                v=520+dy*433
                r=2+dy*5
                draw.ellipse((u-r,v-r,u+r,v+r),fill=(255,218,156,217))
    dust=rng.normal(0,4,(n,n,1))
    return Image.fromarray(np.uint8(np.clip(np.array(a)+dust,0,255)))


def film(name,source,track,cue):
    seconds=float(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=duration','-of','default=noprint_wrappers=1:nokey=1',source]).splitlines()[0])
    song=out/f'track-{track}.m4a'
    file=out/f'{name}.mp4'
    print(name,seconds,flush=True)
    if file.exists() and file.stat().st_mtime>max(p.stat().st_mtime for p in (song,source,Path(__file__))):
        return
    # Keep the source framing and exact film cadence. Do not fetch a whole
    # second track while streaming a short on a mobile connection.
    tmp=file.with_suffix('.next.mp4')
    sp.run(['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y',
        '-threads','3','-i',source,'-ss',str(cue),'-i',song,
        '-map','0:v:0','-map','1:a:0','-map_chapters','-1','-map_metadata','-1',
        '-vf','scale=-2:720:flags=lanczos,setsar=1,format=yuv420p',
        '-threads','4','-c:v','libx264','-preset','medium','-crf','20','-g','48',
        '-maxrate','5M','-bufsize','8M','-profile:v','high','-level','4.0',
        '-t',str(seconds),'-c:a','aac','-b:a','144k','-af',
        f'volume=-1.5dB,afade=in:st=0:d=0.65,afade=out:st={seconds-2.0}:d=1.96',
        '-movflags','+faststart',tmp],check=True)
    tmp.replace(file)


def main():
    if '--walk' in sys.argv:
        film('walk',boarding,1,0)
        return
    if '--flight' in sys.argv:
        film('flight',clean,2,44.7)
        return
    summit(rng).save(out/'alps.webp',quality=92)
    for i in range(3):
        cover=ImageOps.fit(sleeve(i),(640,640),method=Image.Resampling.LANCZOS)
        cover.save(out/f'cover-{i+1}.webp',quality=91)
    if '--art' in sys.argv:
        return
    films=json.loads((work/'cinema/index.json').read_text())['films']
    cues={'assembly':(2,21.1),'departure':(3,0),'motion':(3,19.2),'walk':(1,0)}
    for entry in films:
        source=boarding if entry['id']=='walk' else work/entry['file']
        film(entry['id'],source,*cues[entry['id']])
    film('flight',clean,2,44.7)


if __name__=='__main__':
    main()
