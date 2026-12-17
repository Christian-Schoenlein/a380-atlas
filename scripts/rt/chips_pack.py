"""Validate and compress the Cycles swatches in the WebGL material order."""
import base64,zlib,json
from pathlib import Path
import numpy as np
import OpenEXR
root=Path(__file__).resolve().parents[2]
table=root/'build/photometry'
source=root/'build/rt-chips/standards.exr'
v={k.split('.',1)[1]:c.pixels for p in OpenEXR.File(str(source)).parts for k,c in p.channels.items()}
n=len(json.loads((table/'coatings.json').read_text())['rows'])
w=80
assert np.max(abs(v['Material Index.X'][1::3,2::5]-np.arange(1,n+1)[:,None]))<1.e-6
assert np.max(abs(v['Normal.Z'][1::3,2::5]-(np.arange(w)+.5)/w))<1.e-5
def panel(im):
    x=im.reshape(n,3,w,5,3)
    return x[:,1,:,1:4].mean(2)
diffuse=panel(v['Diffuse Color'])
gloss=panel(v['Glossy Color'])
assert np.isfinite(diffuse).all() and np.isfinite(gloss).all()
assert np.max(abs(diffuse[:,:,1]-(diffuse[:,:,0]+diffuse[:,:,2])*.5))<.00002
for key,response in [('Diffuse',diffuse),('Glossy',gloss)]:
    measurement=panel(v[key+' Color']*(v[key+' Direct']+v[key+' Indirect']))
    error=np.abs(response-measurement)
    print(key,'uniform illumination MAE',error.mean(),'p99',np.quantile(error,.99))
    assert error.mean()<.007
# The diffuse term is exactly affine. Store the additional midtone
# measurement for coloured conductors, where the response is nonlinear.
coeff=np.concatenate((diffuse[:,:,[0,2]],gloss),axis=-1)
a=np.rint(np.clip(coeff,0.,1.)*65535).astype('<u2')
delta=a.copy()
delta[:,1:]-=a[:,:-1]
raw=delta.view('B').transpose(2,0,1).copy()
payload=zlib.compress(raw.tobytes(),9)
meta={'width':w,'count':n,'data':base64.b64encode(payload).decode('ascii')}
(table/'response.json').write_text(json.dumps(meta,separators=(',',':')))
print(n,'finishes,',w,'angles,',len(payload),'bytes')
