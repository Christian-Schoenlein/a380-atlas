"""Preserve the hero display, pack little placards, reduce carpet cost."""
from pathlib import Path
from PIL import Image
import sys,json,shutil

src=Path('qa/skyway/v4-aisle')
dst=Path('build/skyway/details')
images={m['index']:src/f"aisle-{m['i']}.webp" for m in json.loads((src/'aisle.meta').read_text())['tex']}
shutil.copyfile(images[19],dst/'aisle-0.webp')
atlas=Image.new('RGB',(1024,896),(158,158,158))
for index,(x,y,w,h) in json.load(sys.stdin).items():
    image=Image.open(images[int(index)]).convert('RGB').resize((w,h),Image.Resampling.LANCZOS)
    atlas.paste(image,(x,y))
    for k in range(1,5):
        atlas.paste(image.crop((0,0,w,1)),(x,y-k))
        atlas.paste(image.crop((0,h-1,w,h)),(x,y+h+k-1))
        atlas.paste(image.crop((0,0,1,h)),(x-k,y))
        atlas.paste(image.crop((w-1,0,w,h)),(x+w+k-1,y))
atlas.save(dst/'aisle-1.webp',quality=92,method=5)
carpet=Image.open(images[27]).convert('RGB').resize((384,384),Image.Resampling.LANCZOS)
carpet.save(dst/'aisle-2.webp',quality=87,method=5)
