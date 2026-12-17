"""Resample the Light edition's local incoming radiance in the aircraft frame.

Store one diffuse lighting sample at each vertex. View-dependent response,
the sun and reflections are left to the live viewer. This allows breathing
room for mobile GPUs during the moving cut and assembly.
"""
import numpy as np
from source import lights,raw

class Bounce:
    def __init__(self):
        bytes_ = raw("bounce-25")
        h = np.frombuffer(bytes_,"<f4",32)
        w,y,d = h[:3].astype(int)
        self.volume = np.frombuffer(bytes_,"B",offset=128).reshape(4,d,y,w).transpose(1,2,3,0).copy()
        self.start,self.units,self.bounds,self.table = h[4:7],h[7],h[8:11],h[12:].reshape(5,4)
        self.sky = np.asarray(lights["sky"]["twilight"]["diffuse"],"f")*lights["stages"]["25"]["energy"]

    def sky_colour(self,n):
        x,y,z = n.T
        return np.maximum(.006, np.stack([np.ones_like(x),x,y,z,x*y,y*z,z*x,x*x-y*y,3*z*z-1],axis=1) @ self.sky)

    def evaluate(self,p,n):
        fallback = self.sky_colour(n)
        pos = (p-self.start)/self.units + n*.98
        pos[:,2] = np.maximum(-self.start[2]/self.units,pos[:,2])
        cell = np.floor(pos*.25).astype('i')
        live = ((cell>=0)&(cell<self.bounds)).all(axis=1)
        tile = self.volume[tuple(np.where(live[:,None],cell,0).T[::-1])]
        live &= tile[:,3] > 127
        if not live.any():
            return fallback
        at = np.asarray(tile[live,:3],"f")*[5,5,25]+[0,0,self.bounds[2]]+pos[live]-4*cell[live]
        i = np.floor(at).astype("i")
        t = (at-i).astype("f")
        rgb = np.zeros((len(i),5,4),"f")
        levels = np.arange(0,25,5)
        for corner in range(8):
            signs = np.array([corner&1,(corner>>1)&1,corner>>2])
            weights = np.prod(np.where(signs,t,1-t),axis=1)
            u,v,w = (i+signs).T
            values = self.volume[w[:,None]+levels,v[:,None],u[:,None]]
            rgb += values*weights[:,None,None]
        rgb[:,0] *= self.table[0]/255
        rgb[:,1:] -= 128
        rgb[:,1:] *= self.table[1:]/127
        m,x,y,z,a = rgb.transpose(1,0,2)
        col = m[:,:3]/np.maximum(.00001,m[:,:3] @ np.array([.2126,.7152,.0722],"f"))[:,None]
        u,v,w = n[live].T
        aux = x[:,3]*u*v+y[:,3]*v*w+z[:,3]*w*u + a[:,0]*(u*u-v*v)+a[:,1]*(3*w*w-1)
        e = m[:,:3]+u[:,None]*x[:,:3]+v[:,None]*y[:,:3]+w[:,None]*z[:,:3]+aux[:,None]*col
        # Cell coverage is the fourth channel of the unscaled fifth volume.
        coverage = (a[:,3]*127+128)/255
        e /= np.maximum(.05,coverage)[:,None]
        s = np.clip(coverage/.04,0,1)
        s *= s*(3-2*s)
        prior = fallback[live]
        fallback[live] += (np.maximum(e,.065*prior)-prior)*s[:,None]
        return fallback
