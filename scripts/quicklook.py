"""Write 1:100 (aircraft) or 1:250 (exploded tabletop) Apple models."""
import os,sys
# Keep the generated crates readable by the macOS and iOS system USD readers.
os.environ.setdefault('USD_WRITE_NEW_USDC_FILES_AS_VERSION','0.8.0')
from miniature import *
from pxr import Sdf,Usd,UsdGeom,UsdShade,Vt,Gf,UsdUtils,Kind
from math import sin,cos,radians
from separation import define,factor,progression
import argparse,zipfile,subprocess

p=argparse.ArgumentParser()
p.add_argument('kind',choices=['outside','cut','separated'],default='outside',nargs='?')
p.add_argument('--dest',type=Path,default=Path('build/scale'))
p.add_argument('--quality',type=float,default=1.)
p.add_argument('--yaw',type=float)
args=p.parse_args()
kind=args.kind
scheme={'outside':'A380','cut':'A380 Cutaway','separated':'A380 Assembly'}
target=args.dest.resolve()
target.mkdir(parents=True,exist_ok=True)
data,totals=build(kind,args.quality)
name=scheme[kind]
path=target/(name+'.usdz')
os.chdir(out)
crate='A380.usdc'
stage=Usd.Stage.CreateNew(crate)
scaled=kind=='separated'
metres=.004 if scaled else .01
UsdGeom.SetStageMetersPerUnit(stage,1.)
UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.y)
stage.SetStartTimeCode(0.0)
stage.SetEndTimeCode(384 if scaled else 0)
stage.SetTimeCodesPerSecond(24.);stage.SetFramesPerSecond(24.)
aircraft=UsdGeom.Xform.Define(stage,'/A380')
rootPrim=aircraft.GetPrim()
stage.SetDefaultPrim(rootPrim)
rootPrim.SetDisplayName(name)
rootPrim.SetDocumentation('Airbus A380-841 D-AIMK  •  Tabletop replica  •  1:'+str(round(1/metres))+'  •  Simplified from the Atlas study')
Usd.ModelAPI(rootPrim).SetKind(Kind.Tokens.component)
UsdGeom.Scope.Define(stage,'/A380/Materials')
vec=Sdf.ValueTypeNames
M={}
def paint(label):
    if label in M:return M[label]
    place='/A380/Materials/'+label
    mat=UsdShade.Material.Define(stage,place)
    surf=UsdShade.Shader.Define(stage,place+'/Surface')
    surf.CreateIdAttr('UsdPreviewSurface')
    mat.CreateSurfaceOutput().ConnectToSource(surf.ConnectableAPI(),'surface')
    read=UsdShade.Shader.Define(stage,place+'/Coordinates')
    read.CreateIdAttr('UsdPrimvarReader_float2')
    read.CreateInput('varname',vec.String).Set('st')
    read.CreateOutput('result',vec.Float2)
    def bitmap(tex,path,space):
        node=UsdShade.Shader.Define(stage,place+'/'+tex)
        node.CreateIdAttr('UsdUVTexture')
        node.CreateInput('file',vec.Asset).Set(Sdf.AssetPath(path))
        node.CreateInput('st',vec.Float2).ConnectToSource(read.ConnectableAPI(),'result')
        node.CreateInput('sourceColorSpace',vec.Token).Set(space)
        node.CreateInput('wrapS',vec.Token).Set('clamp')
        node.CreateInput('wrapT',vec.Token).Set('clamp')
        return node
    tex=bitmap('Colour','Lacquer.png' if label=='Details' else label+'.png','sRGB')
    tex.CreateOutput('rgb',vec.Float3)
    surf.CreateInput('diffuseColor',vec.Color3f).ConnectToSource(tex.ConnectableAPI(),'rgb')
    if label=='Details':
        f=bitmap('Specularity','Finish.png','raw')
        for pin,channel in (('roughness','g'),('metallic','b')):
            f.CreateOutput(channel,vec.Float)
            surf.CreateInput(pin,vec.Float).ConnectToSource(f.ConnectableAPI(),channel)
    else:
        surf.CreateInput('roughness',vec.Float).Set(.30)
        surf.CreateInput('metallic',vec.Float).Set(.045)
    M[label]=mat
    return mat

degrees=args.yaw if args.yaw is not None else (33. if kind=='outside' else 58. if scaled else 18.)
yaw=radians(degrees)
U=np.array([cos(yaw),-sin(yaw),0])
V=np.array([0.,0.,1.])
N=np.cross(U,V)
R=np.stack([U,V,N]).T
definitions=define()
if scaled:
    # Present the lifted decks from above without tipping the joined model.
    # Translate the opened display above the original contact plane.
    raise_all=aircraft.AddTranslateOp(UsdGeom.XformOp.PrecisionFloat)
    tilt=aircraft.AddRotateXOp(UsdGeom.XformOp.PrecisionFloat)
    raise_all.Set(Gf.Vec3f(0.,0.,0.));tilt.Set(0.)
    for frame in range(0,385,3):
        spread=progression(1+(192+frame)%384)
        angle=16.*spread*spread*(3.-2.*spread)
        tilt.Set(angle,time=frame)
        raise_all.Set(Gf.Vec3f(0.,.174*spread,0.),time=frame)
