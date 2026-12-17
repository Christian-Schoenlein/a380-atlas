"""Visual and numerical comparison of Cycles silhouette edges to Airbus DXF lines.
Usage from repo root: .venv/bin/python scripts/trace.py qa/drawing.
Distance metric only describes an image-space silhouette, not manufacturing fit.
"""
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
import sys
import cad
where=Path(sys.argv[1]) if len(sys.argv)>1 else Path('qa/drawing')
scale=where/'scale.txt'
ppm=int(scale.read_text()) if scale.exists() else 44
out={}
for name,view,cx,cy,xsign,ysign in [('Profile',cad.side,36.4,12.05,1,1),('Front',cad.front,0,12.05,-1,1),('Plan',cad.top,36.4,0,1,1)]:
    im=Image.open(where/(name+'.png'))
    mask=np.array(im.getchannel('A'))>115
    mask=nd.binary_fill_holes(nd.binary_closing(mask,iterations=1))
    w,h=im.size
    def xy(x,y):return round(w*.5+ppm*xsign*(x-cx)-.5),round(h*.5-ppm*ysign*(y-cy)-.5)
    ink=Image.new('L',(w,h))
    dr=ImageDraw.Draw(ink)
    for arr in view.values():
        dr.line([xy(x,y) for x,y in arr],255,width=1)
    reference=np.array(ink)>0
    boundary=mask&~nd.binary_erosion(mask)
    dist=nd.distance_transform_edt(~reference)/ppm
    m=dist[boundary];a,b,c=np.quantile(m,[.5,.9,.95])
    pct=np.mean(m<=.10)
    out[name]=dict(median=a,p90=b,p95=c,pctWithin10cm=pct,pxPerMetre=ppm,silhouettePixels=int(len(m)))
    pts=np.argwhere(boundary)
    idx=np.argsort(m)[::-1];seen=[]
    for i in idx:
        yy,xx=pts[i];coordinate=np.array([cx+(xx-w*.5)/ppm*xsign,cy-(yy-h*.5)/ppm*ysign])
        if all(np.linalg.norm(k-coordinate)>1.6 for k in seen):
            seen.append(coordinate)
            if len(seen)==8:break
    print(name, np.round([a,b,c,pct],3),'farthest',np.array(seen).round(2).tolist(),flush=True)
    pixels=np.empty((h,w,3),np.uint8)
    pixels[:]=[247,248,249];pixels[mask]=[193,211,222]
    pixels[nd.binary_dilation(boundary,iterations=2)]=[4,97,145]
    pixels[nd.binary_dilation(boundary&(dist>.135),iterations=3)]=[28,169,193]
    pixels[nd.binary_dilation(reference)]=[193,86,44]
    Image.fromarray(pixels).save(where/(name+' overlay.png'))
import json
json.dump(out,open(where/'profile_errors.json','w'),indent=2)
