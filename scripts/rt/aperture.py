"""Compress measured directional openings over a mechanical assembly.

For each hemisphere, pre-integrate visibility over the reflection lobe at
four GGX roughnesses. Store a short sum of filtered vector-quantized lobes
per receiver. The basis comes from the actual visibility masks of that
assembly and is independent of the viewing positions.
"""
import numpy as np
from scipy.sparse import csr_matrix
import time

def directions(side,sub=1):
    m=side*sub
    v,u=(np.indices((m,m),dtype='f')+.5)*(2/m)-1
    x=.5*(u+v); y=.5*(u-v)
    p=np.stack([x,y,1-abs(x)-abs(y)],axis=-1).reshape(side,sub,side,sub,3)
    p=p.transpose(0,2,1,3,4).reshape(-1,3)
    length=np.linalg.norm(p,axis=1)
    return p/length[:,None],length**(-3.)

def filters():
    # W is the central reflection direction, clipped to the hemisphere.
    # Integrate D(h) G(v,l) F(v,h) against the solid angle of each subtile.
    # Terms independent of the incident ray cancel upon normalization.
    hemi,_=directions(16)
    v=hemi*np.array([-1,-1,1],'f')
    l,area=directions(16,3)
    nv=v[:,2,None];nl=l[None,:,2]
    vh=np.sqrt(np.clip(.5+.5*(v@l.T),1.e-7,1.))
    nh2=np.minimum(1.,((nv+nl)*.5/vh)**2)
    fresnel=.42+.58*(1-vh)**5
    response=[]
    for roughness in [.12,.24,.36,.48]:
        a=roughness**4
        ggx=(1.-(1.-a)*nh2)**-2
        smith=nl/(nl*np.sqrt(a+(1.-a)*nv**2)+nv*np.sqrt(a+(1.-a)*nl**2))
        kernel=(area*smith*ggx*fresnel).reshape(256,256,9).sum(2)
        response.append(kernel/kernel.sum(axis=1,keepdims=True))
    return np.array(response,dtype='f').transpose(2,1,0).copy()

def closest(x,centres):
    distance=np.einsum('ij,ij->i',centres,centres)*.5
    result=np.empty(len(x),'i')
    for i in range(0,len(x),8192):
        score=x[i:i+8192]@centres.T
        score-=distance
        result[i:i+len(score)]=np.argmax(score,axis=1)
    return result

def gather(labels,rows):
    n=len(labels)
    counts=np.bincount(labels,minlength=rows)
    weights=(1./np.maximum(1,counts)).astype('f')[labels]
    return csr_matrix((weights,(labels,np.arange(n,dtype='i'))),shape=(rows,n))

def learn(features,k,rng):
    # Deterministic initialization and a bounded training set keep the
    # encoding time independent of the uncompressed triangle count.
    train=features[rng.choice(len(features),min(49152,len(features)),replace=False)]
    centres=train[rng.choice(len(train),k,replace=len(train)<k)]
    for _ in range(10):
        labels=closest(train,centres)
        matrix=gather(labels,k)
        new=matrix@train
        empty=np.flatnonzero(np.diff(matrix.indptr)==0)
        if len(empty):new[empty]=train[rng.integers(len(train),size=len(empty))]
        centres=new
    return closest(features,centres)

def lobe_bank(mask,levels=3,bits=10):
    t=time.perf_counter()
    kernel=filters()
    # Minimize reconstruction error where curved reflections contain
    # contrast, including the horizon around grazing incidence.
    basis=kernel*np.array([.56,1.,1.,.72],'f')
    b=basis.reshape(256,-1)
    e,v=np.linalg.eigh(b@b.T)
    projection=(v[:,-48:]*np.sqrt(e[-48:])).copy()
    shifts=(np.arange(16,dtype='<u4')*2)
    x=np.empty((len(mask),256),'f')
    for i in range(0,len(x),32768):
        block=mask[i:i+32768]
        x[i:i+len(block)]=((block[:,:,None]>>shifts)&3).reshape(-1,256)
    x/=3.
    code=np.zeros(len(mask),'<u4')
    k=1<<bits
    blocks=[]
    rng=np.random.default_rng(970)
    for j in range(levels):
        features=x@projection
        ids=learn(features,k,rng)
        centres=gather(ids,k)@x
        code|=ids.astype('u4')<<(bits*j)
        for i in range(0,len(x),16384):x[i:i+16384]-=centres[ids[i:i+16384]]
        bank=(centres@kernel.reshape(256,-1)).reshape(k,256,4)
        scale=255 if j==0 else 127
        val=np.rint(bank*scale+(0 if j==0 else 128))
        blocks.append(np.clip(val,0,255).astype('B'))
        r=(x[::32]@kernel.reshape(256,-1)).reshape(-1,4)
        print('layer',j+1,'RMS',np.round(np.sqrt((r*r).mean(0)),4),
              'elapsed',round(time.perf_counter()-t,1),'s',flush=True)
    pixels=np.stack(blocks).reshape(-1,32,16,16,4).transpose(0,2,1,3,4).copy()
    return code,pixels
