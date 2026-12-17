"""Small deterministic stereo synthesizer and mix desk. Times are seconds here."""
from math import pi
import numpy as np
from scipy import signal

SR = 44100
TAU = 2*pi


def clock(length):
    return np.arange(round(length*SR), dtype=np.float32)/SR


def gate(t, sustain, attack, release):
    return (1-np.exp(-t*(4/attack))) * np.exp(-np.maximum(t-sustain, 0)*(5/release))


def filter_audio(x, hz, mode='lowpass', order=2):
    return signal.sosfilt(signal.butter(order, hz, mode, fs=SR, output='sos'), x, axis=-1).astype('f')


def pitch(name):
    if isinstance(name, int):
        return name
    return 12*(1+int(name[-1])) + [0,2,4,5,7,9,11]['CDEFGAB'.index(name[0])] + name.count('#')-name.count('b')


def voice(rng, kind, key, hold, touch):
    f = 440 * 2**((key-69+rng.normal(0, .011))/12)
    tail = dict(pad=2.1, bow=1.5, glass=3.0, pluck=.52, tine=.28, bass=.14, lead=.78)[kind]
    t = clock(hold+tail)
    p = t*(TAU*f)
    if kind == 'tine':
        # Electromagnetic pickup with asymmetric saturation and a loose tine.
        # The inharmonic strike damps faster than the vibrating metal bar.
        decay = (210/f)**.42
        strength = min(1.35, touch*1.25)
        x = np.sin(p+.22*strength*np.sin(p*2.002)*np.exp(-3.3*t))
        x += .23*np.sin(2.001*p+.6)*np.exp(-1.9*t/decay)
        x += .29*strength*np.sin(3.005*p+.27)*np.exp(-2.2*t/decay)
        x += .21*strength*np.sin(5.973*p)*np.exp(-7*t/decay)
        x += .12*np.sin(8.06*p)*np.exp(-14*t)
        x += .075*np.sin(10.16*p+.65)*np.exp(-20*t)
        x += .094*np.sin(2.007*p+.42)*np.exp(-1.28*t)
        x = np.tanh(x*1.18)*np.exp(-.78*t/decay)
        x *= 1+.067*np.sin(4.85*TAU*t+rng.uniform(-pi, pi))
        x += .19*filter_audio(rng.standard_normal(len(t), dtype='f'), 3900)*np.exp(-53*t)
        return x*gate(t,hold,.017,tail)
    if kind in ('pad','bow'):
        bow = kind == 'bow'
        x = np.zeros_like(t)
        phase = rng.random()*TAU
        # Each desk of strings has its own drift, vibrato and moving bow.
        for sign in (-1, 1):
            vib = rng.uniform(4.3,5.6)
            a = p*(1+sign*(.0011 if bow else .0027)) + rng.uniform(-pi,pi)
            a += (.0028 if bow else .0012)*f/vib*np.sin(TAU*vib*t+phase+sign)*(1-np.exp(-2*t))
            a += .0018*f*np.sin(TAU*.38*t+phase+.7*sign)
            for h in range(1, min(int(8800/f), 13 if bow else 6)+1):
                formant = .6+.55*np.exp(-((f*h-670)/440)**2)+.32*np.exp(-((f*h-1800)/620)**2)
                weight = formant/h**1.18 if bow else .85/h**1.6
                x += weight*np.sin(h*a+rng.random()*TAU)
        x *= .61 + .105*np.cos(t*2.71+phase)
        if bow:
            x += .025*filter_audio(rng.standard_normal(len(t),dtype='f'), [750,3400], 'bandpass')
        attack = min(hold*.65, .56 if bow else 1.65)
        return x*gate(t,hold,attack,tail)
    if kind == 'bass':
        a = p-.6*np.exp(-t*36)
        x = np.sin(a) + .27*np.sin(a*2.001)*np.exp(-1.8*t)+.13*np.sin(3*a)*np.exp(-4*t)
        return np.tanh(x*1.35)*np.exp(-.33*t)*gate(t,hold,.031,tail)
    if kind == 'glass':
        x = np.sin(p+.15*np.sin(2.004*p)*np.exp(-2*t))
        x += .25*np.sin(2.009*p+.3)*np.exp(-2.1*t)
        x += .19*np.sin(3.974*p)*np.exp(-3.2*t)+.17*np.sin(5.145*p)*np.exp(-4*t)
        x += .12*np.sin(8.2*p)*np.exp(-6*t)+.062*np.sin(11.04*p)*np.exp(-9*t)
        return x*np.exp(-1.12*t)*gate(t,hold,.034,tail)
    if kind == 'pluck':
        x = np.zeros_like(t)
        for h in range(1, min(int(10500/f),14)+1):
            x += np.sin(h*p*(1+.00004*h*h)+.17*h)*np.sin(.73*h)/h**.87*np.exp(-(1.8+h*1.35)*t)
        return x*gate(t,hold,.008,tail)
    # A softly filtered, chorused pulse with slight pitch scoop.
    a = p+.33*np.exp(-19*t)+.001*f*np.sin(32*t)
    x = np.zeros_like(t)
    for h in range(1, min(9, int(9000/f))+1):
        x += np.sin(h*1.13)/h**1.33*(np.sin(h*a)+.46*np.sin(h*a*1.003)) * np.exp(-h*t*.96)
    return x*gate(t,hold,.042,tail)


