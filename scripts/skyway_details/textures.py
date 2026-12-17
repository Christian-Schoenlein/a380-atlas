from pathlib import Path
from PIL import Image
import sys,json
name=sys.argv[1]
src=Path('qa/skyway/details')
dst=Path('build/skyway/details')
for index,width in enumerate({'cockpit':[2432,2304],'cabin':[512,512,512,256,256,512],'engine':[],'crew':[],'cargo':[]}[name]):
    image=Image.open(src/f'{name}-{index}.webp')
    image.thumbnail((width,width),Image.Resampling.LANCZOS)
    image.save(dst/f'{name}-{index}.webp',quality=90,method=5)

if name in ('crew','cargo'):
    labels=json.load(sys.stdin)
    atlas=Image.open('assets/holds/placards.png').convert('RGB')
    image=Image.new('RGB',(labels['width'],labels['height']),(11,34,62))
    for x,y,w,h,u,v in labels['tiles']:
        image.paste(atlas.crop((x-5,y-5,x+w+5,y+h+5)),(u-5,v-5))
    image.save(dst/f'{name}-0.webp',quality=95,method=6)

if name=='engine':
    import cv2,numpy as np
    field=cv2.imread('build/twilight.hdr',-1)[:,:,::-1]
    field=cv2.resize(field,(512,256),interpolation=cv2.INTER_AREA)
    # Distant light only. The cockpit and cabin backgrounds are always live.
    rgb=np.uint8(np.clip(np.log2(1+field*32)*32,0,255))
    Image.fromarray(rgb).save(dst/'engine-0.webp',quality=96,method=5)
