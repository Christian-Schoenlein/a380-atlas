"""Measure decoded AAC in addition to the container and loudness checks in render.py."""
import json
import hashlib
import subprocess as sp
import numpy as np
from scipy import signal
from render import QA,OUT,SR,meter

def db(x):
    return round(10*np.log10(max(1e-14,float(x))),2)

def audit(idx):
    track = OUT/f'track-{idx}.m4a'
    data = track.read_bytes()
    source = sp.check_output(['ffmpeg','-v','error','-i',str(track),'-f','f32le','pipe:1'])
    x = np.frombuffer(source,dtype='f').reshape(-1,2)
    assert np.isfinite(x).all()
    mid = x.mean(axis=1)
    side = (x[:,0]-x[:,1])*.5
    power = (x*x).mean()
    freqs,spectrum = signal.welch(mid,SR,nperseg=8192)
    bands = [0,45,130,320,1000,3000,6000,12000,22050]
    energy = [db(spectrum[(freqs>=a)&(freqs<b)].sum()/spectrum.sum()) for a,b in zip(bands,bands[1:])]
    rms = [db((x[i:i+SR]**2).mean()) for i in range(0,len(x),SR)]
    stats = dict(sha256=hashlib.sha256(data).hexdigest(),
                 correlation=round(np.corrcoef(x.T)[0,1],3),
                 sides_db=db((side*side).mean()/power),mono_loss_db=db((mid*mid).mean()/power),
                 first_100ms=db((x[:SR//10]**2).mean()),last_100ms=db((x[-SR//10:]**2).mean()),
                 peak_db=db(np.max(x*x)),rms_db=db(power),
                 l_r_db=db((x[:,0]**2).mean()/(x[:,1]**2).mean()),
                 hz_edges=bands,power_db=energy, **meter(track))
    print(idx,stats)
    assert stats['first_100ms']<-55 and stats['last_100ms']<-55
    assert -18<stats['i']<-16 and stats['tp']<-1.5
    assert stats['mono_loss_db']>-3 and abs(stats['l_r_db'])<1.6
    stats['per_second_rms_db']=rms
    (QA/f'audit-{idx}.json').write_text(json.dumps(stats,indent=2)+'\n')

if __name__=='__main__':
    for i in (1,2,3):
        audit(i)
