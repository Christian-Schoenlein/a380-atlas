"""Measure visibility for the aisle against the complete cabin, including off-screen rows.
Launch on the render host from the project root using scripts/rt/run-local.
"""
import json,subprocess,os
from pathlib import Path
import numpy as np
work=Path(os.environ.get('DETAIL_WORK','qa/skyway/v4-aisle'))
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
    prefix=work/name
    for m in meta:
        size=m['v']
        a=raw[offset:offset+14*size].reshape(-1,14)
        offset+=size*14+m['n']
        p=pts[count:count+size]
        p[:,:3]=a[:,:3];p[:,4:7]=a[:,3:6]
        # Orient double-sided surfaces toward the moving camera track.
        eye=np.zeros_like(p[:,:3])
        eye[:,0]=np.clip(p[:,0]+.84,21.14,27.975)
        eye[:,1]=np.interp(eye[:,0],[21.14,22.58,27.81,27.975],[-.07,-1.34,-1.33,-1.77])
        eye[:,2]=np.interp(eye[:,0],[21.14,23,26.7,27.975],[6.65,6.44,6.68,6.34])
        toward=(eye-p[:,:3])*p[:,4:7]
        p[toward.sum(1)<-.015,4:7]*=-1
        count+=size
    assert offset==len(raw)
    with prefix.with_suffix('.rig').open('wb') as f:
        np.array([count,1,1,24,int(os.environ.get('DETAIL_SAMPLES',512)),3,0,3],dtype='<u4').tofile(f)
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
    process('aisle')
