"""One landscape A0 cutaway with a photographic key.
Printed identifiers and viewer landmarks share the same 3D selection data.
The region links use standard in-document FitR destinations, no scripts.
"""
from pathlib import Path
import math,sys,os,json,io
import numpy as np
from PIL import Image,ImageOps
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab import rl_config
from pypdf import PdfReader
root=Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root/'viewer'))
from inspection import inspect_data
meta,index,markers=inspect_data()
draft='--draft' in sys.argv
folder=Path('tmp/pdfs')
folder.mkdir(exist_ok=True,parents=True)
dest=folder/'cutaway-proof.pdf' if draft else Path('output/pdf/A380 Cutaway.pdf')
dest.parent.mkdir(exist_ok=True,parents=True)
source=Path('output/4K/41 Nose to tail.png') if draft else Path('output/A380 - Cutaway.png')
if not draft:assert source.stat().st_size>1000000
Image.MAX_IMAGE_PIXELS=345600000
# Drawing units align with a 1600 x 920 camera proof.
W=1600
S=1189*mm/W
H=841*mm/S
Y=-54
edge=796
navy='#263c4f';deep='#102c43';paper='#f7f5ef';white='#fff';gold='#ffd564'
ice='#c9dbe5';faded='#8fabb9';grey='#465f70';line='#c0ccd0';rust='#925019'
fonts=Path('/System/Library/Fonts/Supplemental')
for name,mac,other in [('Body','Arial.ttf','DejaVuSans'),('Bold','Arial Bold.ttf','DejaVuSans-Bold'),
                        ('Headline','DIN Alternate Bold.ttf','DejaVuSansCondensed-Bold'),
                        ('Figure','Arial Narrow Bold.ttf','DejaVuSansCondensed-Bold')]:
    local=fonts/mac
    if not local.exists():local=Path('/usr/share/fonts/truetype/dejavu')/(other+'.ttf')
    pdfmetrics.registerFont(TTFont(name,str(local)))
rl_config.useA85=0
c=Canvas(str(dest),pagesize=(W*S,H*S),pageCompression=1)
c.setTitle('Airbus A380-841   /   Lufthansa D-AIMK   /   Cutaway')
c.setAuthor('A380 Atlas')
c.setSubject('Forty landmarks on the reconstructed aircraft. A0 landscape.')
c.bookmarkPage('sheet',fit='Fit')
c.addOutlineEntry('Complete aircraft','sheet',level=0)
c.setLineJoin(1)
c.setLineCap(1)
def ypt(y):return (H-y)*S
def ink(x):return HexColor(x if len(x)>4 else '#'+''.join(t*2 for t in x[1:]))
def text(word,x,y,size,face='Body',color=deep,align='left',space=0):
    word=str(word)
    span=pdfmetrics.stringWidth(word,face,size)+max(0,len(word)-1)*space
    if align=='centre':x-=span/2
    if align=='right':x-=span
    assert x>0 and x+span<W and 0<y<H,(word,x,x+span,y)
    run=c.beginText(x*S,ypt(y))
    run.setFont(face,size*S);run.setFillColor(ink(color));run.setCharSpace(space*S)
    run.textOut(word);c.drawText(run)
    return span
def rule(x1,y1,x2,y2,t,col):
    c.setStrokeColor(ink(col));c.setLineWidth(t*S)
    c.line(x1*S,ypt(y1),x2*S,ypt(y2))
def rect(x,y,w,h,fill):
    c.setFillColor(ink(fill))
    c.rect(x*S,ypt(y+h),w*S,h*S,fill=1,stroke=0)
def dot(x,y,r,fill):
    c.setFillColor(ink(fill));c.circle(x*S,ypt(y),r*S,fill=1,stroke=0)
def link(target,box,title):
    x,y,x2,y2=box
    c.linkRect(title,target,(x*S,ypt(y2),x2*S,ypt(y)),relative=0,thickness=0)
