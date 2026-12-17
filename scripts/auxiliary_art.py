"""Small original decals for the PW980 and bay. Run with .venv/bin/python."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1]/'assets/auxiliary'
root.mkdir(exist_ok=True,parents=True)
font='/System/Library/Fonts/Supplemental/Arial'
art=Image.new('RGB',(1536,1536))
d=ImageDraw.Draw(art)
def box(x,y,a,b,c): d.rectangle((x+xo,y+yo,a+xo,b+yo),fill=c)
def line(x,y,a,b,c,w=2):d.line((x+xo,y+yo,a+xo,b+yo),fill=c,width=w)
def label(x,y,t,k,c='white',bold=True):
    f=ImageFont.truetype(font+(' Bold' if bold else '')+'.ttf',k)
    d.text((x+xo,y+yo),t,fill=c,font=f,anchor='mm')
for i,name in enumerate(('PW980','GENERATOR','THSA','BLEED AIR','315AL','315AR','315BL','313AB','313AZ','317AB','AIR INTAKE','OIL','CAUTION','APU','HYDRAULIC','FWD','FIRE','SIGHT')):
    xo=i%3*512;yo=i//3*256
    ink='#202631';paper='#e4e6e5';red='#b41e1d'
    if i<4:
        box(0,0,511,255,'#084578' if i==0 else ink)
        for x in (10,501):line(x,10,x,245,paper)
        for y in (10,245,80,130,180):line(10,y,501,y,paper)
        label(256,47,name,54)
        for y,left,right in [(104,'ASSEMBLY',('AUXILIARY POWER','AC   •   120 kVA','STABILIZER','PNEUMATIC')[i]),(156,'TYPE',('PW980A','115 / 200 V','TRIM ACTUATOR','VALVE')[i]),(210,'INSTALLATION','A380 – 800')]:
            label(95,y,left,21,paper,False);label(336,y,right,26);line(182,80,182,245,paper)
    elif i<11:
        box(0,0,511,255,paper)
        label(256,100,name,106 if i<10 else 63,ink)
        label(256,195,'APU   /   ACCESS' if i<10 else 'KEEP CLEAR',40,ink)
    elif i==17:
        box(0,0,511,255,'#cecac1')
        # Portrait oil-level plate, rotated after drawing.
        s=Image.new('RGB',(256,512),'#cecac1'); q=ImageDraw.Draw(s)
        q.rounded_rectangle((94,15,162,497),26,fill='#b9e6ea',outline=ink,width=4)
        q.rectangle((98,93,158,477),fill='#e8a653')
        for x,y,t in [(50,178,'FULL'),(50,232,'1 LT'),(207,89,'FULL'),(207,140,'1 LT'),(207,384,'ADD'),(50,454,'RUN'),(206,454,'OFF')]:
            q.text((x,y),t,font=ImageFont.truetype(font+' Bold.ttf',22),fill=ink,anchor='mm')
            q.line((x-40,y+16,x+40,y+16),fill=ink,width=2)
        art.paste(s.transpose(Image.Transpose.ROTATE_90),(xo,yo))
    else:
        box(0,0,511,255,'#f1bd42' if i in (11,12) else paper)
        box(10,10,501,103,red if i in (12,16) else ink)
        label(256,60,name,64)
        label(256,167,('SERVICE','HOT SURFACE','ZONE 310','PRESSURE','◀','EXTINGUISHER')[i-11],48,ink)
        line(12,222,500,222,ink,6)
art.save(root/'plates.png')
