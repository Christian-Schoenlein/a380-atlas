"""Make small UI posters from the genuine camera and sectional proofs.
Only share.jpg appears in link previews. The landing page uses WebGL.
"""
import json
from pathlib import Path
from PIL import Image,ImageOps
import cairosvg

proofs=Path('qa/skyway')
out=Path('build/skyway')
(out/'covers').mkdir(exist_ok=True,parents=True)

def poster(name,image):
    im=ImageOps.fit(image.convert('RGB'),(624,350),method=Image.Resampling.LANCZOS)
    im.save(out/'covers'/(name+'.webp'),method=6,quality=89)

def view(folder,name):
    return Image.open(proofs/folder/(name+'.png'))

def square(name,source,box):
    image=view('sections','after-wide-'+source)
    poster(name,image.crop(box))

square('scan','Scan',(170,118,1270,735))
square('decks','Decks',(325,116,1320,720))
square('profile','Profile',(238,165,1168,684))
poster('plate',view('plate','after-wide-home').crop((113,147,1298,775)))
poster('cutaway',view('take2','5.78'))
poster('assembly',view('take2','8'))
with Image.open(next(Path('output/A380 Light/Gallery').glob('27-09 *'))) as captain:
    cover=ImageOps.fit(captain.convert('RGB'),(1440,828),method=Image.Resampling.LANCZOS)
    cover.save(out/'covers'/'cockpit.webp',method=6,quality=85)
im=Image.open(next(Path('output/A380 Light/Gallery').glob('25-21 *')))
ImageOps.fit(im,(1440,756),method=Image.Resampling.LANCZOS).save(out/'share.jpg',quality=93,optimize=True)
cairosvg.svg2png(url='viewer/skyway/icon.svg',write_to=str(out/'touch.png'),output_width=180,output_height=180)
