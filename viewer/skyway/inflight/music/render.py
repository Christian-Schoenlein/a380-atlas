"""Render, master and encode the original A380 music library."""
import json
from pathlib import Path
import subprocess as sp
import sys
import numpy as np
from studio import SR
import scores

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / 'build/skyway/entertainment'
QA = ROOT / 'qa/skyway/v2-music'
PCM = ['-f','f32le','-ar',str(SR),'-ac','2','-i','pipe:0']


def meter(path=None, data=None):
    cmd = ['ffmpeg','-hide_banner','-nostats',*(['-i',str(path)] if path else PCM),
           '-af','loudnorm=I=-17:TP=-1.5:LRA=11:print_format=json','-f','null','-']
    log = sp.run(cmd,input=data,stderr=sp.PIPE,check=True).stderr.decode()
    stats = json.loads(log[log.rindex('{'):log.rindex('}')+1])
    return {k[6:]:float(v) for k,v in stats.items() if k.startswith('input_')}


def render(idx):
    title = scores.TITLES[idx-1]
    audio = getattr(scores,title.lower().replace(' ','_'))()
    # Linear gain first. A short lookahead only catches exceptional peaks.
    raw = meter(data=audio.tobytes())
    audio *= 10**((-17-raw['i'])/20)
    from scipy import ndimage, signal
    peak = ndimage.maximum_filter1d(np.max(abs(audio),axis=1),int(.012*SR))
    gain = np.minimum(1,.795/(peak+1e-8))
    audio *= signal.lfilter([.005],[1,-.995],gain)[:,None]
    target = OUT / f'track-{idx}.m4a'
    # Native AAC rate control can overshoot by several percent. Correct
    # against measured stream rate, always encoding from the float master.
    candidate = QA / target.name
    cmd = ['ffprobe','-v','error','-select_streams','a:0','-show_entries',
           'stream=codec_name,profile,sample_rate,channels,bit_rate,duration','-of','json',str(candidate)]
    rate, best = 160000, float('inf')
    for _ in range(3):
        sp.run(['ffmpeg','-y','-loglevel','error',*PCM,'-c:a','aac','-profile:a','aac_low','-b:a',str(rate),
                '-movflags','+faststart','-metadata','title='+title,'-metadata','album=A380 Flight',
                '-metadata',f'track={idx}/3',str(candidate)],input=audio.tobytes(),check=True)
        probe = json.loads(sp.check_output(cmd))['streams'][0]
        diff = 160000-int(probe['bit_rate'])
        if abs(diff)<best:
            best, stream, data = abs(diff), probe, candidate.read_bytes()
        if best<1000:
            break
        rate += diff
    assert data.index(b'moov') < data.index(b'mdat')
    candidate.write_bytes(data)
    candidate.replace(target)
    assert stream['profile']=='LC' and stream['channels']==2 and 90<=float(stream['duration'])<=150
    stats = {'title':title,'bytes':len(data),'faststart':True,**stream,**meter(target),
             'limiter_fraction':float(np.mean(gain<1))}
    (QA/f'track-{idx}.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats,flush=True)


if __name__=='__main__':
    QA.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    for index in map(int,sys.argv[1:] or (1,2,3)):
        render(index)
