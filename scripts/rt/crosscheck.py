"""Prepare identical deterministic test jobs, or compare the two ray backends.

Examples from the project root (after making a surface plan)
  python scripts/rt/crosscheck.py prepare
  build/cabin-light/trace build/cabin-light/cabin.geo build/cabin-light/surfaces.bin build/cabin-light/check-{access,day,night,space,gloss}
Transfer the .rig inputs to the other device unchanged. Run with the job
prefixes (without .rig), then copy the .samples results into build/rt-verify.
  python scripts/rt/crosscheck.py compare
"""
import sys,json,argparse
from pathlib import Path
import numpy as np
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from surface_light import work,surface,solar_headers,fields
from cabin_light import rig

def prepare(plan,limit):
    config=json.loads((surface/(plan+'.json')).read_text())
    _,raw,_=fields(config['field'])
    selected=np.memmap(surface/(plan+'.idx'),mode='r',dtype='<i4')
    assert config['n']==len(selected)
    # Uniformly distributed locations plus a contiguous range in the exact
    # order of the production trace. All surface normals are unmodified.
    sites=raw[selected[np.linspace(0,len(selected)-1,limit,dtype=int)]]
    tag='check-'
    args=SimpleNamespace(samples=config['spp'],bounces=config['bounces'],direct=config['direct'])
    triple,_=solar_headers('01',['24','25'],sites,args,tag+'hdr')
    with (work/(tag+'day.rig')).open('wb') as f:
        np.uint32(limit).tofile(f)
        f.write(triple)
        sites.tofile(f)
    rig('27',sites,tag+'night',args.samples,args.bounces,args.direct,kind=2)
    rig('01',sites,tag+'access',96,0,0,kind=3)
    # Check the two non-surface modes on a uniform subset of the volume.
    sample=np.memmap(work/'cabin1-01.rig',mode='r',dtype='B')
    n=int(np.frombuffer(sample[:4],dtype='<u4')[0])
    positions=sample[-n*32:].view('<f4').reshape(n,8)
    free=positions[np.linspace(0,n-1,limit//8,dtype=int)]
    rig('24',free,tag+'space',512,4,64,kind=0)
    free[:,4:7]=sites[:len(free),4:7]
    free[:,7]=.09
    rig('25',free,tag+'gloss',256,4,0,kind=1,cap=40.,lights_in_reflections=1.)

def compare(remote):
    failed=[]
    for tag in ('access','day','night','space','gloss'):
        f='check-'+tag+'.samples'
        a=np.fromfile(work/f,'<f4').reshape(-1,20)
        b=np.fromfile(remote/f,'<f4').reshape(-1,20)
        assert np.isfinite(a).all() and np.isfinite(b).all() and a.shape==b.shape
        def profile(name,x,y):
            den=np.abs(x).mean()+1.e-9
            diff=np.abs(x-y)
            bias=(y.mean()-x.mean())/den
            rel=diff.mean()/den
            print(f'{name:17s} mean {x.mean():.6g} / {y.mean():.6g}  bias {100*bias:+.3f}%  MAE {diff.mean():.6g}  relative {100*rel:.3f}%')
            if abs(bias)>.02 or rel>(.08 if tag in ('space','gloss') else .035):failed.append(name)
        n=len(a)//2 if tag=='day' else len(a)
        profile(tag,a[:n,:3],b[:n,:3])
        if tag in ('day','night'):
            profile(tag+' direct',a[:n,4:7],b[:n,4:7])
            lit=a[:n,9]>.0001
            print('  strongest visible lamp ID agreement %.3f%%'%(100*np.mean(a[:n][lit,8]==b[:n][lit,8])))
        if tag=='day':
            for j,label in enumerate(('cruise','dusk')):
                profile(label,a[n:,j*4:j*4+3],b[n:,j*4:j*4+3])
    if failed:raise SystemExit('Inspect '+', '.join(failed))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['prepare','compare'])
    p.add_argument('--plan',default='radiant60')
    p.add_argument('--limit',type=int,default=32768)
    p.add_argument('--remote',type=Path,default=Path('build/rt-verify'))
    o=p.parse_args()
    if o.action=='prepare':prepare(o.plan,o.limit)
    else:compare(o.remote)
