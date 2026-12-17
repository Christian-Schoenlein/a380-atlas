"""Original bilingual print master. Run with .venv/bin/python scripts/lavatories_art.py."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from math import *
OUT=Path(__file__).resolve().parents[1]/'assets/lavatories'
OUT.mkdir(exist_ok=True,parents=True)
paper='#eeeae2'
ink='#232937'
red='#9d191c'
navy='#11223d'
master=Image.new('RGB',(4096,2048),paper)
def font(b,s):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if b else '')+'.ttf',s)
def text(x,y,t,s,c=ink,b=True,a='mm'):
    d.text((x,y),t,c,font=font(b,s),anchor=a)
def tile(i,color=paper):
    global t,d,idx
    idx=i
    t=Image.new('RGB',(1024,256),color)
    d=ImageDraw.Draw(t)
def save():
    master.paste(t,(idx%4*1024,idx//4*256))
def lines(i,a,b,c=ink,bg=paper,s=84):
    tile(i,bg)
    text(512,73,a,s,c)
    text(512,183,b,s,c,False)
    save()
def one(i,a,c,bg,s):
    tile(i,bg)
    text(512,128,a,s,c)
    save()
tile(0,'#ffec9c')
for i,c in enumerate('PUSH'):text(158+236*i,135,c,196,'#181811')
save()
# Keep all lettering on one bi-fold leaf. The opposite leaf carries the symbol.
tile(1)
t=Image.new('RGB',(1024,630),paper);d=ImageDraw.Draw(t)
for i,line in enumerate(('IM WASCHRAUM','NICHT RAUCHEN','NO SMOKING','IN LAVATORY')):
    text(32,90+i*150,line,110,red,True,'lm')
t=t.resize((1024,256),Image.Resampling.LANCZOS)
save()
one(2,'VACANT','#e0f6dd','#006447',172)
one(3,'LAVATORY',ink,'#c8c8c2',147)
lines(4,'Aschenbecher','Ashtray',s=98)
lines(5,'Zum Verriegeln schieben','Slide to lock',s=72)
lines(6,'Bitte Tür verriegeln','Please lock door')
lines(7,'Nur für Papier','Paper towels only')
lines(8,'Kein Trinkwasser','Non-potable water',s=92)
lines(9,'Wickeltisch','Changing table',s=98)
lines(10,'Nur Toilettenpapier einwerfen','Toilet paper only',s=60)
lines(11,'Spülung','Flush',s=108)
tile(12)
text(675,72,'Barrierefrei',96);text(675,181,'Accessible',98,ink,False)
d.ellipse((111,17,163,69),navy)
d.arc((55,85,220,236),22,264,navy,22)
d.line([(137,76),(149,146),(238,146),(279,218),(313,205)],navy,23,joint='curve')
d.line((150,104,219,104),navy,17)
save()
tile(13,navy)
text(595,76,'Waschraum',96,paper);text(595,185,'Lavatory',93,paper,False)
for x in (88,216):
 d.ellipse((x-20,21,x+20,61),paper)
 d.rounded_rectangle((x-25,68,x+25,143),10,paper)
 for s in (-1,1):
  d.line((x+s*14,139,x+s*14,226),paper,18)
  d.line((x+s*24,79,x+s*44,145),paper,13)
d.polygon(((215,68),(171,173),(261,173)),paper)
save()
one(14,'First Class','#bca789','#352d29',146)
one(15,'Lufthansa',paper,navy,162)
lines(16,'Handseife','Hand wash',navy,'#e1deda',97)
lines(17,'Feuchtigkeitspflege','Moisturiser',navy,'#e5e2dd',82)
lines(18,'Mundspülung','Mouthwash',paper,navy,100)
lines(19,'Hygienebeutel','Sanitary bags',s=90)
lines(20,'Ruf • Call','Kabinenpersonal / Crew',s=73)
lines(21,'Bei Turbulenzen zum Sitz zurückkehren','Return to seat during turbulence',red,paper,45)
lines(22,'Rasierer','Shavers only   115 V',s=82)
lines(23,'Bitte Deckel schließen','Please close lid',s=68)
lines(24,'Öffnen   ›','Open   ›',s=104)
tile(25,'#363637')
text(512,79,'ZUM SITZPLATZ',94,'#eed294')
text(512,185,'RETURN TO SEAT',94,'#eed294')
save()
one(26,'WASTE',ink,'#b9bbb9',161)
lines(27,'Papierhandtücher','Paper towels',s=82)
one(28,'‹    FREI    •    VACANT',paper,'#006447',82)
lines(29,'Hygieneartikel','Amenities',navy,paper,96)
lines(30,'Zahnpflege','Dental kit',paper,'#285186',96)
tile(31)
t=Image.new('RGB',(512,512),paper);d=ImageDraw.Draw(t)
d.rectangle((61,293,363,336),ink)
for x in (379,414):d.rectangle((x,293,x+16,336),ink)
for x in (370,411):
    d.line([(x,269),(x,223),(x-48,162),(x-48,128),(x-23,76)],ink,15)
for y in (47,465):d.line([(55,y),(457,512-y)],red,27)
t=t.resize((1024,256),Image.Resampling.LANCZOS)
save()
master.save(OUT/'placards.png',optimize=True)
