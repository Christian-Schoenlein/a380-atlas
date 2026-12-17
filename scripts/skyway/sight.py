"""Choose geometric streaming order on the Linux ray-tracing host.

No per-view images are generated. A component's complete topology is
partitioned into a first-view stream, the complement for orbital viewing,
and internal machinery that can only be seen when parts separate.
"""
from pathlib import Path
import subprocess
import numpy as np
from source import tmp

src=Path(__file__).parent
tracer=tmp/"sight"

def program(shader='sight.comp'):
    cpp=Path("scripts/rt/trace.cpp")
    if not tracer.is_file() or tracer.stat().st_mtime<max(cpp.stat().st_mtime,cpp.with_name("device.hpp").stat().st_mtime):
        subprocess.run(["g++","-O3","-std=c++20","-Ibuild/local/usr/include",cpp,"-l:libvulkan.so.1","-o",tracer],check=True)
    subprocess.run(["glslangValidator","-V","--target-env","vulkan1.2","-o",str(tracer)+".spv",src/shader],check=True)
    with (tmp/"plain.bin").open("wb") as file:
        np.uint32(1).tofile(file)
        file.write(bytes(256*256*8))
def select(geometry,key):
    geo=tmp/(key+".geo")
    n=sum(len(v[0]) for _,v in geometry)
    count=sum(len(v[-1])//3 for _,v in geometry)
    offset=0
    with geo.open("wb") as file:
        np.array([n,count,len(geometry),2],"<u4").tofile(file)
        for group,(p,normal,finish,ao,ix) in geometry:
            np.array([len(p),len(ix)],"<u4").tofile(file)
            np.concatenate([p,normal],axis=1).astype("<f4").tofile(file)
            (ix+np.uint32(offset)).tofile(file)
            offset+=len(p)
        file.write(bytes(128))
    with geo.with_suffix(".rig").open("wb") as file:
        np.array([count,1,1,24,52,1,0,3],"<u4").tofile(file)
        file.write(bytes(128+96+384+1024*512*8+32*count))
    subprocess.run([tracer,geo,tmp/"plain.bin",tmp/key],check=True)
    values=np.fromfile(geo.with_suffix(".samples"),"<f4").reshape(-1,20)
    result=values[:,:2]>.5
    assert len(values)==count and np.isfinite(values[:,:2]).all()
    if key=="cruise":
        visited=values[:,4:].astype(np.int32)
        assert visited.min()>=0 and visited.max()<=count
        observed=visited[visited>0]-1
        before=result[:,0].sum()
        result[observed,:]=True
        print("Additional faces visible from the opening lens",result[:,0].sum()-before)
    return result
