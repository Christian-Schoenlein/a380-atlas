"""Link the fitted gear to the existing cruise meshes and the chapter cameras."""
from web_model import *

def extend():
    draft=os.getenv('TRAVEL_DRAFT')=='1'
    prefix='build/trial-' if draft else 'build/'
    p=Path(prefix+'travel.json')
    if not p.is_file() or os.getenv('TRAVEL_STUDY','1')=='0' or 'flight' not in catalogue:return
    exp=json.loads(p.read_text())
    first=len(items);base=len(meshes)
    lookup={};placed=[]
    flight=scenes['24']['items']
    for rec in exp.pop('items'):
        if 'cruise' in rec:
            ref=flight[rec['cruise']]
            if 'matrix' not in rec:
                placed.append(ref)
                continue
            rec={**items[ref],'matrix':rec['matrix']}
        else:
            rec['mesh']+=base
            lookup.setdefault(rec['mesh'],rec)
        placed.append(len(items))
        items.append(rec)
    assert len(lookup)==exp['meshes']
    bundle(prefix+'travel.glb',lookup,'travel')
    chapters=exp.pop('scenes')
    for key,scene in chapters.items():
        scene['items']=[placed[i] for i in scene['items']]
        scenes[key]=scene
    catalogue['travel']=dict(start=first,firstMesh=base,scenes=list(chapters),**exp)
    catalogue['flight']['skies']['43']='cruise'
    print('Gear •',len(items)-first,'additional parts,',len(lookup),'meshes,',len(exp['tracks']),'tracks')