parents={};total=0
all_min=np.full(3,np.inf)
all_max=-all_min
def vec3(v):return Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(v,'f'))
def vec2(v):return Vt.Vec2fArray.FromNumpy(np.ascontiguousarray(v,'f'))
for (group,label),(v,n,uv,tri) in data.items():
    base='/A380/'+group
    if group not in parents:
        xf=UsdGeom.Xform.Define(stage,base)
        parents[group]=xf
        if group in definitions:
            row=definitions[group]
            xf.GetPrim().SetDisplayName(row['title'])
            if scaled:
                tr=xf.AddTranslateOp(UsdGeom.XformOp.PrecisionFloat)
                tr.Set(Gf.Vec3f(0.,0.,0.))
                offset=np.asarray(row['delta'])@R*metres
                for frame in range(0,385,3):
                    opened=progression(1+(192+frame)%384)
                    d=offset*factor(row,opened)
                    tr.Set(Gf.Vec3f(*map(float,d)),time=frame)
    m=UsdGeom.Mesh.Define(stage,base+'/'+label)
    q=(v-[36.365,0.,0.])@R*metres
    n=n@R
    assert np.isfinite(q).all() and np.isfinite(n).all() and np.isfinite(uv).all()
    assert tri.min()>=0 and tri.max()<len(v)
    # Discard accidental collapses after simplification and flush zero normals.
    a,b,c=q[tri[:,0]],q[tri[:,1]],q[tri[:,2]]
    keep=np.linalg.norm(np.cross(b-a,c-a),axis=1)>1.e-16
    tri=tri[keep]
    used,loc=np.unique(tri.ravel(),return_inverse=True)
    q,n,uv=q[used],n[used],uv[used]
    tri=loc.reshape(-1,3)
    n[np.linalg.norm(n,axis=1)<.01]=[0.,1.,0.]
    lo,hi=q.min(0),q.max(0)
    all_min=np.minimum(all_min,lo);all_max=np.maximum(all_max,hi)
    m.CreatePointsAttr(vec3(q))
    m.CreateNormalsAttr(vec3(n));m.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    m.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(tri),3,dtype='i')))
    m.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(tri.ravel(),dtype='i')))
    m.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    m.CreateDoubleSidedAttr(label=='Details')
    m.CreateExtentAttr(vec3(np.stack([lo,hi])))
    st=UsdGeom.PrimvarsAPI(m).CreatePrimvar('st',vec.TexCoord2fArray,UsdGeom.Tokens.vertex)
    st.Set(vec2(uv))
    UsdShade.MaterialBindingAPI.Apply(m.GetPrim()).Bind(paint(label))
    total+=len(tri)
stage.GetRootLayer().Save()
tmp=target/(kind+'-partial.usdz')
assets=[crate,'Lacquer.png','Finish.png',*(k+'.png' for k in M if k!='Details')]
if sys.platform=='darwin':
    if tmp.exists():tmp.unlink()
    subprocess.run(['usdzip',str(tmp),*assets],check=True)
else:
    assert UsdUtils.CreateNewUsdzPackage(Sdf.AssetPath(str(Path.cwd()/crate)),str(tmp))
view=Usd.Stage.Open(str(tmp))
assert view.GetDefaultPrim().GetName()=='A380'
assert UsdGeom.GetStageMetersPerUnit(view)==1.
for shader in view.Traverse():
    slot=shader.GetAttribute('inputs:file')
    if slot:assert slot.Get().resolvedPath,slot.Get()
items=[q for q in view.Traverse() if q.IsA(UsdGeom.Mesh)]
assert len(items)==len(data)
assert sum(len(UsdGeom.Mesh(q).GetFaceVertexCountsAttr().Get()) for q in items)==total
assert all(UsdShade.MaterialBindingAPI(it).ComputeBoundMaterial()[0] for it in items)
with zipfile.ZipFile(tmp) as z:
    assert z.testzip() is None
    assert z.namelist()[0].endswith('usdc')
    assert all(not x.startswith('/') for x in z.namelist())
    assert len(z.namelist())==3+len(M)-1
tmp.replace(path)
print(path,len(items),'meshes',total,'triangles',len(M),'materials',path.stat().st_size,'bytes',flush=True)
print('Axis-aligned bounds, m',all_min,all_max,'size',all_max-all_min,flush=True)
