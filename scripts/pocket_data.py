"""Build a self-contained, scene-scale model from the 60 groups of our USDZ.

Geometry is reduced only in the Quick Look manufacturing step. This pass
recovers the original coordinate frame, verifies instances and bakes contact
shading for the assembled aircraft and each isolated component.
"""
from pathlib import Path
import numpy as np
from pxr import Usd,UsdGeom
import json,sys,os,zipfile,base64,subprocess,ctypes,hashlib,time,zlib
from PIL import Image
from io import BytesIO
import meshoptimizer as opt
root=Path(__file__).resolve().parents[1]
os.chdir(root);sys.path.insert(0,str(root/'src'))
from separation import define,FAMILIES

out=Path('build/pocket');out.mkdir(exist_ok=True,parents=True)
source=Path(os.getenv('MINI_USD','output/Quick Look/A380 Assembly.usdz'))
unit=.004
M=define()
def code(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def msg(*args):print(*args,flush=True)
def b64(q):return base64.b64encode(q).decode('ascii')

def read():
    stage=Usd.Stage.Open(str(source.resolve()))
    assert UsdGeom.GetStageMetersPerUnit(stage)==1 and stage.GetEndTimeCode()==384
    a=np.deg2rad(58)
    R=np.array([[np.cos(a),-np.sin(a),0],[0,0,1],[-np.sin(a),-np.cos(a),0]])
    rows=[]
    for node in stage.Traverse():
        if not node.IsA(UsdGeom.Mesh):continue
        parent=node.GetParent();k=parent.GetName()
        displacement=np.asarray(parent.GetAttribute('xformOp:translate').Get(192))
        assert np.allclose(displacement@R/unit,M[k]['delta'],atol=2.e-5),k
        m=UsdGeom.Mesh(node)
        p=np.ascontiguousarray(np.asarray(m.GetPointsAttr().Get())@R/unit+[36.365,0.,0.],dtype='f')
        n=np.ascontiguousarray(np.asarray(m.GetNormalsAttr().Get())@R,dtype='f')
        uv=np.array(UsdGeom.PrimvarsAPI(node).GetPrimvar('st').Get(),dtype='f')
        index=np.array(m.GetFaceVertexIndicesAttr().Get(),dtype='i').reshape(-1,3)
        assert np.isfinite(p).all()and np.isfinite(n).all()and uv.shape==(len(p),2)
        assert index.min()>=0 and index.max()<len(p)
        rows.append((k,node.GetName(),p,n,uv,index))
    assert {q[0]for q in rows}==M.keys()
    return rows

def transforms(rows):
    a=next(q for q in rows if q[0]=='engine1')
    xyz=a[2].astype('d')
    centre=xyz.mean(0)
    instances={}
    for k,label,x,n,uv,i in rows:
        if k not in ('engine2','engine3','engine4'):continue
        exact=x.astype('d')
        q=exact.mean(0)
        u,d,vt=np.linalg.svd((xyz-centre).T@(exact-q))
        m=u@vt
        assert np.linalg.det(m)>.999999
        assert np.max(abs(a[3]@m-n))<.000001 and np.array_equal(a[4],uv) and np.array_equal(a[5],i)
        matrix=np.eye(4);matrix[:3,:3]=m;matrix[3,:3]=q-centre@m
        error=np.linalg.norm(xyz@m+matrix[3,:3]-exact,axis=1).max()
        assert error<.00002
        instances[k]=matrix.ravel().tolist()
        msg('Engine instance',k,'worst error in metres',error)
    assert len(instances)==3
    return instances

def bake(rows,instances,samples,visible=None):
    src=Path('scripts/pocket_bake.cpp')
    if visible is None:
        key=hashlib.sha256(src.read_bytes()+source.read_bytes())
        visible=len(rows)
    else:
        key=hashlib.sha256(src.read_bytes()+str(visible).encode())
        for k,label,x,n,uv,i in rows:
            key.update((k+label).encode())
            for a in (x,n,i):key.update(np.ascontiguousarray(a).view('u1'))
    name='visibility-'+str(samples)+'-'+key.hexdigest()[:14]
    file=out/(name+'.npy')
    if file.exists():return np.load(file)
    binary=out/(name+'.so')
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17','-pthread',str(src),'-o',str(binary)],check=True)
    lib=ctypes.CDLL(str(binary.resolve()))
    run=lib.shade
    pi,pt=ctypes.c_int,ctypes.c_void_p
    run.restype=pi;run.argtypes=[pi,pt,pt,pt,pi,pt,pi,pi,pt]
    # Two distinct components. The bottom sheet sees an overhead plate,
    # but must not be darkened by that plate when the pieces are separate.
    v=np.array([[0,0,0],[.1,0,0],[0,.1,0],[-60,-60,.11],[60,-60,.11],[0,60,.11]],dtype='f')
    n=np.tile(np.array([[0,0,1]],dtype='f'),(6,1))
    g=np.array([0,0,0,1,1,1],'u1');t=np.arange(6,dtype='i')
    ao=np.zeros((6,2),'f')
    assert run(6,v.ctypes.data,n.ctypes.data,g.ctypes.data,2,t.ctypes.data,64,1,ao.ctypes.data)>0
    assert (ao[:3,0]<.35).all()and (ao[:,1]==1.).all()and (ao[3:,0]==1.).all(),ao
    points=[];normals=[];ids=[];indices=[];values=[]
    s=0
    for j,(k,label,x,n,uv,i) in enumerate(rows):
        points.append(x);normals.append(n);ids.append(np.full(len(x),list(M).index(k),'u1'))
        indices.append(i+s)
        values.append(np.full((len(x),2),-1 if k in instances or j>=visible else 0,'f'));s+=len(x)
    v,n,g,t,ao=[np.ascontiguousarray(np.concatenate(arr)) for arr in (points,normals,ids,indices,values)]
    assert v.dtype==n.dtype==ao.dtype==np.dtype('f') and t.dtype==np.dtype('i') and g.dtype==np.dtype('u1')
    count=int((ao[:,0]>=0).sum());threads=int(os.environ.get('THREADS','4'))
    msg('Visibility',len(v),'points',len(t),'faces',count*samples,'rays',threads,'threads')
    start=time.monotonic()
    size=run(len(v),v.ctypes.data,n.ctypes.data,g.ctypes.data,len(t),t.ctypes.data,samples,threads,ao.ctypes.data)
    assert size>1 and np.isfinite(ao).all()and np.max(ao)<=1.00001
    assert (ao[:,0]<=ao[:,1]+1.e-6).all()and (ao[:,0]>=0).sum()==count
    msg('Hierarchy',size,'nodes',round(time.monotonic()-start,1),'seconds')
    np.save(file,ao)
    return ao

def pack(v,n,uv,light,indices):
    order=np.arange(len(v),dtype='u4')
    tri=np.ascontiguousarray(indices.ravel(),'u4')
    ordered=np.empty_like(tri)
    opt.optimize_vertex_cache(ordered,tri,vertex_count=len(v))
    used=opt.optimize_vertex_fetch(order,ordered,np.arange(len(v),dtype='u4'))
    order=order[:used]
    assert ordered.max()<used
    p=v[order]
    low=p.min(0);step=np.maximum(np.ptp(p,axis=0)/65535,1.e-12)
    z=np.rint((p-low)/step).clip(0,65535).astype('u2')
    deviation=float(np.abs(p-(low+z*step)).max())
    tex=uv[order]
    off=tex.min(0);scale=np.maximum(np.ptp(tex,axis=0)/65535,1.e-12)
    q=np.rint((tex-off)/scale).clip(0,65535).astype('u2')
    buf=np.zeros((used,16),dtype='u1')
    buf.view('u2')[:,:3]=z
    buf.view('u2')[:,6:8]=q
    buf[:,8:11]=np.rint(n[order].clip(-1,1)*127).astype('i1').view('u1')
    buf[:,6:8]=np.rint(light[order].clip(0,1)*255).astype('u1')
    vb=opt.encode_vertex_buffer(buf);ib=opt.encode_index_buffer(ordered)
    args=[0,0,used,len(tri),16,len(vb),len(ib),np.concatenate((low,step,off,scale)).tolist()]
    return args,vb+ib,deviation

def build():
    opt.encode_vertex_version(0);opt.encode_index_version(1)
    rows=read()
    instances=transforms(rows)
    ao=bake(rows,instances,int(os.getenv('PASSES','48')))
    offset=0;peak=0;meshes=[];pieces=[];triangles=0
    for group,label,p,n,uv,indices in rows:
        light=ao[offset:offset+len(p)];offset+=len(p)
        triangles+=len(indices)
        if group in instances:continue
        assert light.min()>=0
        args,blob,error=pack(p,n,uv,light,indices)
        peak=max(peak,error)
        meshes.append(dict(group=group,material=label,stream=args))
        pieces.append(blob)
    assert offset==len(ao) and peak<.00065
    geometry=zlib.compress(b''.join(pieces),7)
    textures={}
    with zipfile.ZipFile(source) as z:
        for path in z.namelist():
            if not path.endswith('.png'):continue
            label=Path(path).stem
            pic=Image.open(BytesIO(z.read(path))).convert('RGB')
            outbuf=BytesIO()
            if label in ('Lacquer','Finish'):
                pic.save(outbuf,'WEBP',method=6,lossless=True)
            else:
                pic.save(outbuf,'WEBP',method=5,quality=95)
            textures[label]=b64(outbuf.getvalue())
    from scipy.spatial import ConvexHull
    support=bytearray()
    for k,item in M.items():
        p=np.concatenate([row[2] for row in rows if row[0]==k])
        points=np.unique(p,axis=0)
        if len(points)>20:points=points[ConvexHull(points,qhull_options='QJ').vertices]
        item['bounds']=len(points)
        # 2 mm precision on the framing supports. All directions fit int16.
        q=np.rint((points-[36,0,8])*500.)
        assert np.max(abs(q))<32768
        support+=q.astype('<i2').tobytes()
    block=dict(groups=M,systems=FAMILIES,instances=instances,meshes=meshes,triangles=triangles,
               support=b64(zlib.compress(support,7)),
               worst_m=peak,geometry=b64(geometry),maps=textures)
    dest=out/'Aircraft.json'
    dest.write_text(code(block))
    msg('Output',len(rows),'draws',triangles,'triangles',peak,'maximum error',len(geometry),'geometry bytes',dest.stat().st_size,'total')
if __name__=='__main__':build()
