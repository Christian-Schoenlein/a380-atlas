"""Lossless stills for the web edition. Never edit the original Blender prints."""
import argparse
import hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, features

BASE = Path(__file__).resolve().parents[2]
SRC = BASE / 'output/A380 Light/4K'
DEST = BASE / 'build/skyway/press/4K'


def convert(task):
    source, verify = task
    out = DEST / (source.stem + '.webp')
    with Image.open(source) as image:
        assert image.mode == 'RGB' and image.width == 3840 and image.getexif().get(274,1) == 1
        pixels = image.tobytes()
        if not verify and not out.is_file():
            tmp = out.with_suffix('.tmp')
            # No EXIF or Blender text chunks. Construct a fresh pixel-only image.
            raw = Image.frombytes('RGB',image.size,pixels)
            raw.save(tmp,format='WEBP',lossless=True,method=4)
            tmp.replace(out)
        with Image.open(out) as check:
            assert check.format == 'WEBP' and check.size == image.size
            assert not check.getexif() and not check.info.get('xmp')
            assert check.mode == image.mode and check.tobytes() == pixels, source
    return (len(pixels)//3,source.stat().st_size,out.stat().st_size,hashlib.sha256(pixels).digest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',help='Only compare all decoded pixels.')
    parser.add_argument('--jobs',type=int,default=5)
    opts=parser.parse_args()
    sources=sorted(SRC.glob('*.png'))
    assert sources and features.check('webp')
    if not opts.verify:
        DEST.mkdir(parents=True,exist_ok=True)
    total=before=after=0
    digest=hashlib.sha256()
    with ProcessPoolExecutor(opts.jobs) as pool:
        for i, (n,raw,size,tag) in enumerate(pool.map(convert,((f,opts.verify) for f in sources)),1):
            total+=n
            before+=raw
            after+=size
            digest.update(tag)
            if i%10==0 or i==len(sources):
                print(f'{i}/{len(sources)}  {total:,} pixels  {before:,} to {after:,} bytes',flush=True)
    assert {f.stem for f in sources} == {f.stem for f in DEST.glob('*.webp')}
    print('RGB SHA-256 chain',digest.hexdigest())


if __name__ == '__main__':
    main()
