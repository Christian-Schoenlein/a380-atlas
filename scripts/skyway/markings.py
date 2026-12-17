"""Pack the very small printed door, cowl and landing gear service labels."""
from io import BytesIO
from PIL import Image
import numpy as np
from source import catalog, read_part, dest, items, flying, geometry

def build(describe):
    rects={0:(0,0,1024,512),1:(0,516,420,112),8:(424,516,420,112),10:(848,516,176,112)}
    for j in range(2,8):
        rects[j]=(4+((j-2)%2)*510,636+((j-2)//2)*130,500,118)
    image=Image.new("RGBA",(1024,1024))
    for j,(x,y,w,h) in rects.items():
        key="art-"+str(j)+("-s" if catalog['textures'][j].get("small") else "")
        tile=Image.open(BytesIO(read_part(key))).convert("RGBA").resize((w,h),Image.Resampling.LANCZOS)
        image.paste(tile,(x,y))
    image.save(dest/"ink.webp",quality=89,method=6)
    return rects

def encoded(tex,uv,rects):
    x,y,w,h=rects[tex]
    at=np.clip(uv,0,1)*[w-1,h-1]+[x+.5,y+.5]
    return np.uint16(np.rint(at*(32767./1024)))
