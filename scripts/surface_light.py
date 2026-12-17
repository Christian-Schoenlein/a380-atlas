"""Path trace subgrid diffuse light at actual surface intersections.

A site belongs to a world-space column, independent of topology and LOD.
The retargeting tolerance in cabin-surface.js is in metres. A different
airframe pose has its own raster, traversal mesh, and illumination cache.
"""
import json,argparse,time,struct,sys,os
from pathlib import Path
import numpy as np
from cabin_surface import surface,work,source,trace,rig
from cabin_light import data,lamps

def fields(tag):
    config=json.loads((surface/(tag+'.json')).read_text())
    raw=np.memmap(surface/(tag+'.raw'),mode='r',dtype='<f4').reshape(-1,8)
    access=np.memmap(surface/(tag+'.access'),mode='r',dtype='B').reshape(-1,4)
    assert len(raw)==len(access)
    return config,raw,access

def plan(tag,zones=None,threshold=2):
    config,raw,access=fields(tag)
    keep=(access[:,0]>=threshold)|(access[:,3]>=1)
    if zones:
        allowed=np.zeros(60,bool)
        for k in zones:allowed[k]=True
        for start in range(0,len(raw),1048576):
            sub=raw[start:start+1048576]
            # One halo on each edge avoids clipped interpolation kernels.
            for xsign,zsign in [(-1,-1),(-1,1),(1,-1),(1,1)]:
                x=sub[:,0]+xsign*.06
                z=sub[:,2]+zsign*.06
                sector=(x/3).astype('i')+20*((z>=5).astype('i')+(z>=7.8))
                near=allowed[sector]
                if xsign==zsign==-1:sel=near
                else:sel|=near
            keep[start:start+len(sub)]&=sel
    indices=np.flatnonzero(keep).astype('<i4')
    assert len(indices) and len(indices)<2**31
    return config,raw,indices

def solar_headers(shot,other,raw,args,prefix):
    # The lists may be in different Blender collection order. Prove a
    # one-to-one mapping for the identical sources before sharing paths.
    from scipy.optimize import linear_sum_assignment
    from scipy.spatial.distance import cdist
    def hdr(s,kind):
        rig(s,raw[:1],prefix,args.samples,args.bounces,args.direct,kind=kind)
        f=work/(prefix+'.rig')
        h=f.read_bytes()[4:-32]
        f.unlink()
        return h
    header=hdr(shot,4 if other else 2)
    ids={}
    base=lamps(shot).reshape(-1,24)
    for k in other:
        day=lamps(k).reshape(-1,24)
        row,perm=linear_sum_assignment(cdist(base,day))
        assert np.array_equal(base,day[perm])
        ids[k]=np.r_[0,perm+1]
        h=hdr(k,2)
        assert np.allclose(np.frombuffer(header[28:40],dtype='f'),np.frombuffer(h[28:40],dtype='f')) or k=='25'
        header+=h[28:28+128]+h[-1024*512*8:]
    return header,ids

def bake(args):
    zones=[int(s) for s in args.zones.split(',')] if args.zones else []
    cfg,raw,indices=plan(args.source,zones,args.threshold)
    stage=cfg['config']
    geo=source(stage.startswith('bed'),boarding=stage.startswith(('boarding','transfer')))
    head=surface/args.tag
    spec=dict(channels=16,field=args.source,n=len(indices),zones=zones,spp=args.samples,bounces=args.bounces,direct=args.direct,threshold=args.threshold)
    transport=os.environ.get('A380_LIGHT_TRANSPORT','shared')
    if transport!='shared':
        if not sys.platform.startswith('linux'):raise ValueError('Additional scattering requires Vulkan')
        spec['transport']=transport
    if head.with_suffix('.json').exists():
        assert json.loads(head.with_suffix('.json').read_text())==spec,'Use a new --tag for changed parameters'
        assert np.array_equal(indices,np.fromfile(head.with_suffix('.idx'),dtype='<i4'))
    else:
        indices.tofile(head.with_suffix('.idx'))
        head.with_suffix('.json').write_text(json.dumps(spec))
    print('Surface plan',spec,flush=True)
    shots=args.shots.split(',')
    day='46' if stage.startswith('bed') else '01'
    triple=not args.single and all(k in shots for k in (day,'24','25'))
    for shot in shots:
        if triple and shot in ('24','25'):continue
        other=['24','25'] if triple and shot==day else []
        outputs={s:surface/(args.tag+'-'+s+'.hdr') for s in [shot]+other}
        if all(f.is_file() and f.stat().st_size==32*len(indices) for f in outputs.values()):
            print('Reusing',list(outputs.values()))
            continue
        prefix='surfaces/'+args.tag+'-'+shot+('-tri' if other else '')+'-'+str(args.batch)
        header,ids=solar_headers(shot,other,raw,args,prefix)
        tasks=[]
        for i in range(0,len(indices),args.batch):
            ix=indices[i:i+args.batch]
            job=prefix+'-b'+str(i)
            f=work/(job+'.rig')
            if not (work/(job+'.samples')).exists():
                with f.open('wb') as stream:
                    stream.write(struct.pack('<I',len(ix)))
                    stream.write(header)
                    raw[ix].tofile(stream)
                tasks.append(job)
        if tasks:trace(geo,tasks)
        for s,result in outputs.items():
            tmp=result.with_suffix('.tmp')
            with tmp.open('wb') as dst:
                for i in range(0,len(indices),args.batch):
                    job=prefix+'-b'+str(i)
                    path=work/(job+'.samples')
                    values=np.memmap(path,mode='r',dtype='<f4').reshape(-1,20)
                    n=min(args.batch,len(indices)-i)
                    assert len(values)==n*(2 if other else 1)
                    resultSet=values[:n,:16].copy()
                    if s!=shot:
                        extra=values[n:]
                        shift=other.index(s)*4
                        resultSet[:,:3]=extra[:,shift:shift+3]
                        resultSet[:,4:7]=extra[:,8+shift:11+shift]
                        resultSet[:,7]=extra[:,shift+3]
                        for col in (8,10):resultSet[:,col]=ids[s][resultSet[:,col].astype('i')]
                    assert np.isfinite(resultSet).all() and resultSet.min()>=0 and resultSet.max()<65504
                    resultSet.astype('<f2').tofile(dst)
            assert tmp.stat().st_size==32*len(indices)
            tmp.replace(result)
        for i in range(0,len(indices),args.batch):
            key=prefix+'-b'+str(i)
            for ext in ('.samples','.rig'):(work/(key+ext)).unlink(missing_ok=True)
        print('Saved',list(outputs.values()),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',required=True)
    p.add_argument('--source',default='probe40')
    p.add_argument('--zones',default='')
    p.add_argument('--shots',default='01,24,25,27')
    p.add_argument('--threshold',type=int,default=2)
    p.add_argument('--samples',type=int,default=1024)
    p.add_argument('--bounces',type=int,default=6)
    p.add_argument('--direct',type=int,default=128)
    p.add_argument('--batch',type=int,default=2250000)
    p.add_argument('--single',action='store_true')
    bake(p.parse_args())
