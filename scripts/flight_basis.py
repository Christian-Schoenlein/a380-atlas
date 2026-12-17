"""Lossless change of morph basis for consumers with unsigned sliders.

glTF permits signed weights. Some importers choose the limits of an
animation by looking only at its first sample. Keep the whole imported
motion in [0, 1] without changing the bind pose or adding hidden frames.
"""
from functools import lru_cache
import numpy as np

def unipolar(w):
    # For each source vector d use span*d as its new delta, and combine
    # every offset*d into a single always-on target. Pick the smaller
    # endpoint as the offset to limit cancellation on long wings.
    w=np.asarray(w,dtype=np.float64)
    lo=w.min(0).clip(max=0)
    hi=w.max(0).clip(min=0)
    backward=abs(lo)>hi
    bias=np.where(backward,hi,lo)
    step=np.where(backward,lo-hi,hi-lo)
    step[step==0]=1.
    t=(w-bias)/step
    assert t.min()>=0 and t.max()<=1
    assert np.max(np.abs(w-(bias+t*step)))<1.e-12
    if np.any(bias):t=np.column_stack([t,np.ones(len(w))])
    return t.astype('f'),step,bias

def exporter(Base):
    class Unsigned(Base):
        def prepare(self,source,rows,w):
            self.motion=source
            self.bases={}
            for item in rows:
                if 'shapes'not in item:continue
                i=item['mesh']
                assert item['group']=='flight' and i not in self.bases
                start,n=item['shapes']
                self.bases[i]=unipolar(w[:,start:start+n])
        def delta(self,x,channel):
            array=np.ascontiguousarray(x,dtype='<f4')
            assert np.isfinite(array).all()
            pos=channel=='POSITION'
            view=self.data(array.tobytes(),34962,('VEC3',5126,pos))
            out=dict(bufferView=view,count=len(array),type='VEC3',componentType=5126)
            if pos:out.update(min=array.min(0).tolist(),max=array.max(0).tolist())
            return self.once('accessors',out)
        @lru_cache(maxsize=None)
        def geometry(self,f,i):
            if f is not self.motion or i not in self.bases:
                return super().geometry(f,i)
            time,step,bias=self.bases[i]
            original=f.meshes[i]
            # Do not embed the old, unused target streams in the new BIN.
            stripped=dict(original,primitives=[{k:v for k,v in p.items() if k!='targets'} for p in original['primitives']])
            try:
                f.meshes[i]=stripped
                key=super().geometry(f,i)
            finally:
                f.meshes[i]=original
            dst=self.doc['meshes'][key]
            dst['weights']=time[0].tolist()
            shifted=bool(np.any(bias))
            if shifted:dst['extras']['targetNames'].append('Flight datum')
            for p,q in zip(original['primitives'],dst['primitives']):
                old=p['targets']
                assert len(step)==len(old)
                targets=[{}for _ in range(time.shape[1])]
                for channel in ('POSITION','NORMAL'):
                    if shifted:correction=np.zeros_like(f.get(old[0][channel]),dtype='d')
                    for j,tgt in enumerate(old):
                        data=f.get(tgt[channel])
                        targets[j][channel]=self.delta(data*step[j],channel)
                        if shifted and bias[j]:correction+=data*bias[j]
                    if shifted:targets[-1][channel]=self.delta(correction,channel)
                q['targets']=targets
            return key
    return Unsigned
