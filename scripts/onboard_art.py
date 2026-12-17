"""Small original package studies. Run .venv/bin/python scripts/onboard_art.py."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
out=Path(__file__).resolve().parents[1]/'assets/onboard'
out.mkdir(parents=True,exist_ok=True)
navy='#081d46'; gold='#ffbd00';cream='#f8f6ec'
def begin(w,h,col):
    global im,d
    im=Image.new('RGB',(w,h),col)
    d=ImageDraw.Draw(im)
def text(x,y,label,size,col=navy,bold=False,anchor='mm',face='Arial'):
    name=face+(' Bold' if bold else '')
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/'+name+'.ttf',size)
    d.text((x,y),label,font=font,anchor=anchor,fill=col)
def crane(x,y,r,c):
    # Matching the hand-drawn mark on the chair linen.
    d.ellipse((x-r,y-r,x+r,y+r),outline=c,width=int(r*.060))
    shape=[(-92,-19),(-63,-14),(-56,-10),(-23,-4),(-4,-2),(7,-11),(17,-27),(47,-27),(81,-22),(77,-17),(40,-20),(29,-19),(26,-15),(59,-15),(74,-12),(70,-8),(23,-10),(21,-6),(65,-4),(62,0),(18,-1),(15,3),(58,5),(54,10),(25,9),(20,13),(37,23),(24,25),(6,21),(-11,14),(-27,4),(-60,-7),(-73,-10)]
    d.polygon([(x+r*xx/100,y+r*yy/100) for xx,yy in shape],fill=c)
def save(name):
    im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS).save(out/(name+'.png'),optimize=True)
begin(768,2048,cream)
d.rectangle((0,718,768,1330),fill=navy)
crane(384,1024,211,gold)
text(385,590,'Lufthansa',104,navy,True)
save('band')
begin(2048,752,'#e1efd5')
red='#a80b2b'; green='#116347'
for i in range(-4,20):
    d.arc((i*160-300,35,i*160+250,395),192,354,fill='#c4e3bf',width=6)
d.rectangle((0,409,2048,751),fill=green)
d.rectangle((0,410,2048,487),fill=red)
for x in [512,1536]:
    text(x,98,'R',111,green,True,face='Georgia')
    text(x,210,'Rosbacher',151,red,True,face='Georgia')
    text(x,338,'Naturell',108,green,face='Georgia')
    text(x,451,'OHNE KOHLENSÄURE',42,cream,True)
    text(x,548,'Natürliches Mineralwasser',37,cream,True)
    text(x,607,'Aus der Rosbacher Quelle',36,cream)
    text(x,683,'0,2 l    •    PET',43,cream,True)
save('bottle')
begin(768,544,'#e5e7a9')
for i,col in enumerate(('#91b139','#72982a','#42743c')):
    d.ellipse((-380,444+22*i,1068,924),fill=col)
d.rectangle((0,0,768,132),fill='#07378c')
d.ellipse((193,20,575,193),fill=cream)
text(384,107,'MEGGLE',63,'#153e86',True)
text(372,282,'Butter',126,'#153e86',face='Georgia')
text(385,389,'Deutsche Markenbutter',38,'#153e86')
text(635,467,'10 g',43,cream,True)
save('butter')
begin(768,640,'#f8f6eb')
for i in range(5):
    x=570+110*(i%2);y=163+i*100
    d.ellipse((x-55,y-70,x+55,y+70),fill=['#98bb50','#a9ce6b','#648837'][i%3])
    d.line((x,y-48,x-8,y+65),fill='#e8f3ca',width=5)
text(70,126,'Herbs',73,navy,True,'lm')
text(70,208,'Dressing',73,navy,True,'lm')
text(70,339,'Kräuter-Dressing',39,navy,False,'lm')
text(70,393,'mit Schnittlauch',36,navy,False,'lm')
text(70,526,'25 ml',50,navy,True,'lm')
save('herbs')
begin(1920,384,cream)
for j,(bg,fg,t) in enumerate([(gold,navy,'Salz  /  Salt'),(navy,gold,'Pfeffer  /  Pepper')]):
    x=960*j
    d.rectangle((x,0,x+960,384),fill=bg)
    crane(x+161,131,69,fg)
    text(x+258,134,'Lufthansa',99,fg,True,'lm')
    text(x+480,275,t,64,fg)
save('seasoning')
begin(1920,1344,'#e0e5eb')
for j in range(4):d.arc((-231+32*j,-373+44*j,2432+42*j,1350+15*j),43,228,fill='#ebeef2',width=7)
text(1205,313,'Guten Appetit',91,'#61748c')
text(1205,417,'Enjoy your meal',73,'#61748c')
crane(964,1226,49,navy)
save('liner')
begin(896,1248,'#121317')
text(448,102,'Bitte hier aufreißen / Open here',23,cream)
for y in [193,441]:d.line((74,y,822,y),fill='#e8d69b',width=4)
text(77,260,'DESTINATION',90,'#e8d69b',True,'lm')
text(77,373,'DELICATE TASTE',80,'#e8d69b',True,'lm')
text(77,512,'DO IT RIGHT',60,cream,False,'lm')
text(595,656,'in cooperation with',28,cream)
crane(439,727,35,cream)
text(488,727,'Lufthansa',56,cream,True,'lm')
d.ellipse((261,841,491,1071),fill=cream,outline='#c1ab75',width=9)
text(376,941,'Knabber',42,'#96784e',True,face='Georgia')
text(376,990,'Gebäck',36,'#96784e',True,face='Georgia')
text(716,1003,'20 g',31,cream)
save('snack')
