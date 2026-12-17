"""Original overnight map, clock and passenger display graphics.

Natural Earth public domain land at 1:110 million scale. Supplies static
instruments, with a spherical great circle for an illustrative BOS–MUC leg.
"""
from pathlib import Path
from math import *
import numpy as np
import shapefile
from PIL import Image,ImageFont,ImageDraw,ImageFilter
import os,sys,io,zipfile
root=Path(__file__).resolve().parents[1]
os.chdir(root)
art=Path('assets/night')
art.mkdir(exist_ok=True,parents=True)
W,H=3072,1728
def fnt(size,bold):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf',size*2)
def ink(x,y,txt,size,color='#f2f7ff',bold=False,anchor='lm',halo=0):
    d.text((int(x*2),int(y*2)),txt,font=fnt(size,bold),fill=color,anchor=anchor,stroke_width=halo*2,stroke_fill='#0a1c31')
def dot(x,y,r,fill):
    d.ellipse(((x-r)*2,(y-r)*2,(x+r)*2,(y+r)*2),fill=fill)
def line(pts,c,w):d.line([(x*2,y*2) for x,y in pts],fill=c,width=w*2,joint='curve')
def save(n):
    im.resize((W//2,H//2),Image.Resampling.LANCZOS).save(art/(n+'.png'),optimize=True)
def v(lon,lat):
    a,b=map(radians,(lon,lat));return np.array((cos(b)*cos(a),cos(b)*sin(a),sin(b)))
a=v(-71.006,42.364);b=v(11.786,48.354)
ang=acos(np.dot(a,b))
def route(t):return (sin(ang*(1-t))*a+sin(ang*t)*b)/sin(ang)
def unit(q):return q/np.linalg.norm(q)
centre=v(-29.6,49.5)
east=unit(np.cross([0,0,1.],centre));north=np.cross(centre,east)
def project(q):
    k=1112
    return (768+k*float(q@east),412-k*float(q@north))
def xy(lon,lat):return project(v(lon,lat))
def pathseg(t):return project(route(t))
blue='#07162b';gold='#ffc225';soft='#aac1d9'
def grid(p):
    for i in range(len(p)-1):
        if float(p[i]@centre)>0 and float(p[i+1]@centre)>0:line([project(p[i]),project(p[i+1])],'#1b3853',1)
im=Image.new('RGB',(W,H),'#0a1e36');d=ImageDraw.Draw(im)
with zipfile.ZipFile('ref/lighting/land.zip') as archive:
    name=next(k for k in archive.namelist() if k.endswith('.shp'))
    data=shapefile.Reader(shp=io.BytesIO(archive.read(name)))
    for sh in data.iterShapes():
        for j,k in zip(list(sh.parts),[*sh.parts[1:],len(sh.points)]):
            p=[v(*u[:2]) for u in sh.points[j:k]]
            if max(float(u@centre) for u in p)<.1:continue
            pp=[tuple(2*z for z in project(u)) for u in p if float(u@centre)>-.04]
            if len(pp)>2:d.polygon(pp,fill='#254c60',outline='#55808c',width=2)
for lon in range(-130,80,10):grid([v(lon,lat) for lat in range(-20,91)])
for lat in range(10,81,10):grid([v(lon,lat) for lon in range(-161,100)])
for x,y,t in [(-73.6,45.5,'Montréal'),(-21.95,64.14,'Reykjavík'),(-53.8,47.55,"St. John’s"),
              (-9.13,38.72,'Lisbon'),(2.35,48.86,'Paris'),(-.128,51.5,'London'),
              (-63.5,44.6,'Halifax'),(10.75,59.9,'Oslo')]:
    x,y=xy(x,y)
    if 20<x<1490 and 145<y<692:
        dot(x,y,3,'#abd4dc')
        offset={'Dublin':(-12,10,'rm'),'London':(5,24,'lm'),'Paris':(-8,20,'rm')}.get(t,(9,0,'lm'))
        ink(x+offset[0],y+offset[1],t,17,'#98b9ce',False,offset[2],1)
ink(751,546,'N O R T H   A T L A N T I C',16,'#6596bc',False,'mm')
p=.828
line([pathseg(t) for t in np.linspace(.0,1,160)],'#c0d5df',3)
line([pathseg(t) for t in np.linspace(.0,p,110)],gold,5)
for u,name,offset in [(a,'Boston',50),(b,'Munich',47)]:
    x,y=project(u);dot(x,y,13,'#0b2137');dot(x,y,9,gold);dot(x,y,4,'#102038')
    ink(x,y+offset,name,30,'#f2f7ff',True,'mm',3)
x,y=pathseg(p)
dx,dy=np.subtract(pathseg(p+.002),pathseg(p-.002));q=atan2(dy,dx)
half=[(31,0),(26,4),(11,4),(7,6),(-3,30),(-8,30),(-4,6),(-7,4),(-22,3),(-29,13),(-32,13),(-28,0)]
points=half+[(aa,-bb) for aa,bb in half[-2:0:-1]]
d.polygon([(2*(x+aa*cos(q)-bb*sin(q)),2*(y+aa*sin(q)+bb*cos(q))) for aa,bb in points],fill='white')
ink(x,y-53,'LH 425',21,'white',True,'mm',3)
d.rectangle((0,0,W,178),fill=blue)
d.rectangle((0,1440,W,H),fill=blue)
ink(49,44,'Lufthansa',34,'white',True)
ink(290,44,'Flight information',24,soft)
ink(1486,44,'01:19  UTC',24,'white',False,'rm')
for xx,txt,unit in [(49,'Altitude','35,000 ft'),(435,'Ground speed','921 km/h'),(820,'Time to Munich','1 h 22 min'),(1195,'Outside air','−52 °C')]:
    ink(xx,765,txt,22,soft);ink(xx,811,unit,36,'white',True)
save('north-atlantic')
im=Image.new('RGB',(W,H),blue);d=ImageDraw.Draw(im)
ink(54,58,'Lufthansa',34,'white',True);ink(1481,57,'LH 425',25,soft,False,'rm')
ink(766,231,'Local time in Munich',36,soft,False,'mm')
ink(760,400,'03:19',189,'#e1efff',False,'mm')
ink(767,565,'Thursday',29,soft,False,'mm')
line([(170,699),(1366,699)],'#304458',4)
line([(170,699),(170+1196*p,699)],gold,4)
dot(170+1196*p,699,9,'white')
ink(171,753,'Boston',31,'white',True);ink(1366,753,'Munich',31,'white',True,'rm')
ink(765,753,'1 h 22 min remaining',25,soft,False,'mm')
save('moon-clock')
print('Map and clock',round(ang*6371),'km, camera above the North Atlantic')
