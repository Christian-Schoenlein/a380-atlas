"""Append overnight geometry after the active mechanical studies."""
from web_model import *

def extend():
    path=Path('build/turndown.json')
    if not path.exists() or os.getenv('BEDS_STUDY','1')=='0':return
    study=json.loads(path.read_text())
    first=len(items);base=len(meshes)
    lookup={}
    for o in study.pop('items'):
        o['mesh']+=base
        lookup.setdefault(o['mesh'],o)
        items.append(o)
        if 'props' in o:
            # FCRC already uses the property "berth" for two crew bunks.
            o['props']['restFor']=o['props'].pop('berth')
            catalogue['night']['screens'][o['name']]='asleep'
    assert len(lookup)==study['meshes']
    bundle('build/turndown.glb',lookup,'beds')
    add=list(range(first,len(items)))
    codes=set(study['eyes'])
    for eye in study['eyes'].values():eye['index']+=first
    def kept(o):
        name=o['name']
        if name in study['fixtures'] or o.get('props',{}).get('seat_id') in codes:return False
        return not (name.startswith('Locator • ') and name.split(' • ')[1] in codes or name.startswith('Upper • Forward screen'))
    def furnished(seq):
        ids=[i for i in seq if kept(items[i])]
        assert len(seq)-len(ids)==186,(len(seq),len(ids))
        return ids+add
    study['flight']=furnished(scenes['24']['items'])
    for key,ch in study.pop('scenes').items():
        ch['items']=furnished(scenes['01' if key=='46' else '27']['items'])
        scenes[key]=ch
    catalogue['flight']['skies']['47']='night'
    catalogue['beds']=dict(start=first,firstMesh=base,**study)
    print('Sleeping cabin',len(codes),'beds plus',len(study['fixtures']),'revised monuments',flush=True)