def photograph(source,x,y,w,h,width,tag):
    fn=folder/(tag+'.jpg')
    if not fn.is_file() or fn.stat().st_mtime<source.stat().st_mtime:
        with Image.open(source) as image:
            if image.mode!='RGB':image=image.convert('RGB')
            if image.size!=(width,round(width*h/w)):
                image=ImageOps.fit(image,(width,round(width*h/w)),method=Image.Resampling.LANCZOS)
            image.save(fn,quality=97,subsampling=0)
    c.drawImage(str(fn),x*S,ypt(y+h),w*S,h*S)
rect(0,0,W,H,paper)
c.saveState()
clip=c.beginPath();clip.rect(0,ypt(edge),W*S,edge*S)
c.clipPath(clip,stroke=0)
photograph(source,0,Y,1600,920,3840 if draft else 24000,'large-proof' if draft else 'cutaway-master')
c.restoreState()
# A short header leaves the opposite wing and tip clear.
text('LUFTHANSA',48,58,14,'Bold',gold,space=2.1)
rule(174,49,174,60,.75,faded)
text('D-AIMK',190,58,14,'Bold',white,space=1.6)
text('Airbus A380-841',44,140,78,'Headline',white)
text('A cutaway of the four-class, double-deck aircraft',48,177,20,'Body',ice)
for j,(figure,caption) in enumerate([('72.73 m','LENGTH'),('79.75 m','WINGSPAN'),('24.10 m','HEIGHT'),('509','PASSENGERS')]):
    x=48+132*j
    text(figure,x,226,25,'Headline',white)
    text(caption,x,245,10,'Bold',ice,space=1.4)
    if j:rule(x-19,207,x-19,246,.55,'#66889e')
text('A380   /   ATLAS',1552,59,13,'Bold',white,'right',1.8)
text('AIRCRAFT SECTION',1552,79,10,'Body',ice,'right',1.45)
# Numbered leaders. Ends refer to exact visible triangles in the image.
# The numbered pads sit clear of relevant detail. Coordinates below are
# in the local photographic frame before the artwork is cropped.
pads=[
 (49,608),(93,757),(107,491),(176,806),(169,448),(230,420),(295,401),
 (364,389),(274,791),(466,342),(815,289),(554,736),(870,289),(803,731),
 (1016,289),(1105,289),
 (336,770),(407,747),(593,807),(819,814),(1134,787),(1180,556),
 (516,342),(770,395),(773,328),(520,806),(1084,806),(1444,771),
 (412,342),(656,809),(754,808),(866,818),(939,821),(1002,816),
 (1220,531),(1264,534),(1320,537),(1445,441),(1446,341),(1446,225)
]
assert len(pads)==len(markers)
# Hand-set bends carry paired leaders along the same edge without crossing.
elbows={
 3:(107,562),5:(169,535),6:(230,531),7:(295,488),8:(364,478),
 9:(274,708),10:(466,452),11:(815,426),12:(554,687),13:(870,384),
 14:(803,659),15:(1016,363),16:(1105,372),17:(336,721),18:(407,705),
 19:(593,718),20:(823,655),21:(1134,667),22:(1180,539),
 23:(516,402),24:(770,439),25:(773,332),26:(520,719),27:(1084,765),
 28:(1418,771),29:(412,401),30:(656,779),31:(754,767),32:(866,789),
 33:(939,792),34:(1002,793),35:(1220,491),36:(1264,513),37:(1320,510),
 38:(1416,441),39:(1388,341),40:(1395,225)
}
from shapely.geometry import LineString,Point
guides=[]
for i,(m,(u,v)) in enumerate(zip(markers,pads),1):
    x,y=m['x']/15,m['y']/15
    a,b=elbows.get(i,(u,v))
    trace=LineString([(x,y),(a,b),(u,v)])
    for k,previous in enumerate(guides,1):assert trace.distance(previous)>=3,(k,i)
    for k,p in enumerate(pads,1):
        if k!=i:assert trace.distance(Point(p))>13,(k,i)
    guides.append(trace)
    for sw,col,alpha in ((2.3,'#0c2131',.58),(.82,'#e4f0f3',.98)):
        c.saveState();c.setStrokeAlpha(alpha)
        rule(x,y+Y,a,b+Y,sw,col);rule(a,b+Y,u,v+Y,sw,col)
        c.restoreState()
