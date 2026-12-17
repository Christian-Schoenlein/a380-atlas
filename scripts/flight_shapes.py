"""Write the deforming surfaces of the flight model as portable shape keys.

The native scene uses separate controls for bending, rolling and extending.
In the portable departure sequence, only some combinations are exercised.
Factor the actual weight curves into a smaller basis and place a bound on
the spatial residual of EVERY vertex throughout the sequence. This avoids
sending dozens of mostly redundant morph targets to small GPU front ends.
"""
import numpy as np
from pathlib import Path
import math

def factor(w,xyz,normals=None,eps=.000018):
    """Return time coefficients, spatial coefficients and worst error bounds."""
    w=np.asarray(w,dtype='d')
    x=xyz.reshape(len(xyz),-1)
    g=np.asarray(x,dtype='d')
    gram=g@g.T
    z=None
    if normals is not None:
        z=np.reshape(normals,(len(xyz),-1))
        q=z.astype('d')
        gram+=(q@q.T)*(.027**2)
    # Spatial Gram matrix, small even for the heaviest internal framework.
    lam,r=np.linalg.eigh(gram)
    keep=lam>max(1.e-23,float(lam.max())*1e-14)
    if not keep.any() or not np.any(w):return (np.empty((len(w),0)),np.empty((0,w.shape[1])),0.,0.)
    sigma=np.sqrt(lam[keep])
    weighted=(w@r[:,keep])*sigma
    u,d,vt=np.linalg.svd(weighted,full_matrices=False)
    # Obtain the actual spatial combinations by projecting the source
    # inputs. No inverse singular values are necessary, even near rest.
    peak=np.maximum(1e-9,np.abs(u).max(0))
    scale=(u.T@w)*peak[:,None]
    factors=u/peak
    # Use a conservative error envelope. For a given source target, the
    # largest displacement is independent of the frame used to weight it.
    pos=np.linalg.norm(xyz,axis=2).max(1).astype('d')
    nor=np.zeros_like(pos)if normals is None else np.linalg.norm(normals,axis=2).max(1).astype('d')
    for count in range(len(peak)+1):
        err=np.abs(w-factors[:,:count]@scale[:count])
        bound=float(np.max(err@pos));slope=float(np.max(err@nor))
        if bound<=eps and slope<=.00030:break
    else:
        # A very small coordinate axis can be linearly dependent in space
        # yet contribute nontrivial scalar weights. Keep it explicitly.
        subset=np.any(w!=0,axis=0)
        return w[:,subset],np.eye(w.shape[1])[subset],0.,0.
    return factors[:,:count],scale[:count],bound,slope

def combine(tensor,combos):
    return (combos@tensor.reshape(len(tensor),-1)).reshape(len(combos),-1,3).astype('f')

def builder(Asset,array):
    import bpy
    class Dynamic(Asset):
        def prepare(self,weights):
            self.weights=weights;self.result={}
            self.maxbounds=[0.,0.]
            self.counts=[0,0]
            self.peaks=[]
            self.lookup={}
            self.sequence={}
        def geometry(self,m):
            if m in self.meshes:return self.meshes[m]
            self.keys=[]
            if m in self.weights:
                poses=self.weights[m]
                activate=np.flatnonzero(np.max(np.abs(poses),axis=0)>1.e-9)
                self.counts[0]+=poses.shape[1]
                if len(activate):
                    base=array(m.vertices,'co')
                    normals=array(m.corner_normals,'vector')
                    normals[np.linalg.norm(normals,axis=1)<1.e-7]=(0,0,1)
                    temp=m.copy()
                    xy=[];ng=[]
                    for k in activate:
                        v=array(m.shape_keys.key_blocks[int(k)+1].data,'co')
                        temp.vertices.foreach_set('co',v.ravel());temp.update()
                        q=array(temp.corner_normals,'vector')
                        bad=np.linalg.norm(q,axis=1)<1.e-7
                        q[bad]=normals[bad]
                        xy.append(v-base);ng.append(q-normals)
                    bpy.data.meshes.remove(temp)
                    xy=np.asarray(xy);ng=np.asarray(ng)
                    w=poses[:,activate]
                    t,b,e,a=factor(w,xy,ng)
                    if len(b):
                        diffv=combine(xy,b)
                        diffn=combine(ng,b)
                        # Bound normal components for the signed byte stream.
                        size=np.maximum(np.max(np.abs(diffn),axis=(1,2))/1.99,1.)
                        diffv/=size[:,None,None];diffn/=size[:,None,None];t*=size[None,:]
                        self.keys=list(zip(diffv,diffn))
                        self.result[m]=t.astype('f')
                        self.counts[1]+=len(self.keys)
                        self.peaks.append([m.name,len(xy),len(b),e,a])
                        self.maxbounds=list(np.maximum(self.maxbounds,[e,a]))
            index=super().geometry(m)
            if self.keys:
                record=self.doc['meshes'][index]
                record['extras']={'targetNames':[f'Flight pose {i+1:02}'for i in range(len(self.keys))]}
                record['weights']=self.result[m][0].tolist()
            self.keys=[]
            return index
        def targets(self,mesh,primitive,vids,loops):
            if mesh in self.lookup:
                number=self.sequence.get(mesh,0);self.sequence[mesh]=number+1
                table=self.lookup[mesh]
                for i,j in enumerate(vids):
                    source=int(j)
                    if source in table and table[source] is None:table[source]=[number,i]
            if self.keys:
                primitive['targets']=[{'POSITION':self.access(v[vids],True),'NORMAL':self.access(n[loops])}for v,n in self.keys]
    return Dynamic
