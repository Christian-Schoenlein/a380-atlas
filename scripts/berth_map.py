"""Audit the measured sleeping arrangement and plot the footprint study."""
import sys,os,math,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root);sys.path.insert(0,str(root/'src'))
from berths import *
import numpy as np
from shapely.geometry import Polygon,LineString
from itertools import combinations
from PIL import Image,ImageDraw,ImageFont

beds=list(plan())
assert len(beds)==len(set(b.station for b in beds))==86
polys=[Polygon(b.floorplan())for b in beds]
for b,p in zip(beds,polys):
    line=LineString(b.spine())
    assert p.is_valid and p.buffer(1e-8).contains(line)
    assert abs(b.length-line.length)<1e-7
    if b.first:assert abs(p.area-b.length*.800)<1e-9
sep=sorted((polys[i].distance(polys[j]),beds[i].station,beds[j].station)
           for i,j in combinations(range(len(beds)),2))
print('All',len(beds),'flat beds. Minimum pad clearance',sep[0],flush=True)
assert sep[0][0]>.018
image=Image.new('RGB',(1740,1430),'#1c2a38')
d=ImageDraw.Draw(image)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',19) if sys.platform=='darwin' else ImageFont.truetype('DejaVuSans.ttf',19)
for g,(origin,width,top,left,band) in enumerate([(23.48,15.55,0,0,(10,20)),(41.45,7.99,746,0,(21,24)),(12.25,4.78,746,1090,(1,2))]):
    scale=(110 if g==0 else 115)
    def pt(x,y):return int((x-origin)*scale+left+10),int((y+2.86)*scale+top+4)
    for j in np.arange(0,width,.5):
        d.line([pt(j+origin,-2.81),pt(j+origin,2.81)],'#344653',1)
    for b in beds:
        if not band[0]<=int(b.station[:-1])<=band[1]:continue
        color={'H':'#508598','V':'#b19967','First':'#a47c7b'}[b.pair]
        d.polygon([pt(x,y) for x,y in b.floorplan()],fill=color,outline='#c2dae3')
        d.line([pt(x,y)for x,y,_ in b.spine()],'#f4e4cc',1)
        d.text(pt(*b.world(.93,b.axis(.93),0)[:2]),b.station,'white',font,anchor='mm',stroke_width=1,stroke_fill='#213542')
image.save('qa/bed-plan.png')
Path('build/berths.json').write_text(json.dumps({b.station:{'pair':b.pair,'length':b.length,'toe':b.spine()[0],'head':b.spine()[1],'outline':b.floorplan()}for b in beds},indent=1))
