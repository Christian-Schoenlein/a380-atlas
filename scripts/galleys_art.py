"""Regenerate the painted insert, trolley and data plates with Pillow."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json, random
out=Path(__file__).resolve().parents[1]/'assets/galleys'
out.mkdir(parents=True,exist_ok=True)
sheet=Image.new("RGB",(4096,2048),"#aaa8a1")
idx={}
rng=random.Random(306)
ink='#1a2431'
milk='#f7f5ef'
def tile(name,bg=milk):
    global im,d
    if idx: save()
    im=Image.new('RGB',(512,256),bg)
    d=ImageDraw.Draw(im)
    idx[name]=len(idx)
def save():
    i=len(idx)-1
    assert i<64
    sheet.paste(im,(512*(i%8),256*(i//8)))
def t(x,y,s,h=38,col=ink,a='mm',bold=True):
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf',h)
    d.text((x,y),s,font=font,fill=col,anchor=a)
def line(y,col=ink):d.line((18,y,494,y),col,3)
for i,(label,sub) in enumerate([('FRA   04','C  06   |   HOT'),('MUC   12','Y  22   |   MEAL'),('FRA   03','F  02   |   DINNER'),('MUC   08','C  14   |   BAR')]):
    tile('tag'+str(i))
    t(22,39,'LH  4'+str(30+i*7),44,ink,'lm');t(486,40,label,43,ink,'rm')
    line(72);t(22,107,sub,42,ink,'lm');t(490,104,'0'+str(i+3),35,ink,'rm')
    line(137)
    for x in range(26,486,6):
        w=rng.choice([1,2,4,5]);d.rectangle((x,151,x+w,205),ink)
    t(256,229,'02  014  78  0344   /   '+str(1390+i*19),20)
tile('oven')
for i,s in enumerate(['DOOR KNOB MUST','BE IN “LOCK”','POSITION DURING','TAXI, TAKE-OFF','AND LANDING']):t(256,35+46*i,s,37)
tile('dial','#151923')
for x,y,s,col in [(256,24,'SAFE','#f46747'),(90,118,'LOCK','#5fdda0'),(419,118,'OPEN','#f46747'),(256,235,'▲','#f46747')]:
    t(x,y,s,28,col)
tile('insert','#dbdcd7')
for j in range(8):
    d.rectangle((95,51+15*j,417,58+15*j),'#234c7a' if j<5 else '#508eac')
    d.rectangle((95,51+15*j,360-j*34,58+15*j),'#dbdcd7')
t(256,205,'AIR SERVICE',36,'#29436a')
tile('control','#acaea7')
for x,y,s in [(82,80,'START'),(82,179,'STOP'),(429,80,'▲'),(429,179,'▼')]:
    d.rounded_rectangle((x-55,y-40,x+55,y+40),12,'#bec0ba',ink,3)
    t(x,y,s,27)
d.rounded_rectangle((152,36,360,219),7,'#313b4f',ink,3)
t(256,104,'02 : 18',46,'#c5ecff');t(256,167,'HOT   AIR',25,'#a6d7f0')
tile('service','#1a344c')
t(256,57,'SERVICE',69,'#e0ad5d')
t(256,143,'Lufthansa',77,milk)
t(256,216,'C A T E R I N G',27,milk)
tile('LH')
t(256,87,'LH',160);t(256,215,'34-210 / 06',38)
tile('drawer','#d6d3c9')
t(256,70,'VERRIEGELN',54);t(256,180,'KEEP LOCKED',48)
tile('vent','#b1b2af')
for i in range(-9,18):
    d.line((i*46,0,i*46+186,256),'#262a2d',23)
d.rounded_rectangle((0,0,511,255),22,None,'#aaa9a1',13)
tile('hot','#efede3')
t(256,67,'HEISS',70,'#aa271c')
t(256,181,'HOT WATER',60,'#aa271c')
tile('coffee','#17212a');t(256,86,'KAFFEE',64,milk);t(256,179,'COFFEE',49,milk)
tile('water','#e6e5df');t(256,76,'TRINKWASSER',49);t(256,175,'POTABLE WATER',43)
tile('power','#dad9d1')
t(256,58,'GALLEY   POWER',48);line(105)
t(256,161,'HEAT       WATER       LIGHT',32)
t(256,213,'I  /  O                  I  /  O                  I  /  O',24)
tile('waste','#d2d3cd');t(256,70,'ABFALL',59);t(256,174,'WASTE ONLY',51)
tile('first','#473527');t(256,77,'First Class',68,'#eddbbd');t(256,178,'S E R V I C E',33,'#eddbbd')
tile('seal','#a2474d');t(256,68,'SEALED',68,milk);t(256,170,'309052',62,milk)
for i in range(1,9):
    tile(str(i),'#dcdad3')
    t(135,126,f'{i:02}',171);t(364,72,'MAX.',42);t(364,166,'14 kg',55)
for k in ('M11 M12 M13 M41 M42 M43 M44 U11 U12 U13 U14 U21 U22 U23 U31 U32 U33 U41').split():
    tile(k)
    t(30,63,'G'+k,95,ink,'lm');t(478,56,'A380',60,ink,'rm')
    line(128); t(256,164,'VOR DEM START SICHERN',30,'#993627')
    t(256,210,'SECURE FOR TAKE-OFF',28,'#993627')
save()
sheet.save(out/'placards.png',optimize=True)
(out/'labels.json').write_text(json.dumps(idx,indent=2)+'\n')
