"""Original illustrative tags for section 21. No real serial numbers."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from random import Random
out=Path(__file__).resolve().parents[1]/'assets/centrebox'
out.mkdir(parents=True,exist_ok=True)
fontdir=Path('/System/Library/Fonts/Supplemental')
h=ImageFont.truetype(str(fontdir/'Arial Narrow Bold.ttf'),44)
m=ImageFont.truetype(str(fontdir/'Andale Mono.ttf'),27)
r=Random(21)
atlas=Image.new('RGB',(2048,1024))
for i,name in enumerate(('CENTRE BOX','ACCESS COVER','RAM AIR','COOLANT','CONDENSER','EVAPORATOR','RESERVOIR','PUMP MODULE','AIR CYCLE','DUAL MATRIX','COMPRESSOR','CONTROL UNIT','RETURN','SUPPLY','FWD','DRAIN')):
    base,ink=('#172532','#e1e2db') if i%2 else ('#dadad0','#202425')
    if i>=12:base,ink=['#9d4c37','#206681','#c19b2a','#343b3e'][i-12],'#f4f3eb'
    art=Image.new('RGB',(512,256),base);d=ImageDraw.Draw(art)
    d.rounded_rectangle((12,12,499,243),12,outline=ink,width=3)
    d.text((32,28),name,font=h,fill=ink)
    d.text((393,37),'21/%02d'%i,font=m,fill=ink)
    d.line((27,87,484,87),fill=ink,width=3)
    if i<12:
        d.text((30,94),'ASSY  380   S %02d    REV  %s'%(i+1,chr(65+i%6)),font=m,fill=ink)
        d.text((30,133),'REF   ATLAS   /   %05d'%r.randint(1,99999),font=m,fill=ink)
        n=29
        while n<477:
            k=r.randint(2,8)
            d.rectangle((n,183,n+k,222),fill=ink);n+=k+r.randint(2,6)
    else:
        d.polygon([(82,136),(354,136),(354,100),(450,164),(354,221),(354,190),(82,190)],ink)
    atlas.paste(art,(512*(i%4),256*(i//4)))
atlas.save(out/'tags.png',optimize=True)
