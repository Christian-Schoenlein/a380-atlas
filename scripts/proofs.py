"""Make small labelled local proofs from the Blender camera manifest."""
from pathlib import Path
import sys,json,math,os,re
from PIL import Image,ImageDraw,ImageFont
d=Path(sys.argv[1])
w=int(os.getenv("THUMB","290"))
n=int(os.getenv("COLS","4"))
h=round(w*.575)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',size=13)
if len(sys.argv)>2:
 tours=json.loads(Path(sys.argv[2]).read_text())
 shots=[(scene[:2]+' '+view['camera'],scene[:2]+'~'+str(view['frame'])+' '+view['camera']) for scene,views in sorted(tours.items()) for view in views]
else:shots=[(p.stem,p.stem) for p in sorted(d.glob('*.png'))]
shots=[(d/(name+'.png'),label) for name,label in shots if (d/(name+'.png')).exists() and re.search(os.getenv('FILTER','.'),name)]
start=int(os.getenv('START','0'));end=int(os.getenv('END','999'));shots=shots[start:end]
im=Image.new('RGB',(n*(w+3)+3,math.ceil(len(shots)/n)*(h+24)+3),'#181a1d')
draw=ImageDraw.Draw(im)
for i,(p,key) in enumerate(shots):
 x=3+(i%n)*(w+3);y=3+(i//n)*(h+24)
 f=Image.open(p).convert("RGB");f.thumbnail((w,h),Image.Resampling.LANCZOS)
 im.paste(f,(x,y));draw.text((x+4,y+h+3),key,font=font,fill='#d2d7dd')
out=(d/os.environ.get('DEST','proof.jpg'))
if shots:im.save(out,quality=91)
print(len(shots))

