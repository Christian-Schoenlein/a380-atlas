"""Filter the source light maps for the three onboard lenses."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
import cv2

air=Path('../../../build/skyway/air')
a=np.asarray(Image.open('paint.png'))
# Bleed colour into the silhouette padding consumed by mip filtering.
# The runtime geometry determines actual coverage.
rgb=a[:,:,:3][tuple(distance_transform_edt(a[:,:,3]<220,return_distances=False,return_indices=True))]
Image.fromarray(rgb[576:]).resize((2400,990),Image.Resampling.LANCZOS).save('surface.webp',quality=97,method=6)
# Reassemble only the forward-facing sectors from the original globe.
w,h=4608,3072
x=np.arange(-w//2,w//2)
low=np.asarray(Image.open(air/'world.webp').convert('RGB'))
base=cv2.resize(low,(8192,4096),interpolation=cv2.INTER_CUBIC)[1024:,x%8192].astype('f')
for i in range(4):
    u=(x-5344)%8192-2048*i
    mask=(u>=0)&(u<2048)
    if not mask.any():continue
    tile=np.asarray(Image.open(air/('horizon.webp' if i==0 else f'sky-{i}.webp')).convert('L'))
    b=base[688:2800,mask]
    correction=tile[:,u[mask]+96]-b@np.array([.299,.587,.114],dtype='f')
    weight=np.clip(np.minimum(np.arange(2112),np.arange(2112)[::-1])/92,0,1)
    base[688:2800,mask]+=(weight[:,None]*correction)[:,:,None]
img=Image.fromarray(np.uint8(np.clip(base,0,255)))
img.resize((2304,1536),Image.Resampling.LANCZOS).save('sky.webp',quality=93,method=6)
clouds=np.fromfile('weather.f32','f').reshape(1920,1600,3)
clouds[:,:,1]=np.sqrt(clouds[:,:,1])
img=Image.fromarray(np.uint8(np.clip(clouds*255,0,255)))
img.resize((1280,1536),Image.Resampling.LANCZOS).save('weather.webp',quality=93,method=6)
