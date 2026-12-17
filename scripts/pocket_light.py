"""Generate compact, scene-linear studio lighting for Pocket and Orbit."""
import base64, ctypes, hashlib, json, os, subprocess, zlib
from pathlib import Path
import cv2
import numpy as np
import meshoptimizer as opt

cv2.setNumThreads(2)
root = Path(__file__).resolve().parents[1]
os.chdir(root)
out = Path('build/pocket-light')
out.mkdir(exist_ok=True, parents=True)
# Positions, aim, size, radiant power and colour from src/exhibition.py
# src/anatomy.py and src/trent_display.py in the original Z-up aircraft frame.
stage = [
    ((21,-21,29),(25,0,6),67,14,16300,(1,.945,.84)),
    ((31,-47,17.92),(32,.15,5.8),68,23,9830,(.815,.924,1)),
    ((38,22,28),(31,.15,8.05),56,7,26400,(.917,.961,1)),
]
section = [
    ((26,-40,19),(28,-16,3),23,6,6402,(1,.959,.924)),
    ((19,-12,7.88),(19,0,6.6),40,5.25,1906,(1,.941,.878)),
    ((57,-11,11),(59,0,6),24,6.3,2842,(.91,.956,1)),
]
engine = [
    ((-1.73,-3.636,2.823),(1.643,0,0),2.65,1.69,356,(1,.958,.896)),
    ((3.3,-1.63,3.985),(3.19,0,0),6.31,1.13,548,(1,.975,.959)),
    ((3.38,-2.78,-2.828),(3.288,0,-.06),5.83,.815,371,(.756,.861,1)),
    ((3.172,2.909,2.682),(3.321,0,.08),5.869,1.341,565,(.776,.905,1)),
    ((8.264,-1.482,1.723),(4.789,0,0),2.12,1.391,269,(1,.879,.716)),
    ((3.282,-4.48,.583),(3.44,0,0),8.06,.415,234,(.884,.939,1)),
]
def unit(a):
    return a / np.linalg.norm(a)

def basis(position, target):
    normal = unit(np.subtract(position, target))
    right = unit(np.cross([0,0,1], normal))
    return normal, right, np.cross(normal, right)

def geometry(source):
    data = json.loads(source.read_text())
    stream = zlib.decompress(base64.b64decode(data['geometry']))
    verts, faces, cursor, start = [], [], 0, 0
    for m in data['meshes']:
        _,_,n,k,stride,vb,ib,box = m['stream']
        p = opt.decode_vertex_buffer(n,stride,stream[cursor:cursor+vb]).view('u2')[:,:3]
        p = p * np.array(box[3:6]) + box[:3]
        cursor += vb
        ix = opt.decode_index_buffer(k,4,stream[cursor:cursor+ib])
        cursor += ib
        assert ix.max() < n
        positions = [p]
        if m['group']=='engine1':
            for matrix in data['instances'].values():
                a = np.reshape(matrix,(4,4))
                positions.append(p @ a[:3,:3] + a[3,:3])
        for v in positions:
            verts.append(v)
            faces.append(ix+start)
            start += len(p)
    assert cursor == len(stream) and sum(map(len,faces))==3*data['triangles']
    return np.concatenate(verts).astype('f'), np.concatenate(faces).astype('i')

def floor():
    source = Path('build/pocket/Aircraft.json')
    key = hashlib.sha256()
    for f in [source, Path(__file__), Path('scripts/pocket_light.cpp'), Path('scripts/pocket_bake.cpp')]:
        key.update(f.read_bytes())
    cache = out/('floor-'+key.hexdigest()[:14]+'.webp')
    if not cache.exists():
        p,ix = geometry(source)
        lib = out/'floor.so'
        subprocess.run([os.environ.get('CXX','clang++'),'-O3','-shared','-fPIC','-std=c++17',
                        '-pthread','scripts/pocket_light.cpp','-o',lib],check=True)
        bake = ctypes.CDLL(str(lib.resolve())).floorlight
        ptr = ctypes.c_void_p
        bake.argtypes = [ptr,ctypes.c_int,ptr,ptr,ctypes.c_int,ctypes.c_int,ptr]
        bake.restype = None
        sun = unit(np.array([-.45,-.727,1.13]))
        n,x,y = basis(sun,[0,0,0])
        samples = []
        # Cosine-weighted daylight and the 0.056-radian sun through silk.
        for count,sky in [(40,True),(16,False)]:
            for j in range(count):
                u,angle = (j+.5)/count,j*2.39996323
                a,b = np.sqrt(u)*np.array([np.cos(angle),np.sin(angle)])
                ray = (a,b,np.sqrt(1-u)) if sky else unit(n+.028*(x*a+y*b))
                samples.append((*ray,0,0,0,(1.5 if sky else 1.982*sun[2])/count))
        for pos,target,w,h,power,_ in stage:
            n,x,y = basis(pos,target)
            for i in range(32):
                q = pos+x*w*((i+.5)/32-.5)+y*h*((i*.61803399+.25)%1-.5)
                samples.append((*q,*n,power/(np.pi*32)))
        a = np.array(samples,'f')
        light = np.empty((1024,1024),'f')
        bake(p.ctypes.data,len(ix)//3,ix.ctypes.data,a.ctypes.data,len(a),len(light),light.ctypes.data)
        assert np.isfinite(light).all() and light.min()<.15 and light.max()<=1
        denoised = cv2.bilateralFilter(light,7,.065,1.7)
        assert cv2.imwrite(str(cache),np.rint(denoised*255).astype('u1'),[cv2.IMWRITE_WEBP_QUALITY,96])
    return base64.b64encode(cache.read_bytes()).decode()

def probe(sky):
    # Three's equirectangular reflection in our Z-up scene has u=.5-azimuth/2π.
    w,h = 512,256
    hdr = cv2.resize(sky,(w,h),interpolation=cv2.INTER_AREA)
    # Square-root RGB preserves shadow detail. Delta coding and deflate keep
    # the probe small, with no browser colour conversion of HDR data.
    peak = float(hdr.max())
    pixels = np.rint(255*np.sqrt(hdr/peak)).astype('u1')
    encoded = np.diff(pixels,axis=1,prepend=np.zeros((h,1,3),'u1'))
    return dict(width=w,peak=peak,data=base64.b64encode(zlib.compress(encoded.tobytes(),9)).decode())

def internal_finishes():
    # Miniature.Paint gives each untextured finish a 16x16 tile. Locate the
    # tail's structural finishes by the original RGB values in tailstructure.py.
    data = json.loads(Path('build/pocket/Aircraft.json').read_text())
    buffer = np.frombuffer(base64.b64decode(data['maps']['Lacquer']),'u1')
    atlas = cv2.imdecode(buffer,cv2.IMREAD_COLOR)[:,:,::-1]
    colours = {'29393e','576963','8a9e90','bcc9aa','7c8f89','c6a367','778588',
               '286b92','af492b','e9ae32','918360','b5ae86','443e32','dadbcb'}
    return [y*128+x for y,row in enumerate(atlas[8:128:16,8::16])
            for x,colour in enumerate(row) if colour.tobytes().hex() in colours]

if __name__=='__main__':
    shadow = floor()
    sky = cv2.imread('assets/afternoon.hdr',-1)[:,:,::-1]
    result = dict(shadow=shadow,sky=probe(sky),stage=stage,section=section,engine=engine,
                  interior=internal_finishes())
    (out/'light.json').write_text(json.dumps(result,separators=(',',':')))
