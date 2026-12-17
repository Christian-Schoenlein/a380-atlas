"""Shoot and assemble the large nose-to-tail cutaway without an enormous Cycles buffer.

Use --width 2560 --grid 2 --compare --samples 12 to verify the frustum
shifts against a single full-size film before rendering at print resolution.
"""
from pathlib import Path
import math,os,argparse,json,subprocess,hashlib
from PIL import Image,ImageStat
import numpy as np
root=Path(__file__).resolve().parents[1]
os.chdir(root)
ap=argparse.ArgumentParser()
ap.add_argument('--width',type=int,default=24000)
ap.add_argument('--grid',type=int,default=8)
ap.add_argument('--frame',type=int,default=1)
ap.add_argument('--scene',default='41')
ap.add_argument('--samples',type=int,default=60)
ap.add_argument('--batch',type=int,default=5)
ap.add_argument('--guard',type=int,default=72)
ap.add_argument('--blend',default='output/A380 Atlas.blend')
ap.add_argument('--out',default='output/A380 - Cutaway.png')
ap.add_argument('--compare',action='store_true')
ap.add_argument('--noise',type=float,default=.013)
ap.add_argument('--verify',action='store_true')
args=ap.parse_args()
W,H=args.width,round(args.width*.575)
n,g=args.grid,args.guard
assert n>=1 and W%n==0 and H%n==0 and W>H
wx,hy=W//n,H//n
assert wx>g*4 and hy>g*4
source=Path(args.blend)
dest=Path(args.out)
assert source.is_file() and dest.suffix=='.png'
stem=f'{args.scene}-{args.frame:02d}-{W}-{n}x{n}-{args.samples}'
folder=Path('build/print')/stem
folder.mkdir(parents=True,exist_ok=True)
dest.parent.mkdir(parents=True,exist_ok=True)
spec=dict(scene=args.scene,frame=args.frame,width=W,height=H,grid=n,guard=g,
    noise=args.noise,samples=args.samples,model=source.name,bytes=source.stat().st_size,
    mtime_ns=source.stat().st_mtime_ns)
record=folder/'film.json'
if record.exists():assert json.loads(record.read_text())==spec,(record,'Choose a new film directory for a different source')
record.write_text(json.dumps(spec,indent=2)+'\n')

def tile(i,j):
    return dict(file=str(folder/f'{i:02}-{j:02}.png'),
        bounds=[max(0,i*wx-g),max(0,j*hy-g),min(W,(i+1)*wx+g),min(H,(j+1)*hy+g)])
def check(t):
    p=Path(t['file'])
    if not p.exists():return False
    x,y,r,b=t['bounds']
    with Image.open(p) as im:
        assert im.size==(r-x,b-y) and im.mode=='RGB',p
        im.verify()
    return True
def capture(pending):
    if not pending:return
    assert not args.verify, pending[0]['file']
    env=dict(os.environ,CUT_BATCH=json.dumps(dict(spec,tiles=pending)))
    subprocess.run(['scripts/blender',str(source),'-P','scripts/cut_tiles.py'],check=True,env=env)
    for t in pending:assert check(t)
def mix(a,b,horizontal):
    # Both samples retain at least half the guard strip for the denoiser.
    f=a.shape[int(horizontal)]
    weights=(np.arange(f,dtype='f')+.5)/f
    weights=.5-.5*np.cos(weights*math.pi)
    t=weights[None,:,None] if horizontal else weights[:,None,None]
    return np.rint(a*(1.-t)+b*t).astype('u1')
def compose():
    f=g//2
    im=Image.new('RGB',(W,H))
    errors=[]
    def delta(a,b):
        err=np.abs(a.astype('i2')-b.astype('i2'))
        errors.append((round(float(err.mean()),4),round(float(np.percentile(err,99)),2)))
    last=None
    for j in range(n):
        low,high=max(0,j*hy-g),min(H,(j+1)*hy+g)
        row=np.empty((high-low,W,3),dtype='u1')
        for i in range(n):
            t=tile(i,j)
            with Image.open(t['file']) as src: pixels=np.asarray(src)
            start,stop=i*wx,(i+1)*wx
            u=start-t['bounds'][0]
            if i:
                a=row[:,start-f:start+f]
                b=pixels[:,u-f:u+f]
                delta(a,b)
                a[:]=mix(a,b,True)
            skip=f if i else 0
            row[:,start+skip:min(W,stop+f)]=pixels[:,u+skip:u+wx+f]
        if j:
            top=row[g-f:g+f]
            delta(last,top)
            top[:]=mix(last,top,False)
        if j<n-1:last=row[-g-f:-g+f].copy()
        first=0 if j==0 else g-f
        lastline=high-low if j==n-1 else high-low-g-f
        im.paste(Image.fromarray(row[first:lastline]),(0,low+first))
        print('Composed row',j+1,n,flush=True)
    if errors:
        print('Overlap residuals before feathering. Mean, p99, worst band',np.mean(errors,axis=0),max(errors),flush=True)
        assert np.mean(errors,axis=0)[0]<6.0
    return im

tasks=[tile(i,j) for j in range(n) for i in range(n)]
reference={'bounds':[0,0,W,H],'file':str(folder/'reference.png')}
if args.compare:tasks+=[reference]
queue=[t for t in tasks if not check(t)]
print('Film',W,H,'pending',len(queue),'of',len(tasks),flush=True)
for i in range(0,len(queue),args.batch):
    capture(queue[i:i+args.batch])
    print('Shot',min(len(queue),i+args.batch),'of',len(queue),'remaining tiles',flush=True)
Image.MAX_IMAGE_PIXELS=max(Image.MAX_IMAGE_PIXELS,W*H+1)
image=compose()
if args.compare:
    assert W<8400
    a=np.asarray(image).astype('i2');b=np.asarray(Image.open(reference['file'])).astype('i2')
    diff=np.abs(a-b)
    print('Compared with single-frame render',diff.mean(),np.percentile(diff,99),'p99',flush=True)
    assert diff.mean()<4 and np.percentile(diff,99)<35
    Image.fromarray((diff*5).clip(0,255).astype('u1')).save(folder/'error.png')
sm=image.copy() if W<4000 else image.reduce(max(1,round(W/2500)))
sm.thumbnail((2600,1600),Image.Resampling.LANCZOS)
p=Path('qa')/(stem+'.jpg')
sm.save(p,quality=95,subsampling=0)
assert max(ImageStat.Stat(sm).stddev)>19
tmp=dest.with_name('.'+dest.stem+'-partial.png')
image.save(tmp,compress_level=5,dpi=(300,300))
with Image.open(tmp) as final:
    assert final.size==(W,H) and final.mode=='RGB'
    final.verify()
tmp.replace(dest)
with dest.open('rb') as binary:digest=hashlib.file_digest(binary,'sha256').hexdigest()
print('Finished',dest,W,H,dest.stat().st_size,digest,flush=True)
