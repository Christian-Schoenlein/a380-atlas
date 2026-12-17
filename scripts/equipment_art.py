"""Generate the original, fictional inventory stickers and grille prints."""
from pathlib import Path
from random import Random
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1]
dst=root/'assets/equipment'
dst.mkdir(parents=True,exist_ok=True)
fontdir=Path('/System/Library/Fonts/Supplemental')
rng=Random(830)
names=['AERO  /  LRU','MODULAR','DATA UNIT','INTERFACE','CASSETTE','ELECTRONICS','CONTROL','INTERFACE']
def font(size,bold=False):
    return ImageFont.truetype(str(fontdir/('Arial Narrow Bold.ttf' if bold else 'Andale Mono.ttf')),size)
a=Image.new('RGB',(2048,1024))
for i in range(64):
    x,y=i%8*256,i//8*128
    light=i<12 or 32<=i<48
    bg,fg=('#e2e1d8','#152036') if light else ('#22272d','#e3e1d7')
    q=Image.new('RGB',(256,128),bg); d=ImageDraw.Draw(q)
    def label(x,y,t,k,col=fg,bold=False):
        d.text((x,y),t,font=font(k,bold),fill=col,anchor='lm')
    if i<32:
        d.rectangle((6,6,249,121),outline=fg,width=2)
        d.line((6,36,249,36),fg,2)
        label(12,21,names[i%8],22,fg,True)
        label(178,22,'A / %02d'%(i+1),17)
        label(14,50,'MOD    EA-%04d-%02d'%(rng.randrange(5000,9700),i),17)
        label(14,72,'SN   %06d   /   K'%rng.randrange(900000),17)
        k=15
        while k<235:
            w=rng.randint(1,6)
            d.rectangle((k,89,k+w,111),fg); k+=w+2+rng.randint(1,5)
    elif i<48:
        d.rectangle((0,0,255,127),'#d0d5d1')
        label(9,65,('E %02d'% (i-31)),80,'#18252e',True)
        d.rectangle((157,12,242,115),'#19313f')
        label(170,65,'MK',44,'#eaeedd',True)
    elif i<56:
        d.rectangle((0,0,255,127),['#a63c25','#c27526','#234a6d','#222b31'][i%4])
        label(12,36,'A 3 8 0',42,'#fbedd5',True)
        label(12,91,names[i%8],34,'#fbedd5',True)
    else:
        d.rectangle((0,0,255,127),['#262d35','#3c4246','#958367','#636e72'][i%4])
        for yy in range(8,128,16):
            for xx in range(8+(yy//16%2)*8,256,16):
                d.ellipse((xx-5,yy-5,xx+5,yy+7),'#879293')
                d.ellipse((xx-5,yy-6,xx+5,yy+5),'#080d12')
    a.paste(q,(x,y))
a.save(dst/'inventory.png',optimize=True)
