"""Bundle the nighttime materials, aircraft additions and matching cameras."""
from web_model import *
def extend():
    path=Path('build/night.json')
    if not path.exists() or os.getenv('NIGHT','1')=='0':return
    night=json.loads(path.read_text())
    scene='27'
    lookup={}
    first=len(items);base=len(meshes)
    for record in night['extensions']:
        if 'shared' in record:record['mesh']=record.pop('shared')
        else:
            record['mesh']+=base
            lookup.setdefault(record['mesh'],record)
        items.append(record)
    assert len(lookup)==night['meshes']
    bundle('build/night.glb',lookup,'night')
    ids=scenes['24']['items']+list(range(first,len(items)))
    scenes[scene]=dict(title='Night flight',items=ids,cameras=night['cameras'])
    catalogue['flight']['skies'][scene]='night'
    # Relate the overridden Principled emissive shaders to material-table
    # indices shared across the original and the deformed wings.
    lamps={};directory={}
    for file in ('output/A380-841.glb','build/flight.glb','build/night.glb'):
        f=File(file)
        for material in f.materials:
            key=material['name']
            if key not in night['emissive'] and key!='Night • Reading lens':continue
            pid=pal_id[tuple(payload(-1,material))]
            lamps[pid]=night['emissive'].get(key,[0.,0.,0.])
            directory[key]=pid
    changes={}
    for name,pairs in night['overrides'].items():
        if name not in {items[i]['name'] for i in ids}:continue
        tweaks={directory[k]:v for k,v in pairs if k in directory and list(lamps[directory[k]])!=v}
        if tweaks:changes[name]=tweaks
    panels={}
    for name,src in (('moon-clock',Path('assets/night/moon-clock.png')),
                     ('north-atlantic',Path('assets/night/north-atlantic.png')),
                     ('asleep',None)):
        i=len(textures)
        panels[name]=i
        im=Image.open(src).convert('RGB') if src else Image.new('RGB',(4,4),(8,12,16))
        im.save(data/f'art-{i}.webp',method=4,quality=95,lossless=not src)
        textures.append(dict(name=name+'.webp',repeat=False))
    summit=[i for i,t in enumerate(textures) if t['name'].startswith('summit.png')]
    assert summit
    catalogue['night']=dict(start=first,firstMesh=base,lamps=lamps,overrides=changes,
        lens=directory['Night • Reading lens'],screens=night['screens'],maps=panels,summit=summit,
        triangles=night['triangles'],placed=night['placed'],meshes=night['meshes'])
    print('Night',len(night['screens']),'seat displays',len(lamps),'finishes',len(changes),'overrides',len(ids),'placements')
