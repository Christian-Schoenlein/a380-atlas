"""Generate original ink, placards and stencils for the lower deck."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json, random
root=Path(__file__).resolve().parents[1]/'assets/holds'
root.mkdir(exist_ok=True,parents=True)
rng=random.Random(384)
navy='#092141'; ink='#19212a'; red='#b8232a'; white='#f9f8ef'; yellow='#ffc524'
def font(size,f='DIN Condensed Bold'):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/'+f+'.ttf',size)
def card(key,w,h,col=white):
    global im,d
    im=images[key]=Image.new('RGB',(w,h),col)
    d=ImageDraw.Draw(im)
def text(x,y,t,size,col=ink,anchor='lm',f='DIN Condensed Bold',limit=None):
    ft=font(size,f)
    if limit:
        while ft.getlength(t)>limit:
            size-=1;ft=font(size,f)
    d.text((x,y),t,font=ft,anchor=anchor,fill=col)
def rect(x,y,w,h,c):d.rectangle((x,y,x+w,y+h),fill=c)
def barcode(x,y,w,h):
    i=x
    while i<x+w-5:
        r=rng.choice((1,2,2,3,4,5))
        rect(i,y,r,h,ink);i+=r+rng.choice((2,3,4))
def plate(key,t,bg=white,fg=ink,w=384,h=72):
    card(key,w,h,bg);text(w//2,h//2+2,t,int(h*.91),fg,'mm',limit=w-14)
images={}
for i in range(24):
    number=f'{(18293+60391*i+21*i**2)%100000:05d}'
    ident='AKE '+number+' LH'
    if i<2:ident='PMC '+number+' LH'
    plate(f'id{i}',ident,white,navy,544,96)
    card(f'tag{i}',384,240)
    rect(0,0,383,44,navy)
    text(12,25,'Lufthansa Cargo',28,white,f='Arial Bold')
    text(368,26,'ULD  /  '+str(i+1).zfill(2),26,yellow,'rm')
    text(12,104,'MUC',106)
    d.polygon([(156,92),(186,92),(186,82),(208,98),(186,114),(186,104),(156,104)],ink)
    text(215,104,'JFK',106)
    rect(10,140,364,2,ink)
    text(10,161,'LH 410  /  '+ident,28)
    barcode(10,181,245,39)
    rect(263,152,109,77,[yellow,'#95cdcf','#e36449','#b1d0a8'][i%4])
    text(317,174,['CARGO','PRIORITY','TRANSFER','LOCAL'][i%4],23,ink,'mm')
    text(317,207,str(rng.randrange(298,1333))+' kg',30,ink,'mm')
for i in range(1,13):
    card('bed'+str(i),112,100,'#b3b0a7')
    text(56,20,'BERTH',19,ink,'mm',f='Arial Bold')
    text(56,65,str(i),70,ink,'mm')
for k,t,bg,fg in [('exit','EXIT',white,red),('lav','LAVATORY',navy,white),('crew','CREW ONLY',navy,white),('light','READING     •     CALL',navy,white),('latch','PULL',red,white),('inter','INT   01      CABIN', '#a7b49b',ink),('lift','LIFT',white,ink),('code','D-AIMK     /     CCRC',navy,white),('hold0','FWD     /     1',navy,white),('hold1','AFT     /     3',navy,white),('hold2','AFT     /     4',navy,white),('hold3','BULK     /     5',navy,white),('limit','MAX  GROSS   1588 KG',white,ink),('strap','RESTRAINT   •   22 kN',yellow,ink),('fragile','FRAGILE',red,white),('caution','KEEP  CLEAR',yellow,ink),('vent','DO NOT OBSTRUCT',white,ink),('return','RETURN AIR',white,ink),('open','OPEN',white,ink),('cargo','Lufthansa Cargo',navy,white)]:
    plate(k,t,bg,fg,320,84 if k in ['exit','latch','lift'] else 60)
for i in range(6):
    for k in ['L','R','C']:plate(k+str(i),str(i+1)+k,navy,white,108,66)
card('belt',400,94,'#dcd7ca')
text(12,29,'Fasten seat belt while in berth',33,ink,f='Arial Narrow Bold',limit=375)
text(12,69,'Curtain must be open for taxi, takeoff and landing',31,ink,f='Arial Narrow Bold',limit=375)
card('map',508,297)
text(254,31,'EMERGENCY ESCAPE PATH',44,red,'mm')
for j in range(2):
    for i in range(3):
        x=24+i*151;y=61+j*101
        d.rounded_rectangle((x,y,x+146,y+58),7,outline=ink,width=2)
        text(x+73,y+31,'BUNKS  '+str(i*2+1+j*6)+' / '+str(i*2+2+j*6),20,ink,'mm')
d.line([(407,144),(68,144),(68,58)],fill=red,width=9)
d.polygon([(54,72),(68,51),(82,72)],red)
for i in range(12):rect(120+i*24,127,13,5,'#09845e')
text(25,246,'PRIMARY EXIT     /     ACCESS LADDER',23,red)
text(25,274,'SECONDARY EXIT     /     OVERHEAD HATCH',23,'#09845e')
card('data',430,219,'#d2d3cc')
rect(7,7,416,42,ink)
text(20,31,'AIRCRAFT CONTAINER   TYPE  AKE',32,white)
for i,l in enumerate(['TSO-C90   /   NAS 3610      CLASS  II','TARE   78 kg       MAX. WT   1588 kg','BASE     1562  ×  1534  mm     LD3','INSPECT LOCKS BEFORE LOADING']):
    text(15,76+39*i,l,27);rect(10,91+i*39,410,2,ink)
card('box',320,192)
text(15,32,'020 - 7814 6210',44)
barcode(14,62,288,55)
text(13,157,'MUC  /  JFK     06  PCS',41)
card('handling',416,122,'#d1af82')
for i in range(4):d.rectangle((5+103*i,5,100+103*i,117),outline=ink,width=5)
for x in [32,70]:
    rect(x-5,34,10,57,ink);d.polygon([(x-16,40),(x,16),(x+16,40)],ink)
rect(19,94,64,5,ink)
d.polygon([(127,20),(185,20),(178,59),(161,68),(161,93),(177,93),(177,99),(136,99),(136,93),(150,93),(150,68),(134,59)],ink)
d.pieslice((221,25,294,104),180,360,fill=ink)
rect(253,53,6,36,ink)
d.arc((240,76,259,99),0,180,fill=ink,width=6)
text(362,69,'6',76,ink,'mm');rect(330,19,65,6,ink)
card('ctrl',320,252,navy)
text(160,28,'CARGO LOADING SYSTEM',31,white,'mm')
for i,k in enumerate(['FWD','LEFT','AFT','RIGHT']):
    x,y=[(164,69),(65,127),(164,186),(259,127)][i];text(x,y,k,22,yellow,'mm')
text(160,232,'POWER      LOCKS      SELECT',23,white,'mm')
for k in range(12):
    card('bag'+str(k),360,118)
    rect(0,0,72,118,navy)
    text(36,37,'LH',46,white,'mm')
    text(36,82,'410',32,yellow,'mm')
    text(88,39,'JFK',64)
    text(178,26,'MUC   /   LH 410',24)
    text(178,52,'0 220  32'+str(540+k).zfill(4),23)
    barcode(89,75,250,30)
plate('flush','FLUSH',white,ink,172,54)
plate('latch2','LOCKED',red,white,172,54)
plate('cabin','CABIN CREW',white,navy,268,62)
plate('soap','SOAP',white,navy,176,58)
plate('lock','STOW AND LATCH',white,ink,315,60)
plate('noload','NO STEP',yellow,ink,232,62)
plate('warning','SECURE ALL FITTINGS',white,red,350,55)
card('air',200,190,white)
d.ellipse((23,18,177,172),outline=red,width=16)
rect(39,81,98,22,ink)
rect(144,81,13,22,ink)
d.line((47,40,153,148),width=17,fill=red)
atlas=Image.new('RGB',(4096,2048),navy)
coords={};x=y=h=4
for k,im in sorted(images.items(),key=lambda item:-item[1].height):
    w,ht=im.size
    if x+w+4>atlas.width:x=4;y+=h+8;h=0
    assert y+ht+4<=atlas.height
    atlas.paste(im,(x,y));coords[k]=[x+2,y+2,w-4,ht-4]
    x+=w+8;h=max(h,ht)
atlas.save(root/'placards.png')
(root/'placards.json').write_text(json.dumps(coords,indent=1)+'\n')
