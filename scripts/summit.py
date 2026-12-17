"""Alpine dawn painted for both the physical seat monitor and the interactive UI."""
from math import sin
import numpy as np
from PIL import Image


def summit(rng):
    # Sunrise over a procedurally generated, layered alpine skyline
    w,h=1536,864
    y,x=np.mgrid[0:h,0:w]; t=y/h
    sky=np.stack([np.interp(t,[0,.28,.51,.63,1],p) for p in ([13,37,206,251,90],[36,82,149,186,110],[80,152,158,142,150])],axis=2)
    r=np.hypot((x-1150),(y-490))
    sky+=np.exp(-r[:,:,None]/190)*np.array([164,110,36])
    sky+=np.exp(-r[:,:,None]/48)*np.array([100,130,120])
    for k in range(8):
        profile=np.zeros(w)
        for freq in [6,12,24,48,96,192,384,768]:
            profile+=np.interp(np.arange(w),np.linspace(0,w,freq),rng.normal(size=freq))*(200/freq**.79)
        ridge=(451+k*45+profile+48*np.sin(x[0]/210+k/2)).astype(int)
        edge=y-ridge
        mask=edge>0
        drift=np.clip(x-.48*np.maximum(0,edge)+6*sin(k)*np.sin(x/81+y/33)+2*np.sin(x/7-y/13),0,w-1).astype(int)
        slope=np.gradient(np.convolve(np.pad(ridge,6,mode='edge'),np.ones(13)/13,mode='valid'))
        albedo=np.clip(.23+.35*slope[drift],0,1)*np.exp(-np.maximum(0,edge)/45)
        albedo+=np.clip(edge/150,0,1)*.52
        albedo*=1-k*.10
        rock=np.array([85,105,143])-k*np.array([11,12,12])+albedo[:,:,None]*np.array([83,53,21])
        sky[mask]=rock[mask]
    sky+=rng.normal(0,1.9,(h,w,1))
    return Image.fromarray(np.uint8(np.clip(sky,0,255)))
