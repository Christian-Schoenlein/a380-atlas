"""Reproject the livery, windows, joints and lettering to the Quick Look skins."""
from scale_data import *
from section import section,point
from scipy.ndimage import map_coordinates
from PIL import Image,ImageOps
import ctypes as ct
import subprocess

source=Path('scripts/wrap.cpp')
dll=out/'wrap.so'
if not dll.exists() or dll.stat().st_mtime<source.stat().st_mtime:
    subprocess.run([os.environ.get('CXX','clang++'),'-O3','-fPIC','-shared','-std=c++17',str(source),'-o',str(dll)],check=True)
lib=ct.CDLL(str(dll));P=ct.c_void_p
draw=lib.draw;draw.restype=None;draw.argtypes=[P,P,ct.c_int,P,P,ct.c_int,ct.c_int,P,P,P,ct.c_int,ct.c_int]
xs=np.unique(np.r_[np.linspace(0,5,901),np.linspace(5,14,301),np.linspace(14,44,121),np.linspace(44,LIMIT,750)])
zmid=np.array([section(x)[3] for x in xs])
angles=np.linspace(-np.pi/2,np.pi/2,161)
radii=[]
for x,m in zip(xs,zmid):
    bx,by,bz=np.array([point(x,t) for t in angles]).T
    radii.append(np.interp(angles,np.arctan2(bz-m,by),np.hypot(by,bz-m)))
radii=np.array(radii)
ss=int(os.getenv('SS','2'))
W,H=ss*TILE*4,ss*1536
sel=os.getenv('SIDE','LR')
for side,sign in [('L',-1),('R',1)]:
    if side not in sel:continue
    canvas=np.full((H,W,3),[242,244,246],dtype=np.uint8)
    canvas[:,int(ux(60)*ss):]=[0,27,65]
    depth=np.full((H,W),-1.,dtype='f')
    for key,name,tree,l,i,T in objects('42'):
        if key!='skin'+side:continue
        f=files[l]
        for prim in f.meshes[i]['primitives']:
            v,n,uv,tri,mat=f.geometry(prim)
            p=v@T[:3,:3].T+T[:3,3]
            x=p[:,0]
            mid=np.interp(x,xs,zmid)
            theta=vy(p,mid,sign)
            rad=map_coordinates(radii,[np.interp(x,xs,np.arange(len(xs))),theta*(len(angles)-1)],order=1,mode='nearest')
            z=np.hypot(p[:,1],p[:,2]-mid)-rad
            if ' · ' in name or 'Star Alliance' in name:z+=.003
            if 'lap' in name.lower():z+=.0001
            q=np.ascontiguousarray(np.column_stack([ss*ux(x),(1.-theta)*H,z]),dtype='f')
            paint=col(mat)
            if mat.get('alphaMode')=='BLEND':
                paint[:]=[22,45,65] if 'Heated' in mat['name'] else [25,40,59]
            pbr=mat['pbrMetallicRoughness']
            tex=pbr.get('baseColorTexture',{}).get('index')
            if tex is not None:
                assert uv is not None
                src=bitmap(l,tex);sy,sx=src.shape[:2]
                uv=np.ascontiguousarray(uv,dtype='f')
                extra=uv.ctypes.data,src.ctypes.data,sx,sy
            else:extra=None,None,0,0
            draw(q.ctypes.data,tri.ctypes.data,len(tri),depth.ctypes.data,canvas.ctypes.data,W,H,paint.ctypes.data,*extra)
    missing=(depth<=-.999).mean()
    print('Shell',side,'uncovered pixels %.5f%%'%(100*missing),flush=True)
    im=Image.fromarray(canvas).resize((4*TILE,H//ss),Image.Resampling.LANCZOS)
    im.save('qa/surface-'+side+'.png')
    padded=Image.fromarray(np.pad(np.array(im),((0,0),(PAD,PAD),(0,0)),mode='edge'))
    for b in range(4):
        rect=(b*TILE,0,(b+1)*TILE+2*PAD,im.height)
        padded.crop(rect).save(out/f'Hull_{side}{b}.png',compress_level=8)
    del canvas,depth
    # For the cutaway and exploded display the inner side is visible.
    # Preserve the openings but discard exterior-only signs and markings.
    import cv2
    arr=np.array(im)
    clear=cv2.inRange(arr,(17,35,53),(30,51,70))
    count,labels,stats,_=cv2.connectedComponentsWithStats(clear)
    ids=np.flatnonzero((stats[:,4]>=40)&(stats[:,4]<90000))
    glass=np.isin(labels,ids).astype('u1')
    reveal=cv2.dilate(glass,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))
    back=np.full_like(arr,(182,190,183))
    back[reveal==1]=(102,113,121)
    back[glass==1]=(33,49,65)
    pad=Image.fromarray(np.pad(back,((0,0),(PAD,PAD),(0,0)),mode='edge'))
    for b in range(4):
        rect=(b*TILE,0,(b+1)*TILE+2*PAD,im.height)
        pad.crop(rect).resize((1024,768),Image.Resampling.LANCZOS).save(out/f'Inner_{side}{b}.png')
    print(side,len(ids),'interior details',flush=True)
