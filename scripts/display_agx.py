"""Sample the Blender film transform on a perceptual grid for WebGL 2.

Run once on the same workstation as Blender, before building the two offline
editions. The viewer carries only the lookup data, never an OCIO dependency.
"""
from pathlib import Path
import os,json,argparse
import numpy as np
import PyOpenColorIO as ocio
from scipy.ndimage import map_coordinates

def processor(config,look):
    cc=ocio.Config.CreateFromFile(str(config))
    group=ocio.GroupTransform()
    linear=cc.getCanonicalName('scene_linear')
    if look:
        group.appendTransform(ocio.LookTransform(src=linear,dst=linear,looks=look))
    group.appendTransform(ocio.DisplayViewTransform(src=linear,display='sRGB',view='AgX'))
    return cc.getProcessor(group).getDefaultCPUProcessor()

def table(n,cpu):
    # Equal steps in log2(linear + 1/256) over twelve stops.
    x=((2.**(12*np.linspace(0,1,n,dtype=np.float32))-1.)/256)
    cube=np.stack(np.meshgrid(x,x,x,indexing='ij')[::-1],axis=3)
    cpu.applyRGB(cube.reshape(-1,3))
    return np.rint(255*np.clip(cube,0,1)).astype('u1')

def verify(lut,cpu):
    rng=np.random.default_rng(16730)
    stops=rng.uniform(-10,3.8,(98304,1))
    value=(np.exp2(stops)*np.exp2(rng.uniform(-3.,.0,(len(stops),3)))).astype('f')
    idx=(len(lut)-1)*(np.log2(1+value[:,::-1]*256.)/12.)
    test=np.stack([map_coordinates(c.astype('f'),idx.T,order=1,mode='nearest') for c in lut.transpose(3,0,1,2)],axis=1)
    cpu.applyRGB(value)
    err=np.max(abs(test-np.clip(value,0,1)*255),axis=1)
    assert np.isfinite(test).all() and np.mean(err)<1.
    return dict(pixels=len(err),mean=float(err.mean()),p99=float(np.quantile(err,.99)),max=float(err.max()))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--config',default=os.getenv('BLENDER_OCIO','/Applications/Blender.app/Contents/Resources/5.2/datafiles/colormanagement/config.ocio'))
    p.add_argument('--output',type=Path,default=Path('build/photometry'))
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    stats={}
    for look,stem,sizes in [('AgX - Medium High Contrast','agx',(32,64)),('AgX - High Contrast','high',(64,))]:
        proc=processor(args.config,look)
        for n in sizes:
            lut=table(n,proc)
            name=f'{stem}-{n}.bin'
            stats[name]=verify(lut,proc)
            print(name,stats[name],flush=True)
            (args.output/name).write_bytes(lut.tobytes())
    (args.output/'display.json').write_text(json.dumps(stats,indent=2))
