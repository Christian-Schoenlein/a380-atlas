"""Section return masks and refined curved cabin ceilings from the native GLB."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from miniature import files,objects,Paint,edge_weld,shell_geometry
import meshoptimizer as opt

def hidden(key,name,path):
    if key=='flight':
        return 'Forward pressure shell return' in name or 'Forehead stringers' in name or 'Flight deck FR' in name
    if key=='pilot':
        return 'shoulder lining' in name or 'crown vault' in name
    if key=='hold':
        return 'starboard impact panels' in name
    if key not in ('main','upper'):return False
    if name.startswith(('GM12','GM13','GM43','GM44','GU12','GU13','GU22','GU23','GU31','GU32','GU41')):return True
    if name.startswith(('WC U1','WC U2')) and name.endswith(('Side panels','Rear panel','Headliner','Window sill','Door','Portal')):return True
    if name.startswith(('WC M','WC U3')) and name.endswith(('Door','Portal')):return True
    return 'floor & side' in path[0] and name.startswith(('UL','UR','ML','MR'))

def surfaces():
    masks={}
    roofs={'Mroof':[],'Uroof':[],'trimL':[],'trimR':[]}
    palette=Paint()
    for key,name,path,lib,i,T in objects('42'):
        if key=='hold' and 'inner cargo door fittings' in name:key='cargoDoors'
        roof=key in roofs
        if roof:
            if any(w in name for w in ['Services','Ceiling mouldings','Row markers','Stay arms']):continue
        elif key!='cargoDoors' and not hidden(key,name,path):continue
        for primitive in files[lib].meshes[i]['primitives']:
            p,n,uv,ix,mat=files[lib].geometry(primitive)
            if not roof:
                masks.setdefault(key,[]).append((p@T[:3,:3].T+T[:3,3]).astype('f'))
                continue
            lamp=any(t in mat['name'] for t in ('Quartz','diffuser','Sill lighting','Lightboxes'))
            eps=.011 if lamp else .028 if 'Ceiling' in name else .023
            if 'Satin insert' in mat['name'] or 'Brushed rail' in mat['name']:eps=.05
            if key.startswith('trim'):
                eps=.008 if name.startswith('One-piece') else .013 if 'Window reveals' in name else .023
            reduced=edge_weld(p,n,ix,eps)
            if not len(reduced):continue
            ids,idx=np.unique(reduced,return_inverse=True)
            st=palette.map(lib,mat,None,len(ids))
            v,n,q,tr=shell_geometry(p[ids],n[ids],st,idx.reshape(-1,3),T)
            roofs[key].append((v,n,q,tr,np.full(len(ids),lamp,dtype=bool)))
    return {k:cKDTree(np.concatenate(data)) for k,data in masks.items()},roofs,(Image.fromarray(palette.rgb),palette.pbr)

def merged(parts):
    p,n,uv,tr,lit=zip(*parts)
    i=np.concatenate([t+j for t,j in zip(tr,np.cumsum([0]+[len(q) for q in p[:-1]]))]).astype('u4').ravel()
    p=np.concatenate(p).astype('f')
    n=np.concatenate(n)
    uv=np.concatenate(uv)
    low=p.min(0)
    step=np.maximum(np.ptp(p,axis=0)/65535,1.e-12)
    out=np.zeros((len(p),16),dtype='u1')
    out.view('u2')[:,:3]=np.rint((p-low)/step).clip(0,65535).astype('u2')
    out[:,8:11]=np.rint(n.clip(-1,1)*127).astype('i1').view('u1')
    out[:,6]=np.clip(.82+.16*np.abs(n[:,2]),0,1)*255
    out[:,7]=np.clip(.85+.13*np.abs(n[:,2]),0,1)*255
    ordered=np.empty_like(i)
    opt.optimize_vertex_cache(ordered,i,vertex_count=len(p))
    return out,ordered,p,np.r_[low,step].tolist(),uv,np.concatenate(lit)
