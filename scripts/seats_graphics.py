"""Generate original in-seat artwork, no web or paid services required.
Run from project root with .venv/bin/python scripts/seats_graphics.py.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
from summit import summit
from math import pi
OUT=Path('assets/seats')
OUT.mkdir(exist_ok=True, parents=True)
rng=np.random.default_rng(388)
def font(size,b=False):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if b else '')+'.ttf',size)
def label(xy,msg,size,color='white',bold=False,anchor='lm'):
    draw.text(xy,msg,font=font(size,bold),fill=color,anchor=anchor)
def crane(x,y,r,c):
    draw.ellipse((x-r,y-r,x+r,y+r),outline=c,width=int(r*.060))
    def wing(pts):
        draw.polygon([(x+r*xx/100,y+r*yy/100) for xx,yy in pts],fill=c)
    wing([(-92,-19),(-63,-14),(-56,-10),(-23,-4),(-4,-2),(7,-11),(17,-27),(47,-27),(81,-22),(77,-17),(40,-20),(29,-19),(26,-15),(59,-15),(74,-12),(70,-8),(23,-10),(21,-6),(65,-4),(62,0),(18,-1),(15,3),(58,5),(54,10),(25,9),(20,13),(37,23),(24,25),(6,21),(-11,14),(-27,4),(-60,-7),(-73,-10)])
def save(im,fn):im.save(OUT/(fn+'.png'),optimize=True)
ink='#071e43';yellow='#ffbd00'
for kind,bg,fg in [('Y','#4c505a','#ffbd27'),('W','#393b42','#f2f0ed'),('C','#f9f8f2','#afa58f'),('F','#faf9f3','#b7ab96')]:
    a=Image.new('RGB',(768,768),bg);draw=ImageDraw.Draw(a)
    for i in [9,20]:
        draw.rounded_rectangle((i,-80,767-i,767-i),radius=88,outline=('#6a707b' if kind in 'YW' else '#d3cec7'),width=3)
    if kind=='W':
        draw.rounded_rectangle((0,-80,767,767),radius=82,outline='#b9814c',width=22)
        label((384,552),'Premium Economy',56,fg,True,'mm')
    if kind!='F':crane(384,355 if kind=='W' else 435,128 if kind=='Y' else 106,fg)
    save(a,'linen-'+kind)
a=summit(rng);draw=ImageDraw.Draw(a)
crane(103,83,37,'white');label((159,82),'Lufthansa',55,'white',True)
label((1462,86),'Airbus A380-800',30,'white',False,'rm')
label((67,277),'Welcome aboard',83,'white',True)
label((69,363),'Willkommen an Bord',41)
draw.rounded_rectangle((67,663,357,735),radius=36,fill=yellow)
label((213,699),'Get started    ›',33,ink,True,'mm')
label((66,804),'English      Deutsch      Français      Italiano      Español',27)
save(a,'summit')
# A380 specific safety illustration
a=Image.new('RGB',(768,896),'#e7e5df');draw=ImageDraw.Draw(a)
draw.rectangle((0,0,768,200),fill=ink)
crane(65,64,33,'white');label((118,66),'Lufthansa',42,'white',True)
label((34,142),'Airbus A380-800',51,'white',True)
draw.rectangle((0,200,768,259),fill=yellow);label((30,233),'Safety on board    Sicherheit an Bord',32,ink,True)
for k in range(4):
    xx=35+(k%2)*360; yy=290+(k//2)*300
    draw.rounded_rectangle((xx,yy,xx+338,yy+260),radius=24,fill='white')
    draw.ellipse((xx+29,yy+24,xx+100,yy+95),fill=ink)
    label((xx+63,yy+60),str(k+1),42,'white',True,'mm')
    for n in range(4):draw.rectangle((xx+123,yy+26+17*n,xx+280,yy+35+17*n),fill='#8493a3')
    draw.ellipse((xx+130,yy+120,xx+168,yy+158),outline=ink,width=8)
    draw.line([(xx+150,yy+161),(xx+186,yy+218),(xx+240,yy+218)],fill=ink,width=17)
    draw.line([(xx+117,yy+136),(xx+154,yy+242),(xx+245,yy+242)],fill='#aab4bc',width=13)
    draw.line([(xx+161,yy+183),(xx+229,yy+156)],fill='#efb525',width=11)
save(a,'safety')
a=Image.new('RGB',(1024,180),'#383c43');draw=ImageDraw.Draw(a)
label((512,54),'Fasten seat belt while seated',51,'white',True,'mm')
label((512,122),'Im Sitzen bitte anschnallen',43,'#e1e3e5',False,'mm'); save(a,'plaque')
a=Image.new('RGB',(384,1024),'#21252d');draw=ImageDraw.Draw(a)
for i in range(3):
    cy=177+i*332
    draw.ellipse((30,cy-147,355,cy+147),fill='#16191f',outline='#60656b',width=6)
    draw.ellipse((119-i*21,cy-80,160-i*21,cy-39),fill='white')
    draw.line([(117-i*21,cy-29),(172,cy+41),(238,cy+41),(263,cy+77-i*24)],fill='white',width=19,joint='curve')
    draw.line([(87-i*21,cy-17),(150,cy+78),(232,cy+78)],fill=yellow if i==0 else '#84898f',width=17,joint='curve')
save(a,'recline')
a=Image.new('RGB',(16*128,2*160),ink);draw=ImageDraw.Draw(a)
for i,ch in enumerate("0123456789ABCDEFGHJK"):
    label((64+i%16*128,75+i//16*160),ch,131,'white',True,'mm')
save(a,'seat-code')
# Seamless loom repeat. Small variations in thread brightness persist in the mip chain.
yy,xx=np.mgrid[0:512,0:512]
a=2*pi*xx/8;b=2*pi*yy/8
twill=.75*np.sin(a)*np.sin(b)+.25*np.cos((a+b)*.5)
micro=134+21*twill+6*rng.normal(size=xx.shape)
for j in range(8):
    for i in range(8):
        f=np.hypot((xx-(16+i*64+(j%2)*32))*.84,(yy-(32+j*64))*1.56)
        micro+=np.exp(-(f/8)**2)*96-np.exp(-(f/13)**2)*38
save(Image.fromarray(np.uint8(np.clip(micro,0,255))),'twill')