for i,(m,(u,v)) in enumerate(zip(markers,pads),1):
    x,y=m['x']/15,m['y']/15
    dot(x,y+Y,3.8,deep);dot(x,y+Y,2.24,gold)
    dot(u,v+Y,12,navy);dot(u,v+Y,10.6,gold)
    text(f'{i:02}',u,v+Y+4,11.8,'Bold',deep,'centre')
    name=f'landmark-{i:02}'
    dx=max(51,min(171,920/m['zoom']))
    xc=max(dx,min(W-dx,x));yc=max(dx*.48,min(edge-dx*.48,y+Y))
    c.bookmarkPage(name,fit='FitR',left=(xc-dx)*S,right=(xc+dx)*S,
                   bottom=ypt(yc+dx*.48),top=ypt(yc-dx*.48))
    c.addOutlineEntry(f'{i:02}   '+m['label'],name,level=1)
    link(name,(u-12,v+Y-12,u+12,v+Y+12),m['label'])
    for j,(pu,pv) in enumerate(pads[:i-1],1):
        assert math.hypot(u-pu,v-pv)>24,(i,j)
# Each photographic key gives a chapter heading, a location and the
# corresponding scene and frame to visit on the Blender timeline.
gutter=15;margin=43
dw=(W-margin*2-5*gutter)/6
pics=['01 Flight deck','01 Saloon','01 Crew rest','09 Inside the wing','37 Open engine','15 Auxiliary power']
locations=['Flight deck','First Class','Crew rest','Wing box','Trent 970','Tail bay']
groups=list(dict.fromkeys(m['group'] for m in markers))
for j,(title,pic) in enumerate(zip(groups,pics)):
    x=margin+(dw+gutter)*j
    photograph(Path('output/4K')/(pic+'.png'),x,817,dw,93,1050 if draft else 2890,'key-'+str(j)+('-proof' if draft else ''))
    text(title,x,935,18,'Headline',deep)
    text('VIEW',x+dw,934,8.5,'Bold',grey,'right',.65)
    rule(x,943,x+dw,943,.58,line)
    k=0
    for i,m in enumerate(markers,1):
        if m['group']!=title:continue
        y=960+k*15.25;k+=1
        text(f'{i:02}',x+.3,y,11.55,'Bold',rust)
        n=text(m['label'],x+23,y,11.55,'Body',deep)
        assert n<dw-67,(m['label'],n)
        text(m['view'].replace('-',' · '),x+dw,y,11,'Figure',grey,'right',.28)
        link(f'landmark-{i:02}',(x,y-12,x+dw,y+2),m['label'])
rule(43,1095,W-43,1095,.7,line)
text('Select a number to zoom. Fit the page to return. View numbers give the scene and camera in the A380 Atlas.',43,1114,10.6,'Body',grey)
text('Airbus planning drawings  /  Lufthansa cabin plan  /  Interpreted internal detail',W-43,1114,10.6,'Body',grey,'right')
link('sheet',(41,1098,608,1122),'Fit the whole aircraft on screen')
c.showPage();c.save()
doc=PdfReader(dest)
assert len(doc.pages)==1
p=doc.pages[0]
assert abs(float(p.mediabox.width)/mm-1189)<.003 and abs(float(p.mediabox.height)/mm-841)<.003
contents=p.extract_text()
for m in markers:assert m['label'] in contents,m
assert len(p['/Annots'])==81
print('A0. All 40 names, 80 zoom links, one return link.',dest,dest.stat().st_size,flush=True)
