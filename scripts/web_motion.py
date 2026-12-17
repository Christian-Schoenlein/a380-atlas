"""Add an optional independent stream to a completed parked WebGL export."""
from web_model import *
base=data/'parked.json'
if not base.exists():
    import shutil
    assert 'motion' not in json.loads((data/'manifest.json').read_text())
    shutil.copyfile(data/'manifest.json',base)
    shutil.copyfile(data/'stats.json',data/'parked_stats.json')
parked=json.loads(base.read_text())
assert len(parked['items'])==len(items)
routes.update({label:i for i,label in enumerate(parked['groups'])})
meshes.extend(parked['meshes'])
textures.extend(parked['textures'])
palette.extend(parked['finishes'])
pal_id.update({tuple(f):i for i,f in enumerate(palette)})
# Recover the original texture IDs from their exact source data.
for path in ('output/A380-841.glb','build/cuts.glb'):
    file=File(path)
    for tex in file.doc.get('textures',[]):
        image=file.bytes(file.doc['images'][tex['source']]['bufferView'])
        h=hashlib.sha256(image).hexdigest()+str(file.doc['samplers'][tex['sampler']]['wrapS'])
        tex_id.setdefault(h,len(tex_id))
assert len(tex_id)==len(textures)
extra=json.loads(Path('build/motion.json').read_text())
lookup={}
start=len(items)
offset=len(meshes)
survivors=[j for j in scenes['01']['items'] if j not in set(extra['exclude'])]
for info in extra['items']:
    if 'mesh' in info:
        info['mesh']+=offset
        item={k:info.pop(k) for k in ['path','mesh','name','matrix']}
        if 'base' in info and item['name']==items[info['base']]['name'] and 'props' in items[info['base']]:
            item['props']=items[info['base']]['props']
        lookup.setdefault(item['mesh'],item)
        info['index']=len(items)
        items.append(item)
        survivors.append(info['index'])
    else:
        info['index']=info['base']
        assert items[info['base']]['name']==info.pop('name')
extra['active']=survivors
extra['start']=start
extra['firstMesh']=offset
assert len(lookup)==extra['meshes']
assert len(set(survivors))==len(survivors)
catalogue['motion']=extra
bundle('build/rig.glb',lookup,'rig')
if Path('build/flight.json').exists() and os.getenv('FLIGHT','1')!='0':
    air=json.loads(Path('build/flight.json').read_text())
    first=len(items)
    off=len(meshes)
    links=[]
    records={}
    for part in air['items']:
        if 'original' in part:
            links.append(part['original'])
            continue
        if 'shared' in part:
            part['mesh']=part.pop('shared')
        else:
            part['mesh']+=off
            records.setdefault(part['mesh'],part)
        items.append(part)
        links.append(len(items)-1)
    assert len(set(links))==len(links)==air['counts']['placed']
    assert len(records)==air['meshes']
    for id,show in air['scenes'].items():
        show['items']=[links[i] for i in show['items']]
        scenes[id]=show
    catalogue['flight']=dict(start=first,firstMesh=off,triangles=air['triangles'],
        meshes=air['meshes'],counts=air['counts'],skies={'24':'cruise','25':'twilight'})
    bundle('build/flight.glb',records,'flight')
    print('Linked',len(links),'flight placements,',len(items)-first,'additional elements')
    from web_night import extend as night_register
    night_register()
from web_rotor import extend as rotor_register
rotor_register()
from web_travel import extend as travel_register
travel_register()
layout=Path(os.getenv('LAYOUT','build/separation.json'))
if layout.exists() and '42' in scenes:
    sections=json.loads(layout.read_text())
    assembly=sections.pop('scenes')['45']
    assert assembly['placed']==scenes['42']['placed']
    assert len(sections['membership'])==len(scenes['42']['items'])
    scenes['45']={**assembly,'items':scenes['42']['items']}
    catalogue['assembly']=sections
    print('Assembly',len(sections['groups']),'blocks from',len(scenes['45']['items']),'placements')
from web_turndown import extend as beds_register
beds_register()
from web_workshop import extend as workshop_register
workshop_register()
from web_airliner import extend as airframe_register
airframe_register()
from web_departure import extend as departure_register
departure_register()
write(json.loads((data/'parked_stats.json').read_text()))
print('Linked',len(extra['items']),'motion components.',len(survivors),'elements ready to place.')
