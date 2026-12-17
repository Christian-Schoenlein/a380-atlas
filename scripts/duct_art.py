"""Original identification bands for the distribution assemblies."""
from PIL import Image,ImageFont,ImageDraw
from pathlib import Path
from random import Random
folder=Path(__file__).resolve().parents[1]/'assets/interior'
fonts=Path('/System/Library/Fonts/Supplemental')
head=ImageFont.truetype(str(fonts/'Arial Narrow Bold.ttf'),44)
body=ImageFont.truetype(str(fonts/'Andale Mono.ttf'),21)
atlas=Image.new('RGB',(2048,1024))
rnd=Random(87)
for i in range(16):
    key=('MD   %02d'%(i+1) if i<8 else 'UD   %02d'%(i-7)) if i<15 else 'CABIN'
    base=('#fcf2d5' if i<8 else '#daeeed') if i<15 else '#f7be44'
    ink='#203839'
    tile=Image.new('RGB',(512,256),base);d=ImageDraw.Draw(tile)
    d.rectangle((6,6,505,249),outline=ink,width=4)
    d.rectangle((6,6,505,76),fill=ink)
    d.text((24,16),'AIR   /   '+key,font=head,fill=base)
    for x in [381,419,457]:d.polygon([(x,22),(x+18,22),(x+32,42),(x+18,62),(x,62),(x+14,42)],base)
    d.text((25,89),'ATA 21   DISTRIBUTION   /   CABIN AIR',font=body,fill=ink)
    d.text((25,121),'A380    •    ZONE ASSEMBLY    %02d'%(i+1),font=body,fill=ink)
    x=24
    while x<476:
        w=rnd.randint(2,7)
        d.rectangle((x,169,x+w,220),fill=ink)
        x+=w+rnd.randint(3,10)
    atlas.paste(tile,((i%4)*512,i//4*256))
atlas.save(folder/'ducts.png')
