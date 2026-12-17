"""Inspect physically matched sensor rectangles from photometry-test.mjs.

A screenshot can include extra sky to fit the controls. Comparisons use
the intersection of both sensor rectangles instead of the window bounds.
"""
import os,json,argparse,itertools,functools,math
from pathlib import Path
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parents[1]
os.chdir(root)
qa=Path('qa/photometry')
gallery=Path('output/A380 Atlas/Gallery')
cv2.setNumThreads(1)
@functools.lru_cache(maxsize=24)
def meta(run):
    p=qa/run/'run.json'
    return json.loads(p.read_bytes())['views']
def box(p):
    x,y,w,h=p
    return (x,y,x+w,y+h)
def still(path):
    with Image.open(path) as im:return im.convert('RGB')
def frame(key,run):
    if run=='blender':
        im=still(next(gallery.glob(key+'  *.jpg')))
        return im,(0.,0.,im.width,im.height)
    if run=='cover':
        assert key=='25-21'
        im=still('build/Twilight.png')
        u=im.width*.748;v=u*.575
        return im,box([im.width-u,(im.height-v)*.5,u,v])
    im=still(qa/run/(key+'.jpg'))
    return im,box(meta(run)[key]['crop'])
def sensor(key,runs,width=560,roi=(0.,0.,1.,1.)):
    return align([frame(key,r) for r in runs],width,roi)

def align(samples,width=560,roi=(0.,0.,1.,1.)):
    left,top,right,bottom=roi
    for im,(a,b,c,d) in samples:
        left=max(left,-a/(c-a));top=max(top,-b/(d-b))
        right=min(right,(im.width-a)/(c-a));bottom=min(bottom,(im.height-b)/(d-b))
    output=[]
    h=max(1,round(width*.575*(bottom-top)/(right-left)))
    for im,(a,b,c,d) in samples:
        rect=(max(0.,a+(c-a)*left),max(0.,b+(d-b)*top),min(im.width,a+(c-a)*right),min(im.height,b+(d-b)*bottom))
        output.append(im.resize((width,h),Image.Resampling.LANCZOS,box=rect))
    return output
def label(font):
    for name in ('/System/Library/Fonts/Supplemental/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if Path(name).exists():return ImageFont.truetype(name,font)
    return ImageFont.load_default(size=font)
def plate(keys,runs,width=460,out=None,roi=(0.,0.,1.,1.),captions=True):
    size=max(12,round(width*.034))
    f=label(size)
    title=size+12 if captions else 0
    imgs=[sensor(key,runs,width,roi)for key in keys]
    canvas=Image.new('RGB',(len(runs)*(width+2)-2,sum(v[0].height+title+2 for v in imgs)-2),'#101824')
    draw=ImageDraw.Draw(canvas);y=0
    for key,line in zip(keys,imgs):
        for i,img in enumerate(line):
            x=i*(width+2)
            if captions:draw.text((x+5,y+4),key+'   '+runs[i],font=f,fill='#DDE1EC')
            canvas.paste(img,(x,y+title))
        y+=title+line[0].height+2
    if out:canvas.save(out,quality=95,subsampling=0)
    return canvas
def evaluate(ref,pred,mask=None):
    ref=np.asarray(ref,dtype='f')/255.
    pred=np.asarray(pred,dtype='f')/255.
    def avg(a):
        if mask is not None:a=a[mask]
        return round(float(a.mean()),5)
    def blur(a):
        return cv2.GaussianBlur(a,(11,11),1.5)
    x,y=[cv2.cvtColor(a,cv2.COLOR_RGB2GRAY)for a in (ref,pred)]
    lab=[cv2.cvtColor(blur(a),cv2.COLOR_RGB2Lab)for a in (ref,pred)]
    u,v=blur(x),blur(y);u2=u*u;v2=v*v;uv=u*v
    ss=(2*uv+.0001)*(2*(blur(x*y)-uv)+.0009)/((u2+v2+.0001)*(blur(x*x+y*y)-u2-v2+.0009))
    return dict(rgb=avg(np.abs(pred-ref)*255),luma=avg((y-x)*255),ssim=avg(ss),
       delta=avg(np.linalg.norm(lab[0]-lab[1],axis=2)),contrast=round(float(y.std()/max(.0001,x.std())),4))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('run')
    p.add_argument('keys',nargs='*')
    p.add_argument('--compare',default='before')
    p.add_argument('--ref',default='blender')
    p.add_argument('--width',type=int,default=540)
    p.add_argument('--summary',action='store_true')
    p.add_argument('--save')
    opt=p.parse_args()
    runs=opt.compare.split()+[opt.run,opt.ref]
    keys=opt.keys or list(meta(opt.run))
    if opt.summary:
        result={}
        for k in keys:
            images=sensor(k,runs,opt.width)
            result[k]={label:evaluate(images[-1],im)for label,im in zip(runs,images[:-1])}
        (qa/opt.run/'error.json').write_text(json.dumps(result,indent=2))
        for r in runs[:-1]:
            print(r,'mean',','.join(k+' %.2f'%np.mean([v[r][k]for v in result.values()])for k in ('rgb','luma','ssim','delta','contrast')))
            print('by view',', '.join('%s %.2f'%(key,v[r]['rgb'])for key,v in result.items())[:480])
    if not opt.summary or opt.save:
        plate(keys,runs,opt.width,opt.save or qa/opt.run/'strip.jpg')
