"""Trace secondary light and finite-source coverage inside the open maintenance bays.

The full maintenance scene supplies occluders everywhere. Surface receivers
are assigned to the nearest work area. Each area fits in one WebGL texture.
Use after the apron-light 48 pass and node viewer/cabin-geometry.mjs --study=48.
"""
import argparse,json,os
from pathlib import Path
import numpy as np
import studies as st
import exterior_bounce as apron

out=st.work/'workshop'
regions={
    'gear':([27.4,-7.8,-.08],[42.15,7.8,4.72],None),
    'nose':([-3.4,-3.6,-.08],[7.5,4.15,7.3],None),
    'tail':([63.,-3.54,4.72],[71.2,3.54,10.38],'APU'),
    'e1':([29.,-30.5,1.15],[39.,-20.34,8.2],'E1 '),
    'e2':([21.26,-19.94,.04],[31.26,-9.41,7.3],'E2 '),
    'e3':([21.26,9.41,.04],[31.26,19.94,7.3],'E3 '),
    'e4':([29.,20.34,1.15],[39.,30.5,8.2],'E4 ')
}

def lighting(prefix,shot='48',folder=None):
    s=st.source.meta['stages'][shot]
    folder=folder or out
    lamps=st.source.meta['lamps']
    original=s['lights']
    selected=[a for a in original if lamps[a]['type']=='SUN' or lamps[a]['power']>140]
    if prefix:selected.extend(a for a in original if a.startswith(prefix) and lamps[a]['type']=='AREA')
    sun=next(lamps[a] for a in selected if lamps[a]['type']=='SUN')
    s['lights']=selected
    try:
        # Keep the stage's two major softboxes in their original order.
        # All local worklights are additional primary sources here.
        lights=st.source.lamps(shot,studio=True)
    finally:s['lights']=original
    assert 2<=len(lights)<=6 and (lights[:,0,3]==0).all()
    sky=st.source.meta['sky'][s['world']]
    env=st.cv2.imread(str(st.source.data/sky['file']),-1)
    env=st.cv2.resize(env,(1024,512),interpolation=st.cv2.INTER_AREA)[:,:,::-1]
    env=np.dstack((env,np.ones((512,1024)))).astype('<f2')
    rig=np.array([[*sun['z'],sun['angle']],[*(np.array(sun['rgb'])*sun['power']),sun['power']],
        [sky.get('r',[0,0,0])[2],sky['strength'],0,0],[1,1,1,0],[0,0,0,1],
        [0]*4,[12,0,0,0],[len(lights),0,0,0]],'<f4')
    nbr=np.zeros((1,24,4),'<f4')
    nbr[0,:len(lights),0]=np.arange(len(lights))
    nbr[0,:len(lights),1]=1.
    nbr[0,:len(lights),3]=1./len(lights)
    nbr[0,:,2]=np.cumsum(nbr[0,:,3])
    nbr[0,len(lights)-1:,2]=1.
    if not (folder/'apron').exists():
        apron.tmp=folder
        apron.ground(sun,'' if shot=='01' else '-'+shot)
    pavement=np.fromfile(folder/'apron',dtype='<f2').reshape(1024,1024,4)
    return rig,lights,nbr,env,pavement

def bake(key,rate,opt):
    lo,hi,prefix=regions[key]
    geo=st.geometry('48')[0]
    start=(np.floor(np.array(lo)*rate)-.5)/rate
    dims=np.ceil((hi-start)*rate).astype(int)
    base=out/(key+'-'+str(rate))
    data=base.with_suffix('.points')
    settings=lighting(prefix)
    if not data.exists() or opt.fresh:
        raw=base.with_suffix('.raw')
        st.raster(geo,raw,start,dims,rate)
        points=np.fromfile(raw,'<f4').reshape(-1,8)
        raw.unlink()
        p=points[:,:3]-points[:,4:7]*.00044
        # Leave space for the fade to the broad field along the box boundary.
        keep=np.all((p>start+.001)&(p<start+dims/rate-.001),1)
        if key=='gear':
            keep&=(p[:,2]<4.18)|((p[:,0]>29.)&(p[:,0]<41.)&(np.abs(p[:,1])<4.2))
        if key=='nose':keep&=(p[:,2]<3.92)|(p[:,0]<2.7)
        if key.startswith('e'):
            center=(np.array(lo)+hi)*.5
            keep&=(p[:,2]<center[2]+2.48)
        points=points[keep]
        print(key,'projected',len(points),'probes',flush=True)
        if not opt.count:
            scout=st.calculate(geo,base,points,settings[:4],[64,1,0,3])
            points=points[(scout[:,0]>=.015)|(scout[:,1]>=.06)|(scout[:,2]>.036)]
            points.tofile(data)
    else:points=np.fromfile(data,'<f4').reshape(-1,8)
    sources=len(settings[1])
    texels=np.dot(dims,np.roll(dims,1))+((18+2*sources+7)//8)*len(points)
    print(key,'sites',len(points),'texels',texels,'capacity',round(texels/4096**2,4),flush=True)
    if opt.count:return
    assert texels<=4096**2,(key,rate,texels)
    path=base.with_suffix('.'+str(opt.samples)+'-'+str(opt.bounces)+'-'+str(opt.direct)+'.npy')
    if not path.exists() or opt.fresh:
        values=st.calculate(geo,base,points,settings,[opt.samples,opt.bounces,opt.direct,7])
        np.save(path,values)
    values=np.load(path,mmap_mode='r')
    assert len(values)==len(points)
    return st.pack('48-'+key,start,dims,rate,points,values,opt,sources)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--jobs',required=True,help='One or more areas and sites per metre, e.g. tail:56,gear:26')
    args.add_argument('--samples',type=int,default=3072)
    args.add_argument('--direct',type=int,default=448)
    args.add_argument('--bounces',type=int,default=5)
    args.add_argument('--folder',default='build/exhibit-light/Atlas')
    args.add_argument('--registry',default='workshop.json')
    args.add_argument('--count',action='store_true')
    args.add_argument('--fresh',action='store_true')
    opt=args.parse_args()
    os.environ['A380_LIGHT_TRANSPORT']='study'
    out.mkdir(exist_ok=True,parents=True)
    records={}
    for job in opt.jobs.split(','):
        key,rate=job.split(':')
        info=bake(key,int(rate),opt)
        if not opt.count:
            records['48-'+key]=info
            (st.source.data/opt.registry).write_text(json.dumps(records,indent=2)+'\n')
