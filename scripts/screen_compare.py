"""Verify the framebuffer, not just the section settings stored in Blender."""
from pathlib import Path
import numpy as np
from PIL import Image
import sys
folder=Path(sys.argv[1])
assert (folder/'OK').is_file()
def read(k):
    with Image.open(folder/(k+'.png'))as im:
        w,h=im.size
        return np.asarray(im.convert('RGB').crop(tuple(round(a*b)for a,b in
            zip((w,h,w,h),(.062,.202,.574,.714)))),np.int16)
frames={k:read(k)for k in ('overview','section','deck','nose','restore','repeat')}
def check(a,b,expect):
    difference=np.abs(frames[a]-frames[b]).max(2)
    fraction=(difference>20).mean()
    mean=difference.mean()
    print(a,b,'%.3f%% non-noise pixels, mean %.3f'%(fraction*100,mean))
    assert fraction>.035 if expect else fraction<.012
for name in ['section','deck','nose']:check(name,'overview',True)
check('section','deck',True);check('nose','deck',True)
check('section','repeat',False);check('overview','restore',False)
print('All three cross-sections, their repeatability and restoration of the uncut view passed.')
