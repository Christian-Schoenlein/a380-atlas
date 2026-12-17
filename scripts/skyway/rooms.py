"""Trace the first visible geometry from the full camera and seat library.
A visitor can turn through a complete sphere before the hidden layers arrive.
The renderer also uses the same reserve to keep fixed eyes responsive.
"""
from pathlib import Path
import zlib, struct, json, os, subprocess, sys
import numpy as np
from source import catalog, stages, items, geometry, tmp
import sight

web=Path('build/skyway')
out=web/'dawn'
out.mkdir(exist_ok=True)
manifest=json.loads(zlib.decompress((web/'Atlas/stream/catalogue.bin').read_bytes()))['data']
assert len(manifest['items'])==len(items)<16384
assert all(m['mesh']==a['mesh'] for m,a in zip(items,manifest['items']))
assert stages['24']['items']==stages['25']['items']
optical={'01','24','27'}
areas=('01','24','27','46','47','19')

def place(key):
    poses={}
    for scene in ([key,'25'] if key=='24' else [key]):
        for i,c in enumerate(stages[scene]['cameras'],1):
            x,y,z=c['world'][12:15]
            if key=='19' or (1.65<x<58 and abs(y)<3.54 and 3.2<z<10.5):
                radius=.28 if key!='19' else min(3.2,max(.28,(abs(y)-3)*.22))
                poses[f'{scene}-{i:02}']=(x,y,z,radius)
    if key in optical:
        for id,seat in manifest['eyes'].items():
            poses[key+'_'+id]=[*seat['eye'],.115]
        for j,sample in enumerate(manifest['walk']['route']['positions'][::72]):
            poses[f'{key}_w{j}']=[*sample[:3],.24]
    if key in ('46','47'):
        for id,bed in manifest['beds']['eyes'].items():
            poses[key+'_'+id]=[*bed['eye'],.14]
    return poses

def write_scene(key):
    path=tmp/f'room-{key}.geo'
    n=0;t=0;c=0
    clear=set()
    with path.open('wb') as f:
        f.write(bytes(16))
        for i in stages[key]['items']:
            for p,normal,finish,acc,faces,alpha,tex,uv in geometry(i):
                if alpha:
                    clear.add(i)
                    continue
                vertices=np.zeros((len(p),6),'<f4')
                vertices[:,:3]=p
                vertices[:,3]=i
                f.write(struct.pack('<II',len(p),faces.size))
                vertices.tofile(f)
                (faces+np.uint32(n)).astype('<u4').tofile(f)
                n+=len(p)
                t+=len(faces)
                c+=1
        f.write(bytes(128))
        f.seek(0)
        f.write(struct.pack('<IIII',n,t,c,2))
    print(key,n,'vertices',t,'triangles',c,'batches',len(clear),'transparent',flush=True)
    return path,clear

def job(key,eyes):
    # Four complete Fibonacci spheres about the nominal eye, followed by
    # twelve interleaved sweeps after short movements on the three axes.
    positions=[]
    for x,y,z,r in eyes.values():
        eyeset=np.array([[0,0,0]]*4+[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],
            [0,0,.7],[0,0,-.7],[.65,.69,0],[-.65,-.69,0],[.73,-.68,0],
            [-.73,.68,0],[0,.5,-.51],[0,-.5,.51]])
        positions.extend(eyeset*r+[x,y,z])
    positions=np.array(positions,dtype='<f4')
    n=len(positions)*64
    rig=tmp/f'room-{key}.rig'
    with rig.open('wb') as f:
        f.write(struct.pack('<IIIIIIII',n,1,1,24,1,1,0,3))
        f.write(bytes(128+96+384+1024*512*8))
        points=np.zeros((len(positions),64,8),'<f4')
        points[:,0,:3]=positions
        points.tofile(f)
    return rig

def build(key):
    poses=place(key)
    geo,glass=write_scene(key)
    rig=job(key,poses)
    subprocess.run([sight.tracer,geo,tmp/'plain.bin',rig.with_suffix('')],check=True)
    buf=np.fromfile(rig.with_suffix('.samples'),'<u4',count=len(poses)*16*512)
    reduced=np.bitwise_or.reduce(buf.reshape(len(poses),16,512),axis=1)
    bits=np.unpackbits(reduced.view('u1'),axis=1,bitorder='little')
    visible={label:np.flatnonzero(row).tolist() for label,row in zip(poses,bits)}
    allow=set(stages[key]['items'])
    for name,row in visible.items():
        assert len(row)>0 and set(row)<=allow,(name,row)
    summary=[len(row) for row in visible.values()]
    print(key,len(poses),'places',min(summary),round(np.mean(summary)),max(summary),'visible',flush=True)
    (tmp/f'room-{key}.json').write_text(json.dumps({'poses':poses,'visible':visible,'glass':sorted(glass)}))
    for f in [geo,rig,rig.with_suffix('.samples')]:
        f.unlink()

def combine():
    poses={}; glass={}; visible={}
    for key in areas:
        data=json.loads((tmp/f'room-{key}.json').read_text())
        glass[key]=data['glass']
        visible.update(data['visible'])
        poses.update({k:v[:3] for k,v in data['poses'].items() if '_w' in k})
    # Keep prior verified raster additions when mapping more compartments.
    if baseline:=os.environ.get('SKYWAY_BASE'):
        base=json.loads(zlib.decompress(Path(baseline).read_bytes()))
        for label,extra in base['visible'].items():
            assert label in visible,label
            visible[label]=sorted(set(visible[label])|set(extra))
        for key,row in base['glass'].items():
            assert set(row)==set(glass[key]),key
    # Reconcile the ray pass with WebGL's projected geometry: a turned
    # camera can see around corners. Keep the union of the measured views
    # for portrait and landscape, including objects smaller than one ray.
    for file in filter(None,os.environ.get('SKYWAY_RASTER','').split(os.pathsep)):
        count=added=0
        with Path(file).open() as records:
            for record in records:
                row=json.loads(record)
                mode,target,*source=row['key'].split('/')
                if mode=='model':
                    label=target
                elif mode in ('bed','sit'):
                    scene=source[0][:2] if source else '01'
                    if mode=='bed':scene='47' if scene in ('24','27') else '46'
                    label=f'{scene}_{target}'
                else:
                    raise ValueError(row['key'])
                stage=label[:2]
                additions=set(row['additions'])-set(visible[label])
                assert additions.issubset(stages[stage]['items']),(label,additions)
                if additions:visible[label]=sorted(set(visible[label])|additions)
                added+=len(additions)
                count+=1
        print(file,count,'poses',added,'additional fittings',flush=True)
    # When a room index is missing the ordinary camera selection remains
    # available. No vertex or level of detail is stored in this index.
    raw=json.dumps(dict(glass=glass,visible=visible,poses=poses),separators=(',',':')).encode()
    encoded=zlib.compress(raw,9)
    (out/'rooms.bin').write_bytes(encoded)
    print(len(visible),'views, merged',len(raw),'to',len(encoded),'bytes',flush=True)

if __name__=='__main__':
    args=sys.argv[1:] or [*areas,'merge']
    sight.program('room.comp')
    for key in args:
        if key=='merge':combine()
        else:build(key)
