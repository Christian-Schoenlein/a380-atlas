"""Tone the CC0 sky so the sun can be sampled as a separate directional source."""
import cv2,numpy as np
from pathlib import Path
src=Path('ref/kloofendal.hdr')
im=cv2.imread(str(src),-1)
assert im is not None,src
H,W,_=im.shape
# Preserve the chromaticity of the sun and bright clouds, cap the singular solar disc.
q=np.max(im,2)
u=im/np.maximum(np.ones_like(q),q/7)[:,:,None]
# Neutralize a fraction of skylight for a clean, slightly warm aluminium finish.
u=u*.762+np.mean(u,2)[:,:,None]*.238
p=np.clip((np.arange(H)/H-.455)/.052,0,1).astype('f')[:,None,None]
p=p*p*(3-2*p)
u=u*(1-p)+np.array([.88,.83,.76],np.float32)*p
cv2.imwrite('assets/afternoon.hdr',u)

