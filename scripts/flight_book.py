"""Batch photography for cruise, NIGHT, ROTOR, ANATOMY, GEAR, ASSEMBLY, BEDS, SHOP and FLY."""
import json,os,subprocess
from pathlib import Path
from PIL import Image,ImageStat
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
os.chdir(root)
model=Path('output/In flight.blend')
scenes=json.loads(Path('build/flight.json').read_text())['scenes']
prints=['25-01','24-01','24-08','25-09','24-07','25-04','26-04','26-05','24-14','25-21','24-22','25-23']
night=os.getenv('NIGHT')=='1'
if night:
    model=Path('output/Night flight.blend')
    scenes={'27':dict(cameras=json.loads(Path('build/night.json').read_text())['cameras'])}
    prints=['27-01','27-02','27-08','27-13','27-16','27-20','27-22']
rotor=os.getenv('ROTOR')=='1'
if rotor:
    assert not night
    model=Path('output/Trent 970.blend')
    scenes=json.loads(Path('build/rotor.json').read_text())['scenes']
    prints=['37-01','37-03','37-05','38-01','38-08','39-01','40-01']
anatomy=os.getenv('ANATOMY')=='1'
if anatomy:
    assert not (night or rotor)
    model=Path('output/A380 Atlas.blend')
    scenes=json.loads(Path('build/anatomy.json').read_text())['scenes']
    prints=['41-01','41-03','41-05','41-08','42-03','42-04']
gear=os.getenv('GEAR')=='1'
if gear:
    assert not (night or rotor or anatomy)
    model=Path('output/Landing gear.blend')
    scenes=json.loads(Path('build/travel.json').read_text())['scenes']
    prints=['43-01','43-03','43-05','43-06','43-07','44-01','44-07','44-08']
assembly=os.getenv('ASSEMBLY')=='1'
if assembly:
    assert not (night or rotor or anatomy or gear)
    model=Path(os.getenv('ASSEMBLY_FILE','output/A380 Atlas.blend'))
    scenes=json.loads(Path(os.getenv('LAYOUT','build/separation.json')).read_text())['scenes']
    prints=['45-01','45-04','45-09','45-13','45-16']
beds=os.getenv('BEDS')=='1'
if beds:
    assert not (night or rotor or anatomy or gear or assembly)
    model=Path(os.getenv('SLEEP_FILE','output/A380-Complete.blend'))
    scenes=json.loads(Path('build/turndown.json').read_text())['scenes']
    prints=['46-01','46-02','46-08','46-11','46-14','47-01','47-06','47-09','47-14']
shop=os.getenv('SHOP')=='1'
if shop:
    assert not (night or rotor or anatomy or gear or assembly or beds)
    model=Path(os.getenv('SERVICE_FILE','output/A380.blend'))
    scenes={'48':json.loads(Path(os.getenv('SHOP_DATA','build/workshop')+'.json').read_text())['scene']}
    featured={'Open airframe','Weather array','Trent 970 access','Accessory gearbox','Body gear bay','PW980','Under the tail','Main bays'}
    prints=['48-'+str(c['frame']).zfill(2)for c in scenes['48']['cameras'] if c['name'] in featured]
    assert len(prints)>=4
flying=os.getenv('FLY')=='1'
if flying:
    assert not (night or rotor or anatomy or gear or assembly or beds or shop)
    model=Path(os.getenv('DEPARTURE_FILE','output/A380.blend'))
    study=json.loads(Path(os.getenv('FLY_DATA','build/flight50')+'.json').read_text())
    scenes={'50':{'cameras':study['cameras']}}
    prints=['50-01','50-03','50-05','50-07','50-09','50-13','50-14']
gallery=Path('output/Gallery')
hd=Path('output/4K')
stills=Path('build/plates')
for out in [gallery,hd,stills]:out.mkdir(exist_ok=True,parents=True)
frames={f'{sec}-{v["frame"]:02d}':v['name'] for sec,scene in scenes.items() for v in scene['cameras']}
assert set(prints)<=set(frames)
def file(key):
    return (hd if key in prints else stills)/(key[:2]+' '+frames[key]+'.png')
def photo(key):
    return gallery/(key+'  '+frames[key]+'.jpg')
def publish(key):
    pic=file(key)
    dest=photo(key)
    with Image.open(pic) as f:
        assert f.size==((3840,2208) if key in prints else (1920,1104)),key
        if not dest.is_file() or dest.stat().st_mtime<pic.stat().st_mtime:
            im=f.convert('RGB')
            im.thumbnail((1920,1104),Image.Resampling.LANCZOS)
            assert max(ImageStat.Stat(im.resize((148,85))).stddev)>2.,key
            tmp=dest.with_suffix('.partial')
            im.save(tmp,format='JPEG',quality=95,subsampling=0,optimize=True,progressive=True)
            tmp.replace(dest)
    with Image.open(dest) as f:
        assert f.size==(1920,1104)
        f.verify()
def run(batch,printing):
    tags=defaultdict(list)
    for k in batch:
        scene=k[:2]
        n=int(k[-2:])
        if rotor or anatomy or gear or assembly or beds or shop or flying:
            tags[scene].append(str(scenes[scene]['cameras'][n-1]['native']))
        else:tags[f'{int(scene)-23:02d}'].append(str(n))
    picks=';'.join(i+'/'+','.join(frames) for i,frames in tags.items())
    print('Flight batch',batch if night else picks,flush=True)
    env=dict(os.environ,PICKS=picks,DEST='output/4K' if printing else 'build/plates',
      LIBRARY='1',WIDTH='3840' if printing else '1920',RESUME='1',
      SAMPLES='64' if printing else '32',NOISE='.012' if printing else '.017')
    if rotor or anatomy or gear or assembly or beds or shop or flying:env.update(OFFSET='0',SAMPLES='66' if printing else '32')
    if night:env.update(FRAMES=','.join(str(int(k[-2:])) for k in batch),SAMPLES='76' if printing else '36')
    subprocess.run(['scripts/blender',str(model),'-P','scripts/night_check.py' if night else 'scripts/flight_render.py'],check=True,env=env)
    for key in batch:publish(key)
    print('Published',batch,flush=True)
mode=os.getenv('MODE','both')
for isprint in (True,False):
    if mode not in ('both','print' if isprint else 'gallery'):continue
    group=2 if isprint else 10
    batch=[]
    for key in (prints if isprint else [k for k in frames if k not in prints]):
        if file(key).is_file():publish(key)
        else:batch.append(key)
        if len(batch)==group:
            run(batch,isprint)
            batch=[]
    if batch:run(batch,isprint)
if mode in ('both','verify'):
    for key in frames:publish(key)
    print(len(frames),'photographs accounted for including',len(prints),'at 4K')