def kit(rng, kind):
    t = clock(.64)
    n = rng.standard_normal(len(t),dtype='f')
    if kind=='kick':
        x = np.sin(TAU*(51*t-1.11*np.exp(-32*t)-.19*np.exp(-140*t)))
        return (x*np.exp(-9.8*t)+.28*np.sin(TAU*104*t)*np.exp(-22*t)+.16*n*np.exp(-235*t))*gate(t,.33,.007,.16)
    if kind=='rim':
        x = np.sin(TAU*311*t)+.75*np.sin(TAU*445*t)+.45*np.sin(TAU*1032*t)
        return (x*np.exp(-52*t)+1.2*filter_audio(n,[950,7200],'bandpass')*np.exp(-29*t))*gate(t,.24,.003,.12)
    if kind=='snap':
        x = filter_audio(n,[1150,7700],'bandpass')
        smack = sum(np.where(t>=d,np.exp(-135*(t-d)),0) for d in (0,.009,.021))
        return 1.15*x*(smack+.78*np.exp(-16*t))+.3*np.sin(TAU*202*t)*np.exp(-21*t)
    x = filter_audio(n,[5700,13400],'bandpass')
    return x*np.exp(-t*(18 if kind=='sweep' else 55))*gate(t,.21,.068 if kind=='sweep' else .008,.3)


def room(rng, src, rt):
    t = clock(rt)
    out = []
    for side in (-1,1):
        ir = rng.standard_normal(len(t), dtype='f')
        ir *= np.exp(-6.91*t/rt) * gate(np.maximum(t-.026,0),rt,.12,1)
        ir = filter_audio(ir,[170,6100],'bandpass')
        ir /= np.linalg.norm(ir)
        for ms, level in [(29,.24),(43,.20),(62,.18),(79,.14)]:
            ir[round(SR*(ms+side*rng.uniform(-4,4))*.001)] += level
        out.append(signal.oaconvolve(src,ir)[:len(src)])
    return np.array(out)


