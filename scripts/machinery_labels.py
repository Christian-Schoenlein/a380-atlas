"""Generate small local transparent ink masks. Run once with the project venv."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'assets/machinery'
out.mkdir(parents=True,exist_ok=True)
def font(n,face='Arial Bold'):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/'+face+'.ttf',n)
def start(w,h):
    global im,d
    im=Image.new('RGBA',(w,h),(0,0,0,0));d=ImageDraw.Draw(im)
def save(name):
    im.save(out/(name+'.png'),optimize=True)
def words(x,y,text,n,color,face='Arial Bold'):
    d.text((x,y),text,font=font(n,face),fill=color,anchor='mm')
red='#a3252a'; black='#292b30'; navy='#001b41'
start(650,480)
words(325,231,'MK',393,navy)
im=im.crop(im.getbbox()); save('MK')
start(1600,430)
d.polygon([(0,219),(265,48),(265,144),(862,144),(862,282),(265,282),(265,375)],red)
words(564,212,'DANGER',120,'white','Arial Black')
d.ellipse((944,53,1270,379),outline=red,width=36)
d.ellipse((1075,103,1144,172),fill=black)
d.line([(1110,174),(1110,238),(1053,320)],black,24)
d.line([(1110,238),(1162,318)],black,24)
d.line([(1032,217),(1110,187),(1187,217)],black,23)
d.line([(1003,108),(1212,326)],red,31)
words(1432,138,'ENGINE',67,black); words(1432,222,'INTAKE',67,black); words(1432,299,'KEEP CLEAR',45,black)
save('danger')
im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
d=ImageDraw.Draw(im)
d.rectangle((741,146,1328,280),fill=red)
d.rectangle((0,0,320,429),fill=(0,0,0,0))
words(1036,212,'DANGER',120,'white','Arial Black')
words(168,138,'ENGINE',67,black); words(168,222,'INTAKE',67,black); words(168,299,'KEEP CLEAR',45,black)
save('danger-right')
start(1100,390)
words(550,85,'WARNING',123,red,'Arial Black'); words(550,208,'STAND CLEAR OF INTAKE',85,red)
words(550,322,'WHEN ENGINE IS RUNNING',81,red);save('warning')
for title,txt in [('oil','OIL TANK'),('open','PUSH TO OPEN'),('hyd','HYDRAULIC'),('lock','LOCKED'),('tow','24GC'),('service','DAILY CHECK')]:
    start(720,184);words(360,80,txt,81,black);words(360,147,'ACCESS    /    SERVICE',37,black);save(title)
for name,txt in [('brand','MICHELIN'),('main','1400 × 530 R23'),('nose','1270 × 455 R22'),('air','AIR    X'),('radial','RADIAL   •   TUBELESS')]:
    start(1520,198);words(760,91,txt,117 if len(txt)<17 else 90,'#434346','Arial Bold Italic' if name=='brand' else 'Arial Bold')
    im=im.crop(im.getbbox());save(name)
