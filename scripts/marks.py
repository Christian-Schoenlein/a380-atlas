"""Form small surface-following meshes from the airline's 2018 paint guide & type."""
import re,sys,os,math
from pathlib import Path
import numpy as np
from shapely import Polygon,symmetric_difference,GeometryCollection,make_valid,box
from shapely.affinity import scale,translate
from svgpathtools import parse_path
from lxml import etree
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
import triangle
root=Path('assets/formed')
root.mkdir(exist_ok=True,parents=True)

class Flatten(BasePen):
    def __init__(self,font):
        super().__init__(font)
        self.loops=[]
    def _moveTo(self,p):self.loops.append([p])
    def _lineTo(self,p):self.loops[-1].append(p)
    def _qCurveToOne(self,p,q):
        a,b,c=np.array([self.loops[-1][-1],p,q])
        for u in np.linspace(0,1,7)[1:]:self.loops[-1].append((1-u)**2*a+2*u*(1-u)*b+u**2*c)
    def _curveToOne(self,p,q,r):
        a,b,c,d=np.array([self.loops[-1][-1],p,q,r])
        for u in np.linspace(0,1,9)[1:]:self.loops[-1].append((1-u)**3*a+3*u*(1-u)**2*b+3*u*u*(1-u)*c+u**3*d)
    def _closePath(self):pass

def make(loops):
    g=GeometryCollection()
    for loop in loops:
        p=Polygon(loop).buffer(0)
        if p.area>1e-8:g=symmetric_difference(g,p)
    return g
def words(text,font='Arial',spacing=0):
    ff=TTFont('/System/Library/Fonts/Supplemental/'+font+'.ttf')
    glyphs=ff.getGlyphSet()
    cursor=0; loops=[]
    for a in text:
        name=ff.getBestCmap().get(ord(a))
        if name is None:continue
        contour=Flatten(glyphs);glyphs[name].draw(contour)
        loops.extend([np.array(row)+[cursor,0] for row in contour.loops if len(row)>2])
        cursor+=glyphs[name].width+spacing
    return make(loops)
def record(key,g,w,step=.025):
    x,y,a,b=g.bounds
    g=scale(translate(g,xoff=-(x+a)/2,yoff=-(y+b)/2),w/(a-x),w/(a-x),origin=(0,0))
    cords=[];f=[]
    for poly in ([g] if g.geom_type=='Polygon' else g.geoms):
        if poly.area<1e-11:continue
        part=poly.segmentize(step)
        points=[];edges=[];holes=[]
        for i,loop in enumerate([part.exterior]+list(part.interiors)):
            arr=np.array(loop.coords[:-1])
            k=len(points);n=len(arr)
            points.extend(arr)
            edges.extend((k+j,k+(j+1)%n) for j in range(n))
            if i:
                mid=Polygon(loop).representative_point()
                holes.append([mid.x,mid.y])
        inp=dict(vertices=points,segments=edges)
        if holes:inp['holes']=holes
        tri=triangle.triangulate(inp,'pQqa%.9f'%(step*step*.625))
        f.extend(tri['triangles']+len(cords))
        cords.extend(tri['vertices'])
    print(key,len(cords),len(f),np.ptp(cords,axis=0))
    np.savez_compressed(root/(key+'.npz'),v=np.asarray(cords,dtype='f'),f=np.asarray(f,dtype='i'))

if __name__=='__main__':
    data=etree.parse('ref/lhbrand.svg').getroot().find('.//{*}path').get('d')
    paths=parse_path(data).continuous_subpaths()
    loops=[]
    for path in paths:
        pts=[]
        for p in path:
            n=1 if p.__class__.__name__=='Line' else max(4,math.ceil(p.length()/3.5))
            pts.extend((z.real,z.imag) for z in [p.point(i/n) for i in range(n)])
        loops.append(pts)
    record('crane',make(loops[:3]),5.55,.058)
    record('titles',make(loops[3:]),12.05,.052)
    record('registration',words('D-AIMK','Arial',24),1.87,.029)
    record('type',words('Airbus A380-800','Arial Bold',5),1.365,.037)
    record('mk',words('MK','Arial Bold',24),.686,.025)
    record('web',words('lufthansa.com','Arial Bold',12),2.08,.03)
    record('star',words('STAR ALLIANCE','Arial',75),.518,.015)
    record('lufthansa',words('LUFTHANSA','Arial Bold',24),.45,.013)
    record('roll',words('NO STEP','Arial Bold',12),.345,.012)
    record('load',words('LD3 • AKE','Arial Bold',16),.4,.015)

