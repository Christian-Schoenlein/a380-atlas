"""Trace short-range visibility on the same triangles that survive the edit.
Launch on the render host from the project root using scripts/rt/run-local.
"""
import json,sys,subprocess,os
from pathlib import Path
import numpy as np
work=Path(os.environ.get('DETAIL_WORK','qa/skyway/v4-service'))
src=Path(__file__).parent
rt=Path('scripts/rt')
program=work/'occlusion'
def build():
    subprocess.run(['g++','-O3','-std=c++20','-Ibuild/local/usr/include',rt/'trace.cpp','-l:libvulkan.so.1','-o',program],check=True)
    subprocess.run(['glslangValidator','-V','--target-env','vulkan1.2','-o',str(program)+'.spv',src/'contact.comp'],check=True)
    with (work/'atlas.bin').open('wb') as f:
        np.uint32(1).tofile(f)
        f.write(bytes(256*256*8))
def process(name):
    meta=json.loads((work/(name+'.meta')).read_text())['meta']
    raw=np.memmap(work/(name+'.raw'),dtype='<f4',mode='r')
    pts=np.zeros((sum(row['v'] for row in meta),8),dtype='<f4')
    count,offset=0,0
    kind=['galley','washroom'].index(name)+1
    eye=np.array([18.72,-.486,9.425] if kind==1 else [10.80,1.61,9.11])
    prefix=work/name
    with prefix.with_suffix('.geo').open('wb') as f:
        # Printed placards are ink bonded to the panel, not shadow casters.
        def casts(m):
            return not m['alpha'] and m['texture']<0
        opaque=[m for m in meta if casts(m)]
        np.array([len(pts),sum(m['n'] for m in opaque)//3,len(meta),2],dtype='<u4').tofile(f)
        for m in meta:
            size=m['v'];length=m['n']
            a=raw[offset:offset+14*size].reshape(-1,14);offset+=size*14
            ix=raw[offset:offset+length].view('<u4');offset+=length
            if not casts(m):ix=ix[:0]
            np.array([size,len(ix)],dtype='<u4').tofile(f)
            a[:,:6].copy().tofile(f)
            (ix+count).astype('<u4').tofile(f)
            p=pts[count:count+size]
            p[:,:3]=a[:,:3];p[:,4:7]=a[:,3:6]
            if kind:
                toward=(eye-p[:,:3])*p[:,4:7]
                p[toward.sum(1)<-.025,4:7]*=-1
            count+=size
        f.write(bytes(128))
    with prefix.with_suffix('.rig').open('wb') as f:
        np.array([count,1,1,24,int(os.environ.get('DETAIL_SAMPLES',256)),kind,0,3],dtype='<u4').tofile(f)
        f.write(bytes(128+96+384+1024*512*8))
        pts.tofile(f)
    subprocess.run([program,prefix.with_suffix('.geo'),work/'atlas.bin',prefix],check=True)
    output=np.fromfile(prefix.with_suffix('.samples'),'<f4').reshape(-1,20)
    assert np.isfinite(output).all()
    result=np.stack([*output[:,:4].T,output[:,4],output[:,5],output[:,6],output[:,8],output[:,9],output[:,16]],axis=1)
    result.astype('<f2').tofile(prefix.with_suffix('.ao'))
    print(name,len(output),result.mean(axis=0))
if __name__=='__main__':
    build()
    for arg in sys.argv[1:]:process(arg)
