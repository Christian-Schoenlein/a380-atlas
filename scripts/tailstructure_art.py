"""Generate original explanatory identification plates for the cutaway model."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from random import Random

out=Path(__file__).resolve().parents[1]/'assets/tailstructure'
out.mkdir(parents=True,exist_ok=True)
fonts=Path('/System/Library/Fonts/Supplemental')
head=ImageFont.truetype(str(fonts/'Arial Narrow Bold.ttf'),44)
typewriter=ImageFont.truetype(str(fonts/'Andale Mono.ttf'),22)
atlas=Image.new('RGB',(2048,1024))
r=Random(344)
for i,(title,sub) in enumerate((
        ('ELEVATOR  /  EHA','MOTOR DRIVE UNIT'),('ELEVATOR  /  SERVO','HYDRAULIC CONTROL'),
        ('RUDDER  /  EBHA','POWER ELECTRONICS'),('TRIM TANK','TRANSFER UNIT'),
        ('VENT  /  SURGE','Z344   ACCESS 344AB'),('FUEL QUANTITY','CAPACITANCE PROBE'),
        ('OVERPRESSURE','TRIM TANK'),('FLAME ARRESTOR','NACA INLET'),
        ('GREEN','PRESSURE'),('YELLOW','PRESSURE'),('RETURN','HYDRAULIC'),
        ('ELECTRIC','AC SUPPLY'),('TRANSFER','FUEL'),('VENT','TRIM TANK'),
        ('BOND','AIRFRAME'),('CFRP','STABILISER'))):
    bg,fg=('#192b33','#f2f1e5') if i%2==0 else ('#e4e6d9','#192b33')
    if i>=8:bg,fg=('#116747','#e8af30','#26668c','#954638','#a04a28','#405954','#8b774a','#353634')[i-8],('#fdf4e0' if i!=9 else '#152323')
    a=Image.new('RGB',(512,256),bg);d=ImageDraw.Draw(a)
    d.rounded_rectangle((14,14,497,241),radius=10,outline=fg,width=3)
    d.text((34,23),title,font=head,fill=fg)
    d.line((34,85,478,85),fill=fg,width=3)
    d.text((34,96),sub,font=typewriter,fill=fg)
    if i<8:
        d.text((34,133),f'ATLAS   /   380    {i+1:02}   MOD  01',font=typewriter,fill=fg)
        x=34
        while x<470:
            w=r.randrange(2,8)
            d.rectangle((x,179,x+w,217),fill=fg);x+=w+r.randrange(2,7)
    else:
        d.polygon([(34,164),(410,164),(410,140),(478,180),(410,220),(410,196),(34,196)],fill=fg)
    atlas.paste(a,(512*(i%4),256*(i//4)))
atlas.save(out/'tags.png',optimize=True)
