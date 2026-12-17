"""Generate original A380 LCD graphics and a high-resolution illuminated legend sheet.
Run in the project venv. The cockpit test can export a fresh list of legends.
No source photography, web assets or external fonts are embedded in the model.
"""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
import random,json,math
from math import sin,cos,pi,radians
root=Path(__file__).resolve().parents[1]
dst=root/'assets/cockpit'; dst.mkdir(exist_ok=True,parents=True)
W,H=900,1120
BG='#060b16'; G='#55ff8b'; Y='#ffe542'; A='#ffab48'; C='#38dfff'; P='#fc65ee'; WHT='#e7f2fe'; B='#344354'; K='#020307'
@lru_cache(None)
def font(size,bold=False):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/'+('Arial Bold' if bold else 'Andale Mono')+'.ttf',size)
def text(x,y,s,c=WHT,size=24,a='mm',bold=False):
    d.text((x,y),str(s),c,font=font(size,bold),anchor=a,stroke_width=0 if bold or size<=16 else 1)
def line(*pts,c=WHT,w=3):d.line(pts,c,w,joint='curve')
def rect(x,y,X,Y,c=None,out=None,w=3):d.rectangle((x,y,X,Y),c,out,w)
def circ(x,y,r,c=None,out=WHT,w=3):d.ellipse((x-r,y-r,x+r,y+r),c,out,w)
def poly(*p,c=WHT):d.polygon(p,c)
def arc(x,y,r,start,end,c=WHT,w=3):d.arc((x-r,y-r,x+r,y+r),start,end,c,w)
def polar(x,y,r,a):return (x+r*sin(radians(a)),y-r*cos(radians(a)))
def start(name):
    global im,d
    im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im);screens[name]=im
