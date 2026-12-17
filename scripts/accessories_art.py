"""Print plates and tubular weave for the Trent 970 fan case."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
out=Path(__file__).resolve().parents[1]/'assets'/'accessories'
out.mkdir(parents=True,exist_ok=True)
def text(draw,x,y,value,size,col):
    font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf',size)
    draw.text((x,y),value,font=font,fill=col,anchor='mm')
for key,title,sub,colour in (
    ('oil','ENGINE OIL','TRENT 900   •   OIL SYSTEM','#9f2920'),
    ('filter','SCAVENGE FILTER','OIL RETURN','#2e3536'),
    ('fuel','FUEL / OIL','HEAT EXCHANGER','#2e3536'),
    ('control','ENGINE CONTROL','TRENT 900   /   EEC','#242729'),
    ('drive','EXTERNAL GEARBOX','MODULE   06','#343739'),
    ('hot','CAUTION','HOT SURFACE','#b72f19'),
    ('vfg','GENERATOR','VARIABLE FREQUENCY','#343739')):
    im=Image.new('RGB',(640,267),'#d8d6c6')
    d=ImageDraw.Draw(im)
    d.rectangle((6,6,634,261),outline='#212122',width=4)
    d.rectangle((15,15,625,147),fill=colour)
    text(d,320,77,title,min(110,1100//len(title)),'#fffdf2')
    text(d,320,198,sub,50,'#13181a')
    im.save(out/(key+'.png'))
im=Image.new('RGB',(128,560),'#acaeaa')
d=ImageDraw.Draw(im)
text(d,63,14,'MAX',23,'#0e1114')
for i in range(13):
    y=44+36*i
    for s in (-1,1):
        d.line((64+s*18,y,64+s*30,y),fill='black',width=3)
    if i%2==0:text(d,104,y,str(i),21,'#141516')
text(d,63,538,'US QT',23,'#10151a')
im.save(out/'level.png')
y,x=np.mgrid[0:256,0:256]*8/256
u,v=x+y,x-y
w=np.where((np.floor(u)+np.floor(v))%2,v,u)
a=(.6+.32*np.sin((w%1)*np.pi)+.08*np.cos(w*np.pi*8))*np.where((np.floor(u)+np.floor(v))%2,1,.77)
im=Image.fromarray(np.uint8(a*255))
im.save(out/'weave.png')
