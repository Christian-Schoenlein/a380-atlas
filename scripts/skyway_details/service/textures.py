"""Only the label tiles used by GU11, GU12 and the First washroom."""
import sys,json
from pathlib import Path
from PIL import Image
name=sys.argv[1]
src={'galley':'galleys','washroom':'lavatories'}[name]
tiles=json.load(sys.stdin)
atlas=Image.open(Path('assets')/src/'placards.png').convert('RGB')
out=Image.new('RGB',(tiles['width'],tiles['height']))
for x,y,w,h,u,v,s,t in tiles['pack']:
    out.paste(atlas.crop((x,y,x+w,y+h)).resize((s,t),Image.Resampling.LANCZOS),(u,v))
out.save(Path('build/skyway/details')/(name+'-0.webp'),quality=96,method=6)
