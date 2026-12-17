"""Compare the lighting integrators at Cycles surface hits.

Only high-coverage diffuse regions are used. The output is a diagnostic,
never a source of inputs to the viewer or to any of its lighting bakes.
"""
import numpy as np
from pathlib import Path
import OpenEXR,argparse
from cabin_light import source,work,trace,rig
dest=Path('build/pass-check')

def exr(key):
    layers={}
    for part in OpenEXR.File(str(dest/(key+'.exr'))).parts:
        for label,channel in part.channels.items():layers[label.split('.',1)[1]]=channel.pixels
    for name in ['Position','Normal']:
        layers[name]=np.stack([layers[name+'.'+c] for c in 'XYZ'],axis=-1)
    return layers

def sites(key,step):
    v=exr(key)
    p=v['Position'][::step,::step];n=v['Normal'][::step,::step]
    weight=np.linalg.norm(n,axis=-1)
    valid=np.isfinite(p).all(axis=-1)&(weight>.97)&(np.abs(p)<100).all(axis=-1)
    n=n[valid]/weight[valid,None]
    data=np.zeros((len(n),8),'f')
    data[:,:3]=p[valid]+.0008*n
    data[:,4:7]=n
    data[:,7]=1.
    frames={k:v[k][::step,::step][valid]for k in v if '.' not in k}
    return data,frames

def measurements(keys,step=3,spp=2048,depth=5,direct=256):
    allData=[];reports={}
    for key in keys:
        d,m=sites(key,step)
        allData.append(d)
        reports[key]=m
    out='diagnose-'+keys[0]
    rig(keys[0][:2],np.concatenate(allData),out,spp,depth,direct,kind=2)
    trace(source(),[out])
    rays=np.fromfile(work/(out+'.samples'),'<f4').reshape(-1,20)
    start=0
    for k,data in reports.items():
        end=start+len(data['Position'])
        q=rays[start:end];start=end
        assert np.isfinite(q).all()
        file=dest/(k+'-'+str(depth)+'.npz')
        np.savez(file,**data,total=q[:,:3],direct=q[:,4:7],variance=q[:,7])
        describe(k,data,q[:,:3],q[:,4:7])

def describe(k,data,total,direct):
    albedo=data['Diffuse Color'][:,1]
    gloss=data['Glossy Color'][:,1]
    diffuse=(albedo>.14)&(gloss<.18)&(data['Emission'][:,1]<.003)
    def score(p,q):
        ok=diffuse&(q>.003)
        if not ok.any():return '-'
        return '%d %.3f/%.3f x%.2f'%(ok.sum(),p[ok].mean(),q[ok].mean(),np.median(p[ok]/q[ok]))
    gd=data['Diffuse Direct'][:,1];gi=data['Diffuse Indirect'][:,1]
    print(k,'direct',score(direct[:,1],gd),'indirect',score(total[:,1]-direct[:,1],gi),'total',score(total[:,1],gd+gi),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('keys',nargs='+')
    p.add_argument('--step',type=int,default=3)
    p.add_argument('--spp',type=int,default=2048)
    p.add_argument('--depth',type=int,default=5)
    o=p.parse_args()
    measurements(o.keys,o.step,o.spp,o.depth)
