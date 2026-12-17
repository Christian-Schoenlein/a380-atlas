"""High-resolution original bilingual decals for the aircraft's inspection views."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import math,json
folder=Path('assets/markings')
folder.mkdir(exist_ok=True,parents=True)
W,H=4096,2048
im=Image.new('RGB',(W,H),'#e9ebed')
d=ImageDraw.Draw(im);atlas={}
ox=oy=hh=0
ink='#172c42';red='#b1232d';paper='#eff1f0';grey='#a1a7aa';white='#fffefa'
def tile(key,w,h,bg=paper):
    global ox,oy,hh
    if ox+w+14>=W:ox=0;oy+=hh+12;hh=0
    assert oy+h+12<H,(key,w,h,ox,oy)
    X,Y=ox+5,oy+5;ox+=w+12;hh=max(hh,h)
    d.rectangle((X-4,Y-4,X+w+4,Y+h+4),bg)
    atlas[key]=[X/W,1-(Y+h)/H,(X+w)/W,1-Y/H]
    def label(x,y,t,k,colour=ink,bold=True,anchor="mm"):
        font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf',int(k))
        d.text((X+x,Y+y),t,font=font,fill=colour,anchor=anchor)
    return X,Y,label
def box(x,y,w,h,fill=None,outline=None,weight=1):
    d.rectangle((x,y,x+w,y+h),fill=fill,outline=outline,width=weight)

x,y,f=tile('warning',451,551,'#fac450')
box(x+22,y+34,407,470,outline='#c3831c',weight=2)
d.polygon([(x+222,y+58),(x+179,y+135),(x+265,y+135)],ink)
f(222,108,'!',54,'#fac450')
f(225,183,'VORSICHT',57);f(225,244,'CAUTION',59)
box(x+42,y+293,367,4,ink)
f(225,340,'SCHWENKBEREICH',31);f(225,385,'KEEP CLEAR OF',32);f(225,429,'DOOR MOVEMENT',32)
f(225,482,'A380  •  DEUTSCHE LUFTHANSA',18,ink,False)
x,y,f=tile('latch',478,420)
box(x+12,y+10,453,67,red)
f(239,44,'ACHTUNG   /   WARNING',35,white)
for i,t in enumerate(['KABINENDRUCK','CABIN PRESSURE','VOR DEM ÖFFNEN','BEFORE OPENING']):
    f(239,114+i*40+(i>=2)*24,t,31 if i<2 else 29,ink,i<2)
box(x+28,y+187,420,2,grey)
for j in range(3):
    q=x+82+j*155
    d.ellipse((q-33,y+317,q+33,y+383),outline=ink,width=4)
    if j==0:d.line((q-14,y+351,q+15,y+351),fill=ink,width=6)
    if j==1:d.arc((q-27,y+324,q+27,y+378),195,340,red,width=7)
    if j==2:d.polygon([(q,y+329),(q+17,y+350),(q+5,y+350),(q+5,y+368),(q-5,y+368),(q-5,y+350),(q-17,y+350)],ink)
x,y,f=tile('exit',815,187,'#efeee8')
f(407,58,'NOTAUSGANG',84,red);f(407,139,'EMERGENCY EXIT',49,red)
x,y,f=tile('slide',826,264)
box(x+13,y+12,799,240,outline=red,weight=5)
f(413,57,'NICHT BETRETEN',56,red)
f(413,132,'DO NOT STEP',67,red)
f(413,211,'NOTRUTSCHE   /   ESCAPE SLIDE',33,ink)
x,y,f=tile('handle',576,123)
f(287,68,'ÖFFNEN   OPEN',55,red)
x,y,f=tile('press',593,275,ink)
f(296,52,'CABIN PRESSURE',44,white)
box(x+28,y+96,537,2,white)
f(296,142,'KABINENDRUCK',36,white);f(296,214,'SLIDE ARMED',35,'#ffc347')
x,y,f=tile('slidearm',487,214,'#eeeeeb')
for i,c in enumerate([red,'#087a57']):
    box(x+11,y+10+i*102,465,92,c);f(243,55+i*102,'SCHARF    ARMED' if i==0 else 'AUS    DISARMED',36,white)
for k,text in [('fwd','FWD'),('aft','AFT'),('bulk','BULK')]:
    x,y,f=tile(k,640,206)
    f(320,56,text+'   CARGO',55)
    box(x+38,y+101,564,4,ink)
    f(320,156,'FRACHTRAUM  /  COMPARTMENT',31)
x,y,f=tile('nozzle',282,144)
f(141,42,'NO STEP',48,red);f(141,104,'NICHT BETRETEN',26)
x,y,f=tile('hole',323,221)
for j,txt in enumerate(['STATIC PORT','KEEP CLEAR','FREI HALTEN']):
    f(161,43+66*j,txt,33,ink if not j else red)
x,y,f=tile('bonding',344,190)
f(172,46,'BONDING',39);f(172,102,'EARTHING',37);f(172,156,'MASSEANSCHLUSS',22)
x,y,f=tile('access',422,218)
f(211,43,'SERVICE ACCESS',37)
box(x+24,y+80,374,3,ink)
f(211,121,'ZUGANG',30)
f(211,174,'GROUND SERVICE',33,ink,False)
x,y,f=tile('load',428,279)
f(214,49,'A380-841',56);f(214,114,'D-AIMK',46)
box(x+30,y+163,368,4,ink)
f(214,220,'LUFTHANSA',37)
for deck,n in [('M',5),('U',3)]:
    for side in 'LR':
        for i in range(1,n+1):
            ident=f'{deck}{i}{side}'
            x,y,f=tile(ident,289,123,'#efefe8')
            f(146,65,ident,83,ink)
x,y,f=tile('container',576,279)
f(288,48,'ULD POSITION',45,ink)
f(288,129,'AKE   •   LD3',53)
f(288,202,'D-AIMK   /   LOWER DECK',27,ink,False)
x,y,f=tile('seal',535,274)
f(267,46,'DO NOT PAINT',42,red)
f(267,104,'NICHT LACKIEREN',35)
box(x+35,y+150,465,4,red)
f(267,203,'AIR DATA SENSOR',34,ink)
im.save(folder/'placards.png')
(folder/'uv.json').write_text(json.dumps(atlas,indent=2))

