"""Compress the visible seat outlines without changing the technical slices.

  blender -b 'output/A380 Sections.blend' --python-exit-code 1 --python scripts/skyway/seat_pass.py
  .venv/bin/python scripts/skyway/seat_paths.py

Camera photo masks use 324 samples per metre, three times the source plate.
Discard pinholes and isolated sub-centimetre glints before tracing polygons.
Delta coding the screen coordinates keeps seat picking cheap on mobile.
"""
from pathlib import Path
import json
import zlib
import cv2 as cv
import numpy as np

root=Path(__file__).resolve().parents[2]/'build/skyway'
images=root/'tmp/section-ids'
dest=root/'sections'
ppm=324
width,height=7*ppm,6*ppm
scan=json.loads(zlib.decompress((dest/'scan.bin').read_bytes()))
smooth=cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5))
def contours(field):
    yy,xx=np.nonzero(field)
    if not len(xx):return
    ids=field[yy,xx]
    left=np.full(len(scan['parts'])+1,width)
    top=np.full_like(left,height)
    right=np.zeros_like(left)
    bottom=np.zeros_like(left)
    np.minimum.at(left,ids,xx); np.maximum.at(right,ids,xx)
    np.minimum.at(top,ids,yy); np.maximum.at(bottom,ids,yy)
    for code in np.flatnonzero(right):
        x,y=max(0,left[code]-3),max(0,top[code]-3)
        mask=(field[y:bottom[code]+4,x:right[code]+4]==code).astype('uint8')
        if cv.countNonZero(mask)<320:continue
        mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,smooth)
        parts=[]
        for c in cv.findContours(mask,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
            if abs(cv.contourArea(c))<145:continue
            pts=cv.approxPolyDP(c,1.58,True).reshape((-1,2))
            if len(pts)<3:continue
            pts[1:]=np.diff(pts,axis=0)
            pts[0]+=(x,y)
            parts.append(pts.flatten().tolist())
        if parts:yield [int(code-1),*parts]

paths={}
nominal=set()
for s in scan['stations']:
    mm=s['mm']
    if not 4500<=mm<=61000:continue
    values=np.frombuffer(zlib.decompress((images/f'{mm:05d}.z').read_bytes()),'<u2').reshape((height,width))
    entries=list(contours(values))
    if entries:paths[mm]=entries
    found={scan['parts'][item[0]][0].split(' · ')[0] for item in entries}
    for name in s.get('seats',()):
        if name not in found:raise ValueError(f'Seat missing from its own station: {name}, {mm}')
        nominal.add(name)
assert len(nominal)==509
data=zlib.compress(json.dumps([ppm,paths],separators=(',',':')).encode('ascii'),9)
(dest/'silhouettes.bin').write_bytes(data)
print(len(paths),'stations,',len(nominal),'seats,',sum(map(len,paths.values())),'visible assemblies,',len(data),'bytes')
