"""Rebuild moving-service lighting after the stage, apron and web exports.
nice -n 12 .venv/bin/python -B scripts/service_light.py
"""
from pathlib import Path
import argparse, base64, json, os, subprocess, zlib
import exhibit_light as exhibit
import exterior_bounce as exterior
import numpy as np
import cv2

root=Path(__file__).resolve().parents[1]
os.chdir(root)
folder=Path('build/service-light')
tmp=folder/'bake'
tmp.mkdir(exist_ok=True,parents=True)
# First sample in aircraft coordinates, metre spacing, tile corner and shape.
# The same spatial limits are used at every hinge angle.
zones=[
    ((26.2,-8.33,.038),.14,(0,0),(120,120,40)),  # main gear
    ((.10,-2.61,.045),.111,(0,120),(72,48,40)),  # nose gear
    ((-4.1,-3.95,2.38),.146,(72,120),(56,60,40)),  # radome
    ((63.14,-3.74,5.17),.123,(128,120),(72,64,40)),  # APU
]
for i,(x,y,z) in enumerate([(29.94,-25.43,4.504),(22.23,-14.625,3.231),
                             (22.23,14.625,3.231),(29.94,25.43,4.504)]):
    zones.append(((x-.6,y-5.31,z-3.0),.18,(120+60*(i%2),60*(i//2)),(56,60,40)))
poses=['100','0','50']

def layout(key):
    step=1 if key=='100' else 2
    for origin,pitch,tile,dim in zones:
        size=np.asarray(dim)//step
        dx=pitch*(np.asarray(dim)-1)/(size-1)
        offset=np.array([tile[0]//step+120*(key=='50'),tile[1]//step,160*(step-1)])
        yield np.array(origin),dx,offset,size

def prepare(keys):
    # The apron bake already includes accurate sun occlusion on the slabs.
    # Turn its captured exitance into downward-ray emitters for the common
    # path tracer. Keep direct sky, rectangular fixtures and bounces separate.
    exterior.tmp=tmp
    metadata=exhibit.cfg
    stage=metadata['stages']['48']
    deck=metadata['stages']['01']
    assert stage['world']==deck['world']
    exterior.ground(metadata['lamps']['High sun'])
    res=320
    apron=np.fromfile(tmp/'apron','<f2').reshape(1024,1024,4)
    glow=cv2.resize(apron[:,:,:3].astype('f'),(res,res),interpolation=cv2.INTER_AREA)
    pos=np.linspace(-80,80,res+1,dtype='f')
    x,y=np.meshgrid(pos+36,pos)
    g=np.zeros((*x.shape,4),'<f4')
    g[:,:,0]=x; g[:,:,1]=y
    g.view('<u4')[:-1,:-1,3]=len(exhibit.palette)+np.arange(res*res).reshape(res,res)
    g.tofile(tmp/'ground.geo')
    base=np.arange(x.size,dtype='<u4').reshape(x.shape)[:-1,:-1]
    (base[:,:,None]+np.uint32([0,1,res+2,0,res+2,res+1])).tofile(tmp/'ground.idx')
    floor=np.zeros((res*res,8),'<f4')
    floor[:,4:7]=glow.reshape(-1,3)
    # Compartment fixtures and cowl work lights are the only local luminaires
    # in the service volumes. The passenger cabin is sealed from these bays.
    stage['lights']=[n for n in stage['lights'] if n not in deck['lights'] or
                     metadata['lamps'][n]['type']=='SUN' or metadata['lamps'][n]['power']>140]
    lamps=metadata['lamps']
    full={k:lamps[k]['power'] for k in stage['lights']}
    exhibit.steps['48']=.12
    (tmp/'bounds.json').write_text(json.dumps(dict(key='48',lo=[0]*3,hi=[1]*3)))
    for key in keys:
        for name,value in full.items():
            if 'work light' in name:lamps[name]['power']=float(key)*.01*value
        exhibit.prepare(tmp,'48')
        with (tmp/'paint').open('ab') as f:floor.tofile(f)
        for part in ('lamps','rig','paint','sky'):(tmp/part).replace(tmp/(key+'.'+part))
        with (tmp/(key+'.points')).open('wb') as f:
            for index,(origin,pitch,offset,size) in enumerate(layout(key)):
                z,y,x=np.indices(size[::-1],dtype='f')
                q=np.stack((x,y,z),axis=-1)*pitch+origin
                pts=np.zeros((*x.shape,4),'<f4')
                pts[:,:,:,:3]=q
                pts[:,:,:,3]=index
                pts.tofile(f)
        (tmp/(key+".fixtures")).write_bytes((tmp/"100.lamps").read_bytes())

def trace(keys,n):
    prepare(keys)
    subprocess.run(['node','viewer/service-light-geometry.mjs',tmp,*keys],check=True)
    subprocess.run(['xcrun','clang++','-std=c++20','-fobjc-arc','-O3','-Wall','-framework','Foundation',
                    '-framework','Metal','scripts/service_light.mm','-o',tmp/'trace'],check=True)
    for key in keys:subprocess.run([tmp/'trace',tmp,key,str(n if key=='100' else max(64,3*n//4))],check=True)

def quantize(data):
    # Mean energy and chromaticity are independent of normalized SH lobes.
    # Preserve the shape of the dark work bays without sacrificing highlights.
    lum=np.maximum(.00001,data[:,:3]@np.array([.2126,.7152,.0722],dtype='f'))
    unit=np.empty((len(data),16),'f')
    unit[:,0]=np.log2(1+1024*lum)/13
    unit[:,1:3]=data[:,[0,2]]/(lum[:,None]*2)
    unit[:,3]=data[:,3]
    unit[:,4:7]=.5+.25*data[:,4:7]/lum[:,None]
    unit[:,7]=.72*data[:,22]+.28*data[:,23]
    unit[:,8:13]=.5+data[:,8:13]/(4*lum[:,None])
    unit[:,13:16]=.5+data[:,13:16]
    unit[lum<.0002,1:3]=.5
    scale=np.array([255,64,64,128,64,64,64,16,32,32,32,32,32,64,64,64],'f')
    level=np.rint(np.clip(unit,0,1)*scale)*(256/scale)
    return np.minimum(level,255).astype('u1')

def extend(data,w,h,d):
    # A probe inside a solid receives no light. Trilinear filtering of its
    # logarithm leaves false dark speckles on otherwise continuous surfaces.
    # Extend the nearest valid samples one voxel into the solid. Retain the
    # directional moments and all naturally dim, nonzero interior gradients.
    out=data.copy()
    field=data.reshape(d,h,w,28)
    light=field[:,:,:,:3].mean(axis=-1)
    target=out.reshape(d,h,w,28)
    valid=light>.002
    accum=np.zeros_like(field)
    count=np.zeros_like(light)
    for k in range(3):
        a,b=[slice(None)]*3,[slice(None)]*3
        a[k]=slice(None,-1);b[k]=slice(1,None)
        for dest,src in [(tuple(a),tuple(b)),(tuple(b),tuple(a))]:
            use=(light[dest]<.002)&valid[src]
            accum[dest]+=field[src]*use[...,None]
            count[dest]+=use
    good=count>0
    f=(1-light[good]/.002)[:,None]
    target[good]=(1-f)*field[good]+f*accum[good]/count[good,None]
    return out

def pack():
    atlas=np.zeros((240,208,240,4),'u1')
    header=[*atlas.shape[:3][::-1],len(zones)]
    for key in poses:
        data=np.fromfile(tmp/(key+'.field'),'<f4').reshape(-1,28)
        shadow=np.fromfile(tmp/(key+".weights"),"<f4").reshape(-1,4)
        assert len(shadow)==len(data) and np.isfinite(data).all()
        index=0
        for i,(origin,dx,offset,size) in enumerate(layout(key)):
            x,y,z=offset
            w,h,d=size
            stop=index+w*h*d
            block=quantize(extend(data[index:stop],w,h,d)).reshape(d,h,w,4,4)
            atlas[z:z+4*d,y:y+h,x:x+w]=block.transpose(3,0,1,2,4).reshape(4*d,h,w,4)
            if key=='100':header.extend([*origin,1/dx[0],*size,0,x,y,z,0])
            # Pack the four work-lamp visibility channels only near the APU
            # and engines, using spare space at the edges of the atlas.
            masks=np.rint(shadow[index:stop]*31).reshape(d,h,w,4)*255/31
            # The live directional shadow frustum is deliberately small at
            # close quarters. Use a reduced direct-sun field outside it.
            tx,ty=np.asarray(zones[i][2])//2
            sun=data[index:stop,21].reshape(d,h,w)
            if key=='100':sun=sun.reshape(d//2,2,h//2,2,w//2,2).mean(axis=(1,3,5))
            l,m,n=sun.shape
            atlas[ty:ty+m,184:184+l,120+tx:120+tx+n,int(key)//50]=np.rint(
                np.clip(sun.transpose(1,0,2),0,1)*255)
            if i>=3:
                if key=='100':
                    if i==3:atlas[:h,168:168+d,:w]=masks.transpose(1,0,2,3)
                    else:
                        a=(i-4)*56
                        atlas[a:a+w,120:120+h,200:200+d]=masks.transpose(2,1,0,3)
                else:
                    a=64+(i-3)*34
                    b=72 if key=='50' else 0
                    atlas[a:a+h,184:184+d,b:b+w]=masks.transpose(1,0,2,3)
            index=stop
        assert index==len(data)
    # Local lights in the same order as in the trace. Store the physical
    # half axes and radiances for the real-time specular area integrals.
    lights=np.fromfile(tmp/'100.lamps','<f4').reshape(-1,20)[2:]
    assert len(lights)==19
    for row in lights:
        header.extend([*row[:3],0,*np.multiply(row[4:7],.5),0,*np.multiply(row[8:11],.5),0,
                       *np.multiply(row[16:19],row[19]),0])
    # First differences along the X axis keep the spatially smooth SH field
    # compact, including the many identical samples inside opaque bulkheads.
    pixels=atlas.transpose(3,0,1,2).copy()
    pixels[:,:,:,1:]-=pixels[:,:,:,:-1].copy()
    payload=np.asarray(header,'<f4').tobytes()+pixels.tobytes()
    code=base64.b64encode(zlib.compress(payload,6)).decode()
    text='window.aircraftBlock("service-48","'+code+'")'
    temp=tmp/'service-48.js'
    temp.write_text(text)
    (folder/'Atlas').mkdir(exist_ok=True)
    temp.replace(folder/'Atlas'/'service-48.js')
    print('Service lighting',len(text),'bytes encoded,',len(payload),'decoded')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--samples',type=int,default=2048)
    parser.add_argument('--repack',action='store_true')
    args=parser.parse_args()
    if not args.repack:trace(poses,args.samples)
    pack()
