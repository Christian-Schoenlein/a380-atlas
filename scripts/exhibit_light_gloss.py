"""Surface captures for the swept, moving engine stages."""
import ast,math
from pathlib import Path
import numpy as np

N=16
U,V,A=3,4,16
def modules():
    # Keep one authoritative description of the stage rows in the model.
    src=ast.parse(Path('src/trent.py').read_text())
    line=next(node for node in src.body if isinstance(node,ast.Assign) and getattr(node.targets[0],'id',None)=='mods')
    for mod in line.value.elts:
        hot=ast.literal_eval(mod.args[3])
        x,inside,outside,counts=map(ast.literal_eval,mod.args[4:8])
        for i,n in enumerate(counts):
            d=x[i+1]-x[i]
            u=.721 if hot else .253
            r=inside[i]+u*(inside[i+1]-inside[i])-.0021
            R=outside[i]+u*(outside[i+1]-outside[i])-.0027
            yield x[i]+u*d,.397*d,r,R,n,hot,(inside[i+1]-inside[i])*.397,(outside[i+1]-outside[i])*.397
def rotors():
    # Seed opposing rays at each chord/span site. The first intersection
    # pins a capture to one actual side of a blade, including its thickness.
    points=[]
    for x,chord,r,R,n,hot,dr,dR in modules():
        for side in (-1,1):
            for j in range(A):
                theta=-.5*np.pi+2*np.pi*(int((j+.5)*n/A)+.5)/n
                c,s=np.cos(theta),np.sin(theta)
                for v in np.linspace(.075,.925,V):
                    for u in np.linspace(.12,.88,U):
                        cut=1-(.161 if hot else .273)*v+.048*np.sin(np.pi*v)
                        t=(u-.5)*cut+(.049 if hot else .078)*(v*v-.32)+.03*np.sin(np.pi*v)
                        span=(1-v)*(r+dr*t)+v*(R+dR*t)
                        start=side*.45*span*2*np.pi/n
                        points.append([x+chord*t,span*c-s*start,span*s+c*start,2*abs(start),0,s*side,-c*side,.27 if hot else .245])
    return np.array(points,dtype='f')

def pack_rotors(tmp,source):
    d,h,w=source.shape[:3]
    assert len(list(modules()))==21 and h>=180
    field=np.fromfile(tmp/'gloss','f').reshape(-1,U,N,N,4)
    assert np.isfinite(field).all() and np.all(field[...,3]==1)
    # Store chord samples along Z for hardware interpolation. Span and
    # rotor phase are interpolated explicitly in the fragment shader.
    cols=4;rows=11
    slices=math.ceil(len(field)/(cols*rows))
    atlas=np.zeros((max(d,slices*U),h,w+N*cols,4),'B')
    atlas[:d,:,:w]=source
    hdr=field[...,:3]
    m=hdr.mean(axis=-1,keepdims=True)
    pixels=np.empty_like(field,dtype='B')
    pixels[...,0]=np.clip(np.rint(np.log2(1+m[...,0]*32)*24),0,255)
    # Log luminance and two chroma differences in the same RGBA field.
    colour=hdr/(m+.000001)
    pixels[...,1]=np.clip(24+np.rint((colour[...,0]-colour[...,2])*9),0,48)
    pixels[...,2]=np.clip(16+np.rint((colour[...,1]-1)*32),0,32)
    pixels[...,3]=0
    for i,block in enumerate(pixels):
        x=w+(i%cols)*N;y=(i//cols%rows)*N;z=(i//(cols*rows))*U
        atlas[z:z+U,y:y+N,x:x+N]=block
    params=np.zeros((4096,4),'B')
    for idx,(mid,chord,r,R,n,hot,dr,dR) in enumerate(modules()):
        p=(2+(np.arange(4096)+.5)/1024-mid)/chord
        valid=np.abs(p)<.59
        params[valid,0]=idx+1
        params[valid,1]=np.rint((.5+p[valid]/1.25)*255)
        params[valid,2]=np.rint((r+dr*p[valid])*255)
        params[valid,3]=np.rint((R+dR*p[valid])*255)
    atlas[:16,176:180,w:]=params.reshape(16,4,64,4)
    return atlas
