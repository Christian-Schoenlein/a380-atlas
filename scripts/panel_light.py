"""Close-range indirect lighting on exterior sheets, sampled in world space.

The daylight disc remains a live source. Integrate sky, reflected sunlight,
ground and softbox energy, and record the variance of the diffuse estimate.
"""
from pathlib import Path
import numpy as np
import argparse, os, subprocess, json, zlib
from outer_gloss import bounce,root,out,start,d
from web_light import publish,data

def prepare(keys,base,rate,spp,fresh):
    os.environ.update(PANEL_ENERGY="ggx",PANEL_LEGS="4",PANEL_DOORS="1")
    bounce.tmp=base
    run=bounce.run
    base.mkdir(exist_ok=True,parents=True)
    poses=sorted({bounce.geometry(k) for k in keys})
    todo=[p for p in poses if fresh or not (base/(p+'.idx')).is_file() or (p=='19' and not (base/'19.shell').is_file())]
    if todo:run('node','viewer/exterior-bounce-geometry.mjs',base,*todo)
    run('clang++','-O3','-Wall','-std=c++20','scripts/cabin_surface.cpp','-o',root/'profile')
    run('clang++','-O3','-Wall','-std=c++20','-fobjc-arc','-framework','Metal','-framework','Foundation',
               'scripts/exterior_bounce.mm','-o',root/'primary')
    np.array([1./rate,*(rate*d+1),*start],'<f4').tofile(base/'layout')
    if set(keys).isdisjoint(bounce.parked):bounce.ground(next(l for k,l in bounce.cfg['lamps'].items()if k in bounce.cfg['stages']['01']['lights']and l['type']=='SUN'))
    for k in keys:bounce.prepare(k,spp)
    for p in poses:
        stages=[k for k in keys if bounce.geometry(k)==p]
        faces=base/(p+('.shell' if p=='19' else '.idx'))
        run(root/'profile',base/(p+'.geo'),faces,base/(p+'.panels'),str(rate),'--shell')
        subprocess.run([root/'primary',base,p,str(spp),*stages],env=dict(os.environ,ATLAS_PRIMARY='1'),check=True)

def package(k,rate,base):
    from surface_pack import denoise
    out.mkdir(exist_ok=True,parents=True)
    tag=base/bounce.geometry(k)
    light=np.memmap(base/(k+'.panellight'),mode='r',dtype='<f4').reshape(-1,4)
    hit=np.memmap(tag.with_suffix('.panels'),mode='r',dtype='<f4').reshape(-1,8)
    assert len(light)==len(hit) and np.isfinite(light).all()
    # Entirely sealed compartments are outside the domain of this field.
    live=light[:,1]>.00003
    hits=hit[live]
    flux=light[live]
    a,b,c=dims=(d*rate).astype(int)
    sizes=[b*c,c*a,a*b]
    table=sum(sizes)
    total=len(hits)
    assert total<8388608 and table<=2**24
    print(k,total,'visible sides,',table,'projection columns',flush=True)
    fields=[np.zeros(table,'<u2')]
    fields.extend(np.zeros(total,'B')for i in range(7))
    cursor=0
    base=0
    for axis,columns in enumerate(sizes):
        u=(axis+1)%3
        v=(axis+2)%3
        end=np.searchsorted(hits[:,3],base+columns)
        sl=slice(cursor,end)
        batch=hits[sl]
        incoming=flux[sl]
        signed=(batch[:,axis+4]>0).astype('i')
        family=(batch[:,3].astype('i')-base)*2+signed
        order=np.argsort(family,kind='stable')
        counts=np.bincount(family,minlength=columns*2).astype('i')
        lengths=counts[::2]+counts[1::2]
        assert lengths.max()<512
        fields[0][base:base+columns]=lengths
        rays=np.zeros((len(order),8),'f')
        rays[:,:3]=incoming[order,:3]
        rays[:,7]=incoming[order,3]
        points=batch[order]
        # Three passes along each actual sheet. Keep adjacent mechanisms
        # and both faces of the stabilisers on their own depths.
        lit=denoise(points,rays,counts,int(dims[u]),int(dims[v]),rate,3,1.4)
        depth=np.rint((points[:,axis]-start[axis])*1024).astype('i')
        assert depth.min()>=0 and depth.max()<2**17
        # Verify the column ordering that the binary search depends on.
        search=depth+(signed[order]<<17)
        assert np.all((search[1:]>=search[:-1])|(family[order][1:]!=family[order][:-1]))
        normal=np.clip(np.rint(points[:,4:7]*79+64),0,127).astype('i')
        fields[1][sl]=search&255
        fields[2][sl]=(search>>8)&255
        fields[3][sl]=(search>>16)+(normal[:,u]<<2)
        fields[4][sl]=(normal[:,u]>>6)+(normal[:,v]<<1)
        rgb=np.uint8(np.rint(255*np.clip(np.log2(1+lit*512)/12,0,1)))
        fields[5][sl]=rgb[:,0]-rgb[:,1]
        fields[6][sl]=rgb[:,1]
        fields[7][sl]=rgb[:,2]-rgb[:,1]
        base+=columns
        cursor=end
    assert cursor==total
    info=np.array([rate,*dims,table,total,0,0],'<i4')
    payload=info.tobytes()+zlib.compress(b''.join(f.tobytes()for f in fields),5)
    record=publish(out,'panels-'+k,payload)
    print(k,'%.2f MiB compressed'%(len(payload)/1048576),flush=True)
    return dict(count=total,rate=rate,**record)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--shots',default=','.join(bounce.order))
    p.add_argument('--rate',default=22,type=int)
    p.add_argument('--spp',default=1536,type=int)
    p.add_argument('--refresh',action='store_true')
    p.add_argument('--repack',action='store_true')
    p.add_argument('--trace-only',action='store_true')
    opt=p.parse_args()
    base=root/('primary-%d'%opt.rate)
    keys=opt.shots.split(',')
    if not opt.repack:prepare(keys,base,opt.rate,opt.spp,opt.refresh)
    if not opt.trace_only:
        idx=data/'panel-light.json'
        f=json.loads(idx.read_text()) if idx.is_file() else {}
        for k in keys:
            f[k]=package(k,opt.rate,base)
            idx.write_text(json.dumps(f,indent=2))
