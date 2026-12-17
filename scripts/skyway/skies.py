"""Pre-filter the original twilight HDRI and OCIO transform for a small mobile renderer."""
from io import BytesIO
import os,zlib
import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from source import lights, raw, read_part, dest, qa, json_bytes

cv2.setNumThreads(3)
rig = lights["stages"]["25"]
curve = np.frombuffer(raw("response-high"),np.uint8).reshape((64,64,64,3))
energy = rig["energy"]*2**.37

def output(image,path,q):
    Image.fromarray(image).save(path,quality=q,method=6)
    print(path, path.stat().st_size)

def expose(hdr):
    encoded = np.log2(1+np.maximum(0,hdr)*256*energy)*(63/12)
    indices = np.moveaxis(encoded[:,:,::-1],2,0)
    return np.stack([map_coordinates(c,indices,order=1,mode="nearest") for c in np.moveaxis(curve,3,0)],axis=-1)

def sectors(src,out,q=91):
    # Encode the fine cloud structure separately from its slowly-varying tint.
    # Feathered gutters wrap across the meridian and hide tile boundaries.
    luma=cv2.cvtColor(src,cv2.COLOR_RGB2GRAY)
    luma=cv2.addWeighted(luma,1.34,cv2.GaussianBlur(luma,(0,0),1.08),-.34,0.)
    # One low frequency, colour texture at all angles. Work in display
    # space, just as for the eye's perceived brightness in the sky layer.
    base=cv2.resize(src,(2496,1248),interpolation=cv2.INTER_AREA)
    output(base,out/'world.webp',88)
    for i in range(4):
        left=5248+2048*i
        part=(luma if i else src)[1712:3824,(np.arange(2240)+left)%8192]
        output(part,out/('horizon.webp' if i==0 else f'sky-{i}.webp'),q if i else 93)

def run():
    # Keep the look transform small enough to use even on an sRGB 8-bit swap chain.
    size=32
    grid=np.mgrid[0:size,0:size,0:size].astype("f")*63/(size-1)
    film=np.stack([map_coordinates(c,grid,order=1) for c in np.moveaxis(curve,3,0)],axis=-1)
    # The color cube is very smooth across both the depth and the rows.
    # Encode the two exact finite differences for each color plane.
    deltas=film.copy()
    deltas[1:] -= deltas[:-1]
    deltas[:,1:] -= deltas[:,:-1]
    planes=np.moveaxis(deltas,3,0)
    assert np.array_equal(film,np.cumsum(np.cumsum(deltas,axis=1,dtype='B'),axis=0,dtype='B'))
    (dest/"film.bin").write_bytes(zlib.compress(b'F2'+planes.tobytes(),9))
    # Reuse the linear source fed to Blender by scripts/flight_sky.py.
    hdr=cv2.imread('build/skies/twilight.hdr',cv2.IMREAD_UNCHANGED)
    if hdr is None or hdr.shape!=(4096,8192,3):
        raise ValueError('Regenerate the 8K twilight environment first')
    # Evaluate the transform a few scanlines at a time to cap scratch memory.
    sky=np.concatenate([expose(band) for band in np.array_split(hdr[:,:,::-1],16)])
    sectors(sky,dest)
    # Equirectangular radiance for live highlights. Small roughness is
    # convolved with the true HDR sky, without clipping above display white.
    sphere = np.frombuffer(raw("sky-twilight-hdr"),"B").reshape(6,-1).T.copy().view("<f2").reshape(512,1024,3).astype("f")
    prefilter=[]
    for level in range(7):
        a = 0.9*2**level
        if level==0:
            s=sphere
        else:
            s=cv2.GaussianBlur(sphere,(0,0),a)
        row=cv2.resize(s,(1024>>level,512>>level),interpolation=cv2.INTER_AREA)
        prefilter.append(np.rint(np.clip(np.log2(1+np.maximum(0,row)*128)*(255./12),0,255)).astype("B"))
    # One atlas with the separate GGX mip inputs.
    tile=np.zeros((768,1024,3),"B")
    tile[:512]=prefilter[0]
    x=0
    for level in prefilter[1:]:
        h,w=level.shape[:2]
        tile[512:512+h,x:x+w]=level
        x+=w
    Image.fromarray(tile).save(dest/"specular.webp",quality=95,method=6)
    print("Specular", (dest/"specular.webp").stat().st_size)
    print("HDRI range",np.max(sphere),np.mean(sphere,axis=(0,1)))
if __name__=="__main__":
    run()
