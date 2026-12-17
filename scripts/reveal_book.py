"""Create a self-contained cutaway viewer and a compact comparison for the thread."""
from pathlib import Path
import base64,io,os,html,json,hashlib,sys
from PIL import Image
root=Path(__file__).resolve().parents[1]
os.chdir(root)
qa=Path('qa/reveal')
qa.mkdir(parents=True,exist_ok=True)
pages=[
('41-01','Airbus A380-841','Drag to reveal the interior',52),
('01-48','Flight deck','From the observer’s seat'),
('01-21','First Class','Eight suites upstairs'),
('01-43','Main deck','Inside Economy'),
('41-08','Trent 970','Drag to open the engine',56),
('45-01','Exploded view','60 assemblies'),
('25-21','Above the clouds','Twilight cruise'),
('41-05','Behind the radome','Drag to reveal the nose',55),
('01-59','Crew rest','Twelve berths below the cabin'),
('01-30','Business Class','Upper deck'),
('47-01','First Class at night','Suite 1A'),
('44-01','Landing gear','Five units and 22 wheels'),
('41-03','Side profile','Drag across all three levels',52),
('41-02','Forward quarter','Drag across the wing root',63),
('41-04','Wing and decks','Drag to reveal the spars',58),
('41-06','Nose section','Drag to reveal the flight deck',56),
('41-07','Behind the windows','Drag across the upper and main decks',54),
('41-09','Outboard engine','Drag across the fan and core',49),
('41-10','Aft service bays','Drag through the pressure bulkhead',58),
('41-11','Tail cone','Drag to reveal the auxiliary power unit',62),
('20-02','Cross sections','Three stations along the fuselage'),
('04-01','Deck layout','Passenger cabins and cargo holds'),
('08-01','Airframe','Frames and stringers'),
('37-01','Inside the engine','Three concentric shafts'),
('40-01','Rotor assemblies','Low, intermediate and high pressure'),
('01-35','Aft staircase','Between the two passenger decks'),
('01-25','First Class washroom','Upper deck'),
('46-08','Business Class beds','Parallel window pair'),
('27-20','Night flight','Main cabin'),
('27-08','Panel lighting','Flight deck at night'),
('19-07','Forward cargo door','Looking into the hold'),
('01-61','Freight','Lower deck containers'),
('43-01','Climb','Main landing gear in transit'),
('01-03','D-AIMK','Parked on the apron'),
('24-01','In flight','Daylight cruise'),
('25-23','Wingtip','At sunset')]
optional={'46-08','47-01'}
def bytes_for(im,edge,q):
    h=int(edge*23/40)
    img=im.resize((edge,h),Image.Resampling.LANCZOS)
    f=io.BytesIO()
    img.save(f,format='JPEG',quality=q,subsampling=0,optimize=True)
    return f.getvalue()

def locate(key):
    picks=list(Path('output/Gallery').glob(key+'  *.jpg'))
    if len(picks)!=1:
        if key in optional and '--draft' in sys.argv:
            return Path('qa/sleep-a')/(key+'.png')
        raise FileNotFoundError(key)
    high=Path('output/4K')/(key[:2]+picks[0].stem[6:]+'.png')
    return high if high.exists() else picks[0]

def cache(src,w,q):
    dst=qa/f'{hashlib.sha256((src.name+str(src.stat().st_mtime_ns)).encode()).hexdigest()[:10]}-{w}-{q}.jpg'
    if not dst.exists():
        with Image.open(src)as im:
            assert abs(im.width/im.height-40/23)<.004,(src,im.size)
            dst.write_bytes(bytes_for(im.convert('RGB'),w,q))
    return dst

def encode(p,embed):
    if embed:return 'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode('ascii')
    return str(p.resolve())

def make(mode):
    compact=mode=='inline'
    thumb=[];pics=[];refs=[]
    esc=html.escape
    for i,(key,title,note,*split) in enumerate(pages[:12] if compact else pages):
        src=locate(key)
        open_src=src if split else None
        if split:src=Path('build/reveal')/(key[3:]+'.png')
        name=esc(title)
        source=[]
        for kind,p in (('pic',src),('cut',open_src)):
            if not p:continue
            large=cache(p,1200 if compact else 1920,86 if compact else 91)
            low=cache(p,208,82)
            source.append(low)
            alt=name if not split else name+(' interior' if kind=='cut' else ' exterior')
            pics.append(f'<img id="{kind}{i}" src="{encode(large,not compact)}" alt="{alt}" loading="lazy">')
        small=source[0]
        if split:
            small=qa/('comparison-'+source[0].stem+'-'+source[1].stem+'.jpg')
            if not small.exists():
                lower,upper=[Image.open(a) for a in source]
                lower.paste(upper.crop((0,0,104,upper.height)),(0,0))
                lower.save(small,quality=91,subsampling=0)
        attrs=f'data-dual="{split[0]}" ' if split else ''
        thumb.append(f'<button {attrs}data-shot="{key}" title="{name}" data-note="{esc(note)}" aria-label="{name}"><img src="{encode(small,not compact)}" alt="" draggable="false"></button>')
        refs.append((key,title,src.name,open_src.name if open_src else None))
    s=Path('viewer/study.html').read_text()
    s=s.replace('<!--thumbs-->','\n'.join(thumb)).replace('<!--pictures-->','\n'.join(pics))
    out=qa/'Inline.html' if compact else Path('output/Inside A380.html')
    if not compact:
        s=s.replace('/*standalone*/',Path('viewer/study.css').read_text())
        s=s.replace('<!--mast-->','<header><div><b>A380</b><span>D-AIMK</span></div><small>Inside the aircraft</small></header>')
        s=s.replace('<!--links-->','<footer><span>A380-841</span><span>Visual reconstruction from public drawings</span></footer>')
        if '--draft' in sys.argv:out=qa/'Draft.html'
        (qa/'pictures.json').write_text(json.dumps(refs,indent=2))
    out.write_text(s)
    print(out,len(thumb),'views',sum(bool(r[3]) for r in refs),'pairs',out.stat().st_size,'bytes',flush=True)
make('inline')
if '--inline' not in sys.argv:make('standalone')
