"""Build the headless Vulkan variant in an isolated project directory."""
import hashlib,os,subprocess,shutil
from pathlib import Path

def build_rt(work):
    base=Path('scripts/rt')
    # Also support extracting local distribution packages without installing
    # a global compiler, SDK or driver. The Vulkan loader is system-provided.
    local=Path('build/local/usr')
    env=dict(os.environ,PATH=str(local.resolve()/'bin')+os.pathsep+os.environ.get('PATH',''))
    transport=os.environ.get('A380_LIGHT_TRANSPORT','shared')
    if transport not in ('shared','ggx','calibrated','study'):raise ValueError(transport)
    ggx=transport!='shared'
    calibrated=transport in ('calibrated','study')
    defines=(['-DGGX_TRANSPORT=1'] if ggx else [])+(['-DCALIBRATED=1'] if calibrated else [])
    if transport=='study':defines.append('-DSTUDY=1')
    exe=work/('trace-'+transport if ggx else 'trace-rt')
    shader=exe.with_suffix('.spv')
    # The worker may already have a binary newer than source delivered by
    # rsync -t. Include the build definitions and compare contents instead.
    signatures={}
    def needs(output,sources):
        fingerprint=hashlib.sha256(repr(defines).encode())
        for k in sources+['build.py']:
            fingerprint.update(hashlib.sha256((base/k).read_bytes()).digest())
        signature=output.with_name(output.name+'.sha256')
        value=fingerprint.hexdigest()
        signatures[output]=(signature,value)
        return not (output.is_file() and signature.is_file() and signature.read_text()==value)
    def install(tmp,output):
        signature,value=signatures[output]
        tmp.replace(output)
        staged=signature.with_suffix('.sha256.'+str(os.getpid()))
        staged.write_text(value)
        staged.replace(signature)
    if needs(exe,['trace.cpp','device.hpp']):
        tmp=exe.with_suffix('.'+str(os.getpid()))
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-Wall','-Wextra','-Wno-missing-field-initializers',
                        '-std=c++20',*defines,'-I'+str(local/'include'),str(base/'trace.cpp'),'-l:libvulkan.so.1','-o',str(tmp)],check=True,env=env)
        install(tmp,exe)
    if needs(shader,['cabin.comp','scattering.glsl','study.glsl']):
        tmp=shader.with_suffix('.'+str(os.getpid())+'.spv')
        subprocess.run(['glslangValidator','-V','--target-env','vulkan1.2',*defines,'-o',str(tmp),str(base/'cabin.comp')],check=True,env=env)
        if shutil.which('spirv-val',path=env['PATH']):
            subprocess.run(['spirv-val','--target-env','vulkan1.2',str(tmp)],check=True,env=env)
        install(tmp,shader)
    return exe
