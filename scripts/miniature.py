"""Quick Look decks and outdoor model. Derived only from the Atlas meshes.
All geometry here is prepared in aircraft metres. The USD writer sets the scale.
"""
from scale_data import *
from section import section,point,HULL
from PIL import Image,ImageOps
from functools import lru_cache
import meshoptimizer as opt
from collections import defaultdict,Counter
from math import pi
import re,time

# Eight local textures avoid atlas bleed between the curved shell sections.
def pressure(sign):
    side='R' if sign>0 else 'L'
    stations=np.unique(np.r_[bands,[r[0] for r in HULL],.002,.008,.02,.036,np.arange(.1,6,.086),
                                      np.arange(6,14,.32),np.arange(15,50,1.),
                                      np.arange(50,65,.4),np.arange(65,70.34,.2)])
    stations=np.unique(np.round(stations,6))
    t=np.linspace(-pi/2,pi/2,41)
    mid=np.array([section(x)[3] for x in stations])
    V=np.array([[point(x,a,sign)for a in t] for x in stations])
    # Compute continuous normals even at the texture seams and centreline.
    dx=np.gradient(V,stations,axis=0)
    dt=np.gradient(V,t,axis=1);dt[:,[0,-1],2]=0.
    N=unit(np.cross(dt,dx)*sign)
    N[0]=[-1,0,0]
    theta=np.arctan2(V[:,:,2]-mid[:,None],V[:,:,1]*sign).clip(-pi/2,pi/2)/pi+.5
    theta[0]=theta[1]
    for b,(start,end) in enumerate(zip(bands,bands[1:])):
        choose=(stations>=start)&(stations<=end)
        v,n=V[choose],N[choose]
        u=(ux(v[:,:,0])-b*TILE+PAD)/(TILE+2*PAD)
        uv=np.stack([u,theta[choose]],-1)
        a=np.arange(v.shape[0]*len(t)).reshape(-1,len(t))[:-1,:-1].ravel()
        i=np.stack([a,a+1,a+1+len(t),a,a+len(t)+1,a+len(t)],axis=-1).reshape(-1,3)
        if b==0:i=i[i[:,1]>=len(t)]
        if sign<0:i=i[:,[0,2,1]]
        yield 'Hull_'+side+str(b),v.reshape(-1,3),n.reshape(-1,3),uv.reshape(-1,2),i

def lookup_surface(key,name,path,kind):
    if key in ('skinL','skinR'):return None
    opened=kind!='outside'
    anatomy=kind=='separated'
    if key.startswith(('wing','cap')):
        if 'Movement caution' in name or 'ld, seams' in name:return None
        cat=path[-1].split(' • ')[-1]
        if cat in ('Flight controls','Wing box & fairings','Track covers') or 'fixed wing upper cover' in name:
            return .014
        if cat=='Finish & stencils':return .001
        if (opened and key=='wingL') or anatomy:
            if cat=='Wing structure':return .021
            if 'drives' in name or 'Leading edge' in name or 'actuator' in name:return .125
        return None
    if key.startswith('pylon'):return .019 if 'Fasteners' not in name else None
    if key.startswith(('fin','tail')):
        if len(path)>2 and not anatomy:return None
        if 'Crane' in name:return .00023
        if len(path)>2:return .13
        if 'wick' in name or 'lamp' in name:return .052
        return .01
    if key.startswith(('nose','bt','wt')):
        if any(s in name for s in ('Moulded','Brake lines','Carbon discs')):return None
        if 'Tyre' in name:return .015
        return .045
    if key.startswith('keel'):return .021
    if key in ('aerial','exh'):return .017
    if key.startswith('cowl'):
        if 'Danger lines' in name or 'Latches' in name:return None
        return .010
    if key.startswith('engine'):
        if 'LP fan' in name or 'Spinner' in name:return .007
        if 'Bypass • Outlet' in name or 'Bypass • Fan frame' in name:return .03
        if (anatomy or (opened and key in ('engine1','engine2'))):
            if any(s in name for s in (' • plate',' • ID','Harness','hardware','bolts','Flanges','Bolts','orifice')):return None
            if any(w in name for w in ('Double wall','casing','Conical disc','splitter','tiled liner','bearing housing','Long shaft','quill','flange')):
                return .0065
            if 'Rotor blades' in name or 'Stator' in name:return .0095
            return .018
        return None
    if not opened:return None
    if key=='section' and 'Section • E' in name:return .0075
    if path[0].startswith('Seats'):
        if name.startswith('Locator'):return None
        return .026
    if key in ('Mroof','Uroof'):
        if 'Services' in name:return None
        return .13
    if key=='bodyR' and not anatomy:return None
    if key in ('bodyL','bodyR') and 'Rolled stringers' in name:return .011
    if key in ('bodyL','bodyR','trimL','trimR','stairs','spiral','flight','av','rad','power','crew'):
        return .044
    if key in ('hold','Mduct','Uduct','LDroof','LDpanels','CCroof','box','water','cool'):return .095
    return .062

