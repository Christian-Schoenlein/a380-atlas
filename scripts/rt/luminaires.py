"""Spatially varying visibility of the cabin's actual area lights.

The strongest four sources are assigned non-overlapping texture channels
where possible. Each channel stores a light number and its visible fraction.
A single grid supports every sky and viewpoint for a given layout.
"""
from pathlib import Path
import numpy as np
import sys, json, argparse, zlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cabin_light import work, data, grid, trace, rig, source, lamps
from web_light import publish

def sample(part,step,n,again=False):
    base='beds' if part=='beds' else 'cabin'
    which={'cabin':'01','boarding':'19','beds':'46'}[part]
    tag=f'strips-{part}-{round(10000*step)}-{n}'
    cfg,points=grid(base,step)
    raw=work/(tag+'.samples')
    if not raw.is_file() or again:
        if not sys.platform.startswith('linux'):raise RuntimeError('Trace the lamp grid with the Linux Vulkan build')
        rig(which,points,tag,n,0,0,kind=5)
        trace(source(beds=part=='beds',boarding=part=='boarding'),[tag])
    values=np.memmap(raw,mode='r',dtype='<f4').reshape(len(points),20)
    assert np.isfinite(values).all()
    ids=values[:,:4].astype('i')
    assert ids.max()<=len(lamps(which)) and ids.min()>=0 and np.all(values[:,4:8]<=1.0001)
    weights=values[:,8:12]
    assert np.all(np.diff(weights,axis=1)<.00001)
    total=values[:,12]
    useful=total>.0001
    ratio=(weights[useful].sum(1)/total[useful]).clip(0,1)
    covered=(weights>0).sum(axis=1)
    print(tag,len(ids),'sites',int(useful.sum()),'illuminated',np.bincount(covered),
          'weights',np.quantile(ratio,[.1,.5,.9]).round(4),flush=True)
    return cfg,points[:,3].astype('i'),which,ids,values[:,4:8],weights,tag

def assign(ids,energy,n,channels=4):
    # Prefer different channels for emitters which illuminate the same
    # volume. A deterministic weighted graph colouring reduces changes of
    # identity at cell boundaries while preserving dominant contributions.
    assert 1<=channels<=4
    conflicts=np.zeros((n+1,n+1))
    for j in range(3):
        for k in range(j+1,4):
            addr=ids[:,j]*(n+1)+ids[:,k]
            loss=np.minimum(energy[:,k],6.)
            conflicts+=np.bincount(addr,loss,minlength=(n+1)**2).reshape(n+1,n+1)
    pairs=conflicts+conflicts.T
    best,minimum=None,1.e20
    rng=np.random.default_rng(380)
    order=pairs.sum(1)
    for it in range(6):
        group=np.full(n+1,5,dtype='i')
        for turn in range(3):
            for i in np.argsort(-order*(rng.uniform(.5,1.5,n+1) if it else 1)):
                if not i:continue
                costs=np.bincount(group,weights=pairs[i],minlength=6)[:channels]
                group[i]=costs.argmin()
        score=pairs[group[:,None]==group].sum()
        if score<minimum:minimum=score;best=group.copy()
    return best

def night_source(obj,night):
    match=np.flatnonzero(np.max(np.abs(night[:,:4]-obj[:4]),axis=(1,2))<.0002)
    return int(match[0]) if len(match) else None

def table(lights,night):
    # Signed axes with sub-millimetre resolution. Positions use the same
    # 1024 units/metre as the near-field visibility records.
    a=np.zeros((len(lights),8,4),'u1')
    def split(slot,x):
        words=np.clip(np.rint(x),0,65535).astype('u2')
        a[:,slot,:3]=words&255
        a[:,slot+1,:3]=words>>8
    split(0,(lights[:,0,:3]+[0.,5.,0.])*1024.)
    k=np.where(lights[:,0,3]==1.,np.sqrt(np.pi)*.25,.5)
    split(2,32768+8192.*k[:,None]*lights[:,1,:3])
    split(4,32768+8192.*k[:,None]*lights[:,2,:3])
    for i,r in enumerate(lights):
        area=4*k[i]**2*r[1,3]*r[2,3]
        # Night adds individual reading lamps ahead of some strip IDs.
        index=night_source(r,night)
        a[i,0,3]=0 if index is None else index+1
        for j,q in enumerate([r,None if index is None else night[index]]):
            if q is None or area<1.e-7:continue
            rgb=q[4,:3]*q[5,3]/(np.pi*area)
            a[i,j+6,:3]=np.clip(np.rint(np.log2(1.+rgb*64.)*(255./16.)),0,255)
    return a

def encode(part,cfg,idx,which,ids,vis,energy,tag):
    from scipy.ndimage import maximum_filter
    lights=lamps(which)
    colors=assign(ids,energy,len(lights))[ids]
    x,y,z=cfg['size']
    assert x>=256 and y>=8
    full=np.zeros((2*z+1,y,x,4),dtype='B')
    label=full[:z].reshape(-1,4)
    fraction=full[z:2*z].reshape(-1,4)
    total=0.
    for slot in range(4):
        hits=(colors==slot)
        first=hits.argmax(axis=1)
        valid=hits.any(axis=1)
        rows=np.flatnonzero(valid)
        pos=idx[rows]
        j=first[rows]
        label[pos,slot]=ids[rows,j]
        fraction[pos,slot]=np.round(np.sqrt(vis[rows,j])*255).astype('B')
        total+=np.minimum(energy[rows,j],6.).sum()
        # Fill just the identity into the one-cell interpolation rim.
        # Coverage in unlit cells remains exactly zero.
        layer=full[:z,:,:,slot]
        filled=maximum_filter(layer,size=3)
        layer[layer==0]=filled[layer==0]
    table_bytes=table(lights,lamps('27'))
    for i,a in enumerate(table_bytes):full[-1,i//32,(i%32)*8:(i%32+1)*8]=a
    key='cabin-strips-'+part
    package=publish(work/'Atlas',key,zlib.compress(full.tobytes(),7))
    package.update(cfg,source=tag)
    path=data/'luminaires.json'
    registry=json.loads(path.read_bytes()) if path.exists() else {}
    registry[part]=package
    path.write_text(json.dumps(registry,indent=2))
    print(part,package['bytes'],'bytes, retained',round(total/np.minimum(energy,6.).sum(),5),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--parts',nargs='+',default=['cabin','boarding','beds'])
    p.add_argument('--step',type=float,default=.1)
    p.add_argument('--samples',type=int,default=512)
    p.add_argument('--again',action='store_true')
    p.add_argument('--trace',action='store_true')
    args=p.parse_args()
    for part in args.parts:
        output=sample(part,args.step,args.samples,args.again)
        if not args.trace:encode(part,*output)
