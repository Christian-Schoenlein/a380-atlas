"""Pack hidden-line guide layers as small alpha masks for the inspection loader."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse

import numpy as np
from PIL import Image, ImageFilter

ROOT=Path(__file__).resolve().parents[2]/'build/skyway'


def pack(task):
    src, dest=task
    out=dest/(src.stem+'.webp')
    with Image.open(src) as im:
        # A subpixel reconstruction filter prevents a 45° edge from alternating
        # between a single hot pixel and two dim ones when CSS resamples it.
        field=np.asarray(im.convert('L').filter(ImageFilter.GaussianBlur(.58)),dtype='f')
    # Fade the sensor boundary in portrait where a complete landscape
    # composition would otherwise end on a hard horizontal line.
    height,width=field.shape
    def feather(n,fraction):
        x=np.clip(np.minimum(np.arange(n),np.arange(n-1,-1,-1))/(n*fraction),0,1)
        return np.float32(x*x*(3-2*x))
    # Ignore the low, nearly flat surface tone. Quantising it into the
    # edge palette would turn a gently curved wall into visible bands.
    field=np.clip((field-20.)/143.,0,1)
    np.power(field,.68,out=field)
    field*=feather(height,.11)[:,None]
    field*=feather(width,.012)[None,:]
    mask=np.uint8(np.rint(field*23)*(255/23))
    if (mask>50).sum()<64:
        raise ValueError(f'No visible edges in {src}')
    study=Image.new('RGBA',(field.shape[1],field.shape[0]),'white')
    study.putalpha(Image.fromarray(mask))
    study.save(out,lossless=True,method=3)
    with Image.open(out) as check:
        assert np.array_equal(mask,np.asarray(check.getchannel('A')))
    return out.stat().st_size


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default=ROOT/'tmp/impressions')
    p.add_argument('--output',type=Path,default=ROOT/'line')
    p.add_argument('--jobs',type=int,default=6)
    p.add_argument('--boarding',action='store_true')
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    paths=('sit-*.png','bed-*.png','walk-0.png') if args.boarding else ('??-??.png',)
    jobs=[(f,args.output) for pattern in paths for f in sorted(args.base.glob(pattern))]
    if not jobs:raise ValueError('No line drawings to encode')
    with ProcessPoolExecutor(args.jobs) as pool:
        sizes=list(pool.map(pack,jobs))
    print(len(sizes),'studies,',sum(sizes),'bytes, median',int(np.median(sizes)))
