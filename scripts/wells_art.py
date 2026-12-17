"""Generate fictional equipment ID plates, printed striping and port legends."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
from random import Random
folder=Path(__file__).resolve().parents[1]/'assets/wells'
folder.mkdir(exist_ok=True,parents=True)
fonts=Path('/System/Library/Fonts/Supplemental')
title=ImageFont.truetype(str(fonts/'Arial Narrow Bold.ttf'),44)
normal=ImageFont.truetype(str(fonts/'Andale Mono.ttf'),21)
atlas=Image.new('RGB',(1536,768))
rnd=Random(32)
for i,name in enumerate(('BLG   /   PINTLE','WLG   /   PIVOT','ACTUATOR','UPLOCK','HYDRAULIC','FWD','CLEAR','RETURN','PRESSURE')):
    ink,base=('#fdf4d7','#1b262b') if i%2==0 else ('#253442','#dcdcd7')
    if i>=5:ink,base=('#131c24','#fcd348') if i<7 else ('#eae5da',('#276046','#9f4528')[i-7])
    t=Image.new('RGB',(512,256),base);d=ImageDraw.Draw(t)
    d.rectangle((10,10,501,245),outline=ink,width=3)
    d.text((32,19),name,font=title,fill=ink)
    d.text((365,31),'ATA  32',font=normal,fill=ink)
    d.line((27,80,480,80),fill=ink,width=4)
    if i<5:
        d.multiline_text((31,94),'A380    A T L A S    |    32-%02d\nCOMPONENT ID     %02d - MLG - %02d'%(i+1,32,12+i),font=normal,fill=ink,spacing=8)
        x=32
        while x<478:
            w=rnd.randint(2,7)
            d.rectangle((x,169,x+w,220),fill=ink)
            x+=w+rnd.randint(3,10)
    elif i==6:
        for x in range(34,430,72):d.polygon(((x,219),(x+34,219),(x+84,103),(x+50,103)),fill=ink)
    else:d.polygon(((449,138),(146,138),(146,98),(57,160),(146,222),(146,181),(449,181)),fill=ink)
    atlas.paste(t,(512*(i%3),256*(i//3)))
atlas.save(folder/'plates.png',optimize=True)