def tint(m):
    p=m['pbrMetallicRoughness']
    c=col(m)
    if m.get('alphaMode')=='BLEND':c[:]=[32,61,83]
    return (*map(int,c),int(255*p.get('roughnessFactor',.5)),int(255*p.get('metallicFactor',0.)))

# Both metallic/roughness and colour maps share identical UVs. Four-pixel
# padding stops filtering between adjacent insignia at small sizes.
class Paint:
    def __init__(self):
        self.palette={}
        self.images={}
        self.rgb=np.full((2048,2048,3),205,dtype='u1')
        self.pbr=np.full_like(self.rgb,[255,125,0])
    def map(self,lib,m,uv,count):
        color=tint(m);texture=m['pbrMetallicRoughness'].get('baseColorTexture',{}).get('index')
        if texture is None or uv is None:
            if color not in self.palette:
                k=len(self.palette);assert k<1024
                x,y=16*(k%128),16*(k//128)
                self.rgb[y:y+16,x:x+16]=color[:3]
                self.pbr[y:y+16,x:x+16]=[255,*color[3:]]
                self.palette[color]=(x+8,y+8)
            q=np.full((count,2),self.palette[color],dtype='f')
        else:
            key=lib,texture,color
            if key not in self.images:
                k=len(self.images)
                W=192
                assert k<100
                x,y=(k%10)*W,128+(k//10)*W
                pic=Image.fromarray(bitmap(lib,texture)).resize((W-8,W-8),Image.Resampling.LANCZOS)
                self.rgb[y:y+W,x:x+W]=np.pad(np.asarray(pic),((4,4),(4,4),(0,0)),mode='edge')
                self.pbr[y:y+W,x:x+W]=[255,*color[3:]]
                self.images[key]=(x+4,y+4)
            q=np.clip(uv,0.,1.)*184+np.asarray(self.images[key])
        q=q/2048;q[:,1]=1.-q[:,1]
        return q
    def save(self):
        for label,data in (('Lacquer',self.rgb),('Finish',self.pbr)):
            Image.fromarray(data).save(out/(label+'.png'))
        print('Palette',len(self.palette),'colours and',len(self.images),'textures',flush=True)

def prune(v,tri,error):
    if len(tri)<=6 or error<=0:return tri
    out=np.empty_like(tri)
    n=opt.simplify(out,tri,v,target_index_count=6,
                   target_error=error,options=opt.SIMPLIFY_PRUNE|opt.SIMPLIFY_ERROR_ABSOLUTE)
    return out[:n]

def edge_weld(v,n,tr,error):
    # Some machined billets have split normals at every face. Collapse by
    # position first, then recover the right original normal at each crease.
    # Limit vertex quantisation to 25 micrometres on the full size airframe.
    _,src,rev=np.unique((v*20000).round().astype('i').view('V12').ravel(),
                        return_index=True,return_inverse=True)
    if len(src)>.965*len(v):return prune(v,tr,error)
    resized=rev[tr].astype('u4')
    idx=prune(v[src],resized,error).reshape(-1,3)
    if len(idx)==0:return np.array([],dtype='u4')
    ind=src[idx]
    joined=v[ind]
    cross=np.cross(joined[:,1]-joined[:,0],joined[:,2]-joined[:,0])
    face=np.repeat(unit(cross),3,axis=0)
    ids=idx.ravel()
    sorted_rows=np.argsort(rev)
    offs=np.r_[0,np.cumsum(np.bincount(rev,minlength=len(src)))]
    counts=offs[ids+1]-offs[ids]
    base=offs[ids]
    best=sorted_rows[base]
    adj=np.flatnonzero(counts>=2)
    if len(adj)>0:
        weights=np.sum(n[best]*face,axis=1)
        for k in range(1,min(9,int(counts.max()))):
            alt=sorted_rows[base[adj]+k]
            d=np.sum(n[alt]*face[adj],axis=1)
            improve=d>weights[adj]
            best[adj[improve]]=alt[improve]
            weights[adj[improve]]=d[improve]
            adj=adj[counts[adj]>k+1]
            if not len(adj):break
    return best.astype('u4')

def shell_geometry(vertex,normal,uv,tri,T):
    M=T[:3,:3]
    v=vertex@M.T+T[:3,3]
    n=normal@np.linalg.inv(M)
    if np.linalg.det(M)<0:tri=tri[:,[0,2,1]]
    return v,unit(n),uv,tri

def build(kind='outside',quality=1.):
    start=time.monotonic()
    atlas=Paint()
    data=defaultdict(list)
    totals=Counter();seen=Counter()
    @lru_cache(maxsize=16384)
    def part(l,i,e):
        f=files[l]
        bits=[]
        for px in f.meshes[i]['primitives']:
            v,n,uv,tr,m=f.geometry(px)
            if np.ptp(v,axis=0).max()<e*.8:continue
            if e>.03 and (len(tr)<12 and np.ptp(v,axis=0).max()<.22):continue
            if e>=.022 and uv is None and len(tr)>96:
                idx=edge_weld(v,n,tr,e)
            elif uv is None and e>=.009 and len(tr)>384:
                idx=edge_weld(v,n,tr,e*.81)
            else:
                idx=prune(v,tr,e)
            if not len(idx):continue
            use,remap=np.unique(idx,return_inverse=True)
            section=remap.astype('i').reshape(-1,3)
            st=atlas.map(l,m,uv[use] if uv is not None else None,len(use))
            bits.append((v[use],n[use],st,section))
        return bits
    for key,name,path,l,i,T in objects('41' if kind=='cut' else '42'):
        e=lookup_surface(key,name,path,kind)
        if e is None:continue
        bits=part(l,i,e/quality)
        if not bits:continue
        seen[key]+=1
        for bit in bits:
            v,n,uv,tri=shell_geometry(*bit,T)
            totals[key]+=len(tri)
            data[(key,'Details')].append((v,n,uv,tri))
    for j in ('R',) if kind=='cut' else ('R','L'):
        key='skin'+j
        for label,*geo in pressure(1 if j=='R' else -1):
            totals[key]+=len(geo[3])
            data[(key,label)].append(geo)
            # Back the shell with a separate inward-facing liner. Reading
            # exterior lettering backwards from inside is avoided even when
            # the matching sidewall and insulation layer have lifted clear.
            if kind!='outside':
                v,n,uv,q=geo
                inner=label.replace('Hull','Inner')
                data[(key,inner)].append((v-.008*n,-n,uv,q[:,[0,2,1]]))
                totals[key]+=len(q)
    atlas.save()
    print('Parts',seen.total(),'in',len(data),'batches, triangles',totals.total(),'took',round(time.monotonic()-start,1),'s')
    print('Geometry',dict(totals.most_common()),flush=True)
    records={}
    for key,bits in data.items():
        vertices=[];normals=[];st=[];indices=[];offset=0
        for v,n,q,i in bits:
            vertices.append(v);normals.append(n);st.append(q);indices.append(i+offset)
            offset+=len(v)
        v,n,uv,ix=[np.concatenate(a,axis=0).astype(dt)for a,dt in zip((vertices,normals,st,indices),('f','f','f','i'))]
        records[key]=(v,n,uv,ix)
    print(sum(len(a[0]) for a in records.values()),'vertices',flush=True)
    return records,totals

if __name__=='__main__':build(os.environ.get('KIND','outside'),float(os.getenv('QUALITY','1')))