class Studio:
    def __init__(self, track, bpm, bars, beats=4, tail=6):
        self.rng = np.random.default_rng(20261215+track)
        self.track = track
        self.beat = 60/bpm
        self.beats = beats
        self.bars = bars
        self.length = bars*beats*self.beat+tail
        self.n = round(self.length*SR)
        self.music,self.drums = [np.zeros((2,self.n),dtype='f') for _ in range(2)]
        self.hall,self.echo = [np.zeros(self.n,dtype='f') for _ in range(2)]
        self.duck = np.ones(self.n,dtype='f')

    def at(self, bar, beat, jitter):
        return round(SR*(.16+(bar*self.beats+beat)*self.beat+self.rng.normal(0,jitter)))

    def mix(self, start, x, pan, send, echo, drum=False):
        stop = min(self.n,start+len(x))
        if start>=stop:
            return
        x = x[:stop-start]
        bus = self.drums if drum else self.music
        bus[0,start:stop] += x*np.sqrt(1-pan)
        bus[1,start:stop] += x*np.sqrt(1+pan)
        self.hall[start:stop] += send*x
        self.echo[start:stop] += echo*x

    def note(self, bar, beat, kind, name, hold, level, pan=0, send=.18, echo=0, jitter=.008):
        start = self.at(bar,beat,jitter)
        amp = level*self.rng.uniform(.945,1.055)
        x = voice(self.rng,kind,pitch(name),hold*self.beat,amp)
        self.mix(start, x*amp, pan, send, echo)

    def chord(self, bar, beat, kind, keys, hold, level, spread=.56, roll=.014, send=.2):
        for i,k in enumerate(keys):
            pan = spread*(2*i/(len(keys)-1)-1)
            self.note(bar,beat+i*roll,kind,k,hold,level,pan,send)

    def drums_at(self, bar, beat, kind, level, pan=0, send=.09, duck=0):
        start = self.at(bar,beat,.002 if kind=='kick' else .007)
        self.mix(start,kit(self.rng,kind)*level,pan,send,0,True)
        if duck:
            t = clock(.38)
            self.duck[start:start+len(t)] *= 1-duck*gate(t,.014,.006,.35)

    def swell(self, bar, length, level):
        t = clock(length*self.beat)
        x = filter_audio(self.rng.standard_normal(len(t), dtype='f'),[660,4800],'bandpass')
        self.mix(self.at(bar,0,0), x*level*np.sin(pi*t/t[-1])**3,.28,.66,0)

    def finish(self, rt, delay, fade):
        for i, vol in enumerate((.66,.35,.21,.12,.07)):
            d = round((i+1)*self.beat*delay*SR)
            pulse = filter_audio(self.echo[:-d],[240,5400-i*690],'bandpass')*vol
            self.music[i%2,d:] += pulse
            self.music[1-i%2,d:] += .36*pulse
            self.hall[d:] += .29*pulse
        self.music += room(self.rng,self.hall,rt)
        x = self.music*self.duck+self.drums
        if self.track==1:
            # Give the tine piano a slow, subtle, stereo amplifier chorus.
            lead = filter_audio(x,[200,6100],'bandpass')
            frames = np.arange(self.n)
            lfo = np.sin(frames*(TAU*.62/SR))
            for side, sign in enumerate((-1,1)):
                tap = frames-SR*(.018+sign*.00176*lfo)
                x[side] += .23*np.interp(tap,frames,lead[1-side])
            x += .29*filter_audio(x,1850,'highpass',1)
        if self.track==2:
            x += .46*filter_audio(x,3750,'highpass',1)
        x = filter_audio(x,29,'highpass')
        # Gentle bus glue with stereo-linked gain. Preserve transients.
        peak = np.maximum(abs(x[0]),abs(x[1]))
        env = signal.lfilter([.0015],[1,-.9985],peak).astype('f')
        gain = np.minimum(1, (.66/(env+1e-6))**.35)
        x *= signal.lfilter([.00031],[1,-.99969],gain).astype('f')
        intro,outro = round(SR*fade),round(SR*4.25)
        x[:,:intro] *= np.sin(np.linspace(0,pi/2,intro))**2
        x[:,-outro:] *= np.cos(np.linspace(0,pi/2,outro))**2
        return np.ascontiguousarray(x.T)