def tick(x,y,r,a,l,c=WHT,w=3):line(*polar(x,y,r,a),*polar(x,y,r-l,a),w=w,c=c)
screens={}
def pfd():
    start('PFD')
    for x in (185,383,571,728):line(x,8,x,120,w=2)
    for x,s in [(280,'SRS'),(472,'RWY'),(810,'1 FD 2')]:text(x,28,s,WHT if x==810 else C,31)
    text(471,70,'NAV',C,30)
    cx,cy=403,456
    # The disc is clipped to the flat sides of the attitude display.
    a=Image.new('RGB',im.size,'#1594e5');aa=ImageDraw.Draw(a);aa.rectangle((0,cy,W,H),'#99512c')
    mask=Image.new('L',im.size);m=ImageDraw.Draw(mask);m.ellipse((cx-285,cy-285,cx+285,cy+285),255)
    m.rectangle((0,0,157,H),0);m.rectangle((644,0,W,H),0);im.paste(a,(0,0),mask)
    for i in range(-10,11):
        y=cy+i*22;w=72 if i%4==0 else 37 if i%2==0 else 17
        line(cx-w,y,cx+w,y,w=4)
        if i%4==0 and i:
            for s in [-1,1]:text(cx+s*104,y,str(abs(i*5//2)),WHT,23)
    line(158,cy,643,cy,w=4)
    for angle in [-60,-45,-30,-20,-10,10,20,30,45,60]:tick(cx,cy,280,angle,24 if angle%30==0 else 15,w=4)
    poly(400,173,384,146,416,146,c=Y);poly(400,175,387,199,413,199,c=Y);rect(386,202,414,213,Y)
    for s in (-1,1):
        x=cx+s*140
        line(cx+s*238,cy,x,cy,x,cy+31,c=Y,w=18);line(cx+s*237,cy,x,cy,x,cy+30,c=K,w=10)
        circ(cx+s*199,cy-140,7,None,WHT,3)
    line(262,220,542,220,c=WHT,w=2)
    rect(cx-11,cy-11,cx+11,cy+11,K,Y,4)
    for x,X in [(18,128),(676,800)]:rect(x,236,X,668,B);line(x,236,X,236,X,668,x,668)
    for j in range(6):
        y=cy-j*38;line(102,y,128,y);line(675,y,697,y)
        if not j%2:text(94,y,str(30+j*10),WHT,30,'rm')
    for j in range(-5,6):
        y=cy-j*39;line(675,y,695,y)
        if not j%2:text(768,y,f'{14+j:02}00',WHT,28)
    rect(678,417,820,494,K,Y,4);text(753,455,'01480',G,39);line(0,456,146,456,c=Y,w=6)
    for i in range(10):
        y=474+18*i;rect(128,y,139,y+10,'#ee332c')
    text(736,200,'05000',C,34);text(742,713,'QNH 1016',C,30)
    text(401,700,'0',G,42);text(70,698,'V1  149',C,22)
    poly(833,227,861,309,884,448,862,588,833,681,c=B)
    for i in range(-3,4):
        y=cy-i*61;line(829,y,845,y,w=4);text(859,y,abs(i),WHT,20)
    line(824,cy,893,cy,c=G,w=6)
    rect(139,761,662,848,B);line(139,761,662,761)
    for i in range(-6,7):
        x=cx+i*41;line(x,761,x,782 if i%2 else 793)
        if not i%2:text(x,821,f'{26+i//2:02}',WHT,29)
    line(cx,744,cx,810,c=Y,w=6);poly(395,767,425,767,410,789,c=C)
    line(0,888,W,888,w=2);text(82,920,'F / S',WHT,24);text(409,918,'T.O    1+F',G,25);text(797,920,'THS',WHT,23)
    for i in range(6):
        x=141+i*113;line(x,961,x+55,979,x+51,992,x-7,972,x,961,c=G if i<2 else WHT)
    text(413,1040,'S     1   +   F     2    3    FULL',G,25);text(795,986,'UP  1.2',G,24)
    text(30,1093,'VLS  138',WHT,19,'lm');text(866,1093,'FM  1',G,19,'rm')
def nav(airport=False):
    start('OANS' if airport else 'ND')
    cx,cy=450,743
    if airport:
        random.seed(219)
        for i in range(105):
            x=random.randrange(-95,849);y=random.randrange(50,880);b=random.choice(['#191e2a','#202334','#232738','#212538'])
            rect(x,y,x+random.randrange(30,140),y+random.randrange(20,103),b)
        def xy(x,y):return (430+x*.85+y*.52,480+x*.52-y*.85)
        def path(*p,c='#ffe078',w=6):line(*(j for i in range(0,len(p),2) for j in xy(*p[i:i+2])),c=c,w=w)
        for s in (-1,1):
            path(-560,280*s,560,280*s,c='#727984',w=52);path(-560,280*s,560,280*s,c='#30303a',w=43)
            for i in range(-24,25):path(i*23,s*280,i*23+10,s*280,c=WHT,w=3)
            for k in (195,242):path(-560,k*s,560,k*s)
            for j in range(-6,7):
                x=j*76;path(x-26,280*s,x,242*s,x,195*s,x+20,169*s)
                text(*xy(x+17,221*s),('N' if s>0 else 'S')+str(j+7),Y,15)
            path(-341,s*169,411,s*169)
        for x in (-320,-120,73,239,372):path(x,-190,x,195)
        for x in (-210,-22,157):
            path(x,-121,x,134,c='#b5b4b1',w=51);path(x,-117,x,130,c='#acbed3',w=39)
            for y in range(-113,134,25):path(x-38,y,x+37,y,c='#b2cad9',w=6)
        path(0,0,74,0,74,194,249,194,312,246,312,275,c=C,w=9)
        for i in range(6):rect(30+145*i,1042,164+145*i,1098,B,WHT,2);text(97+145*i,1070,['MAP','ARPT','RWY','TWY','STAND','EXIT'][i],C,23)
        text(32,950,'EDDM',G,34,'lm');text(32,1000,'MUNICH',WHT,22,'lm');cx,cy=430,480
    else:
        for i in range(1,5):
            r=148*i
            for a in range(208,333,3):arc(cx,cy,r,a,a+1.6,w=2)
            for sign in (-1,1):text(cx+sign*r*.68,cy-r*.68,i*10,C,23)
        for x,y,t in [(96,510,'MIQ'),(598,510,'MUN'),(796,394,'OTT'),(650,273,'DM421'),(300,303,'WLD'),(512,533,'DM450'),(226,598,'MAH')]:
            line(x,y-10,x+10,y,x,y+10,x-10,y,x,y-10,c=P);text(x+16,y-16,t,P,21,'lm')
        route=[(450,743,'EDDM'),(450,534,'DM458'),(423,423,'DM450'),(330,372,'DM451'),(291,203,'GIVMI'),(271,83,'DETSA')]
        line(*(i for x,y,_ in route for i in (x,y)),c=G,w=5)
        for x,y,t in route[:-1]:
            line(x,y-12,x+11,y,x,y+12,x-11,y,x,y-12);text(x+15,y+10,t,G,23,'lm')
        rect(0,815,900,1120,BG);line(0,817,899,817);text(12,843,'ALT',C,18,'lm')
        for y in range(872,1080,59):line(86,y,807,y,c=B,w=2);text(61,y,str((1049-y)//59*20),WHT,18)
        line(95,1050,250,1048,475,908,814,908,c=G,w=5);line(287,853,287,1079,c=P)
        for i in range(21):line(92+35*i,1076,92+35*i,1063)
        text(123,1097,'0',C,20);text(785,1097,'40 NM',C,20)
    for i in range(-12,13):
        a=i*5
        r=592 if not airport else 356
        tick(cx,cy,r,a,26 if not i%2 else 14,w=4)
        if not i%2:text(*polar(cx,cy,r+29,a),f'{26+i//2:02}',size=28)
    arc(cx,cy,r,210,330,w=4);tick(cx,cy,r+46,0,73,Y,6)
    line(cx,cy-39,cx,cy+38,c=Y,w=7);line(cx-42,cy+7,cx,cy-7,cx+42,cy+7,c=Y,w=7);line(cx-14,cy+30,cx+14,cy+30,c=Y,w=6)
    rect(0,0,205,85,BG);rect(682,0,900,85,BG);text(11,24,'GS   0  TAS  ---',WHT,21,'lm');text(18,59,'260° / 08',G,24,'lm')
    text(880,25,'EDDM' if airport else 'DM458   262°',G,26,'rm');text(879,62,'1.2 NM' if airport else '7.6 NM  13:15',C,22,'rm')
def engine():
    start('EWD');text(16,26,'T.O    1+F',G,24,'lm');text(875,24,'TOGA    96.2 %',C,26,'rm')
    for i in range(4):
        x=126+i*216
        text(x,84,'AVAIL',G,25)
        for y,r,t,v in [(238,89,'23.6',.21),(408,80,'407',.40)]:
            arc(x,y,r,181,360,w=5);arc(x,y,r,344,360,'#fa5145',8)
            for a in range(-90,91,36):tick(x,y,r,a,12)
            line(x,y,*polar(x,y,r,-90+v*180),c=G,w=6);text(x+18,y+13,t,G,39)
        text(x,488,'61.2',G,29);text(x,538,'0.67',G,29)
    for y,t in [(134,'N1'),(172,'%'),(341,'EGT'),(375,'°C'),(488,'N3 %'),(536,'FF T/H')]:text(450,y,t,C,20)
    line(22,569,878,569);line(474,596,474,1005,w=2)
    for i,t in enumerate(['SEAT BELTS','NO SMOKING','PARK BRK','CABIN READY']):text(500,608+i*37,t,G if i!=4 else P,29,'lm')
    for i,t in enumerate(['T.O','   AUTO BRK     RTO','   SIGNS         ON','   SPLRS        ARM','   FLAPS        1+F','   T.O CONFIG  NORM']):text(20,612+36*i,t,G,29,'lm')
    line(16,1015,885,1015);text(28,1066,'FOB   119 700 KG',G,31,'lm');text(880,1066,'13:02:46',WHT,30,'rm')
def systems():
    start('SD');text(21,29,'DOOR',WHT,32,'lm');line(18,52,98,52)
    line(646,0,646,862);text(767,29,'OXYGEN',WHT,30);line(700,53,834,53)
    for i,t in enumerate(['CKPT','CABIN','CREW']):text(770,114+i*88,t,G if i==2 else WHT,26);text(770,150+i*88,['1830 PSI','1870 PSI','NORMAL'][i],G,25)
    for s in (-1,1):
        x=306+s*112
        line(306,74,306+s*54,106,x,208,x,680,306+s*72,802,306,841,w=5)
        line(x,429,x+s*154,461,w=4);line(x,665,x+s*79,692)
        for i in range(5):rect(x-14,211+i*116,x+14,250+i*116,None,G,5)
        for i in range(3):rect(306+s*52-12,283+i*136,306+s*52+12,315+i*136,None,G,4)
        for i in range(2):rect(x-17,155+i*589,x+17,181+i*589,None,G,4)
    text(306,193,'MAIN',WHT,21);text(306,230,'UPPER',WHT,19);line(647,565,890,565);text(765,598,'CAB PRESS',size=22);text(765,652,'NORMAL',G,27)
    for y in (854,977):line(0,y,900,y)
    for x in (254,577):line(x,854,x,977)
    for x,t,v in [(128,'TAT   +14°C','SAT   +14°C'),(410,'UTC','13:02:46'),(738,'GW   463600 KG','CG    33.4 %')]:
        text(x,891,t,WHT,26);text(x,941,v,G,29)
    text(451,1068,'STATUS     NORMAL',G,26)
def fms(init):
    start('INIT' if init else 'FPLN')
    text(16,19,'FMS 2' if init else 'FMS 1',C,21,'lm');text(880,19,'DLH452',WHT,20,'rm')
    for i,s in enumerate(['ACTIVE  ▼','POSITION  ▼','SEC INDEX  ▼','DATA  ▼']):
        x=i*222+7;rect(x,40,x+216,97,'#1b2431',WHT,2);text(x+108,68,s,WHT,24)
    if init:
        text(450,150,'INIT   /   FUEL PRED',size=34)
        for i,(l,v,r,v2) in enumerate([('FROM / TO','EDDM / KLAX','ALTN','KONT'),('CO RTE','MUCLAX01','FLT NBR','DLH452'),('COST INDEX','086','CRZ FL','FL 330'),('ZFW / ZFWCG','343.9 / 33.4','BLOCK','120.4'),('TAXI','0.7','TRIP / TIME','107.3 / 11:58'),('RTE RSV','3.8 / 3.5','ALTN / TIME','3.4 / 00:28'),('FINAL','4.1 / 00:30','EXTRA','1.1 / 00:09'),('TOW','463.6','LW','356.3')]):
            y=208+92*i
            for x,t,b in [(211,l,v),(678,r,v2)]:
                text(x,y,t,WHT,23);rect(x-175,y+19,x+176,y+68,None,'#718698',2);text(x,y+42,b,C if i<5 else G,29)
    else:
        text(25,139,'FROM             UTC      SPD   /   ALT       DIST   TRK',WHT,24,'lm')
        stops='EDDM26R DM458 DM450 DM451 GIVMI Y101 T106 AKINI WLD DKB TTH NATOR'.split()
        for i,s in enumerate(stops):
            y=191+64*i;c=WHT if i==0 else G
            text(21,y,s,c,28,'lm');text(222,y,'13:'+str(10+i*3),c,26,'lm')
            text(362,y,['---','158','190','220','250','250','280','288','293','294','298','301'][i]+' / '+f'{[1480,2800,3400,3800,5000,6900,9100,12000,14500,17000,21000,24000][i]:05}',c,25,'lm')
            text(78,y+26,['SID','GIVMI','DCT','CLB'][i%4],WHT,16)
            line(693,y-27,693,y+32,c=G);line(682,y,702,y,c=G);text(770,y,str(4+i*2),c,22);text(845,y,str(262+i*4)+'°',c,20)
    line(12,945,887,945);text(18,975,'KLAX25L   01:08   12.4    5182 NM',WHT,29,'lm')
    for x,t in [(110,'NEXT'),(453,'F-PLN INFO  ▲'),(786,'DIR TO')]:rect(x-102,1018,x+102,1070,'#1b2431',WHT,2);text(x,1045,t,size=22)
def extras():
    start('EFB')
    rect(0,0,900,125,'#153f76');text(23,43,'Lufthansa',WHT,52,'lm',True);text(865,43,'DLH452    D-AIMK',WHT,30,'rm')
    for i,t in enumerate(['FLIGHT','TAKEOFF','LANDING','AIRPORT','DOCS']):
        x=180*i;rect(x,89,x+176,153,'#4e719a' if i==1 else '#233348',WHT,1);text(x+90,120,t,size=25)
    for i,t in enumerate(['EDDM / MUC','RWY   26R','INT   A14','DRY','TORA  4000 M','WIND 260 / 08','OAT    14 °C','QNH   1016','PACKS  ON','A / ICE   OFF']):
        y=216+i*79;rect(21,y-30,308,y+33,'#172230','#608296');text(39,y,t,C,28,'lm')
    text(602,236,'TAKEOFF DATA',WHT,44)
    for i,(t,v) in enumerate(zip(['TOW','THRUST','FLAPS','V1','VR','V2','GREEN DOT','TRIM'],['463.6 T','TOGA','1 + F','149 KT','154 KT','162 KT','214 KT','UP 1.2'])):
        y=336+81*i;text(365,y,t,WHT,33,'lm');text(863,y,v,G,38,'rm');line(343,y+37,874,y+37,c=B,w=2)
    rect(0,1040,900,1120,B);text(450,1081,'PERFORMANCE   |   A380-841   |   13:02 UTC',size=28)
    start('RMP')
    for i,(a,b,c) in enumerate([('123.900','VHF 1','120.500'),('132.375','VHF 2','121.500'),('DATA','VHF 3','120.150')]):
        y=180+i*373;text(33,y,a,WHT,83,'lm',True);text(465,y,b,WHT,49);text(873,y,c,C if i==0 else WHT,72,'rm',True);line(0,y+179,900,y+179,w=7)
    rect(557,16,891,350,None,C,6);text(725,70,'STBY',C,57)
    start('ISIS');rect(45,34,854,1077,'#1596ec');rect(45,558,854,1077,'#a25531');line(45,558,855,558,w=9)
    for i in range(-4,5):line(395,558+68*i,505,558+68*i,w=6)
    for x,t in [(109,'030'),(767,'1480')]:rect(x-101,482,x+105,630,K,Y,7);text(x,551,t,G,75)
    line(291,537,378,537,378,578,506,578,506,537,611,537,c=Y,w=12);text(452,1024,'1016',C,57)
    start('DDR');circ(450,639,401,None,WHT,6)
    for i in range(72):
        tick(450,639,400,5*i,30 if i%2 else 53,w=8)
        if not i%6:text(*polar(450,639,283,5*i),f'{(i//2+26)%36:02}',size=60)
    line(450,519,450,735,c=Y,w=13);line(350,652,550,652,c=Y,w=12);text(450,98,'HDG    262°',G,64)
    start('BRAKE')
    for x,y,r in [(450,556,394),(281,800,154),(616,800,154)]:
        arc(x,y,r,181,359,w=11);arc(x,y,r,266,335,G,33)
        for a in range(-90,91,18):tick(x,y,r,a,41,w=7)
        line(x,y,*polar(x,y,r-17,21),c=WHT,w=16);circ(x,y,28,WHT)
    text(450,395,'ACCU',size=69);text(450,958,'BRAKES',size=66)
pfd();nav();nav(True);engine();systems();fms(False);fms(True);extras()
atlas=Image.new('RGB',(4*(W+8),3*(H+8)),BG);coords={}
for i,(k,a) in enumerate(screens.items()):
    x=i%4*(W+8)+4;y=i//4*(H+8)+4
    atlas.paste(a,(x,y));coords[k]=[x/atlas.width,1-(y+H)/atlas.height,(x+W)/atlas.width,1-y/atlas.height]
atlas.save(dst/'avionics.png');(dst/'avionics.json').write_text(json.dumps(coords,indent=1))
if (root/'qa/cockpit/legends.json').exists():
    keys=json.loads((root/'qa/cockpit/legends.json').read_text())
    a=Image.new('L',(4096,4096));d=ImageDraw.Draw(a)
    x=y=8;coords={};ft=font(43,True)
    for k in sorted(keys):
        l,t,r,b=ft.getbbox(k)
        if x+r-l>4090:x=8;y+=66
        if y+b-t>4096:raise ValueError("Legend atlas overflow")
        d.text((x-l,y-t),k,255,font=ft)
        coords[k]=[(x-2)/4096,1-(y+b-t+2)/4096,(x+r-l+2)/4096,1-(y-2)/4096,(r-l+4)/35,(b-t+4)/35]
        x+=r-l+14
    a.save(dst/'legends.png');(dst/'legends.json').write_text(json.dumps(coords,indent=1))
    print(len(keys),'legends',y)
