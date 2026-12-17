"""Connect the maintenance scene to the same four complete powerplants."""
from web_model import *

def extend():
    path=Path(os.environ.get('SHOP_DATA','build/workshop'))
    if not Path(str(path)+'.json').is_file() or os.getenv('WORKSHOP_STUDY','1')=='0':return
    study=json.loads(Path(str(path)+'.json').read_text())
    base=len(meshes);first=len(items)
    shared=scenes['42']['items']
    ids=[shared[i]for i in study.pop('inherited')]
    lookup={}
    for x in study.pop('items'):
        if 'shared'in x:
            x['mesh']=items[shared[x.pop('shared')]]['mesh']
        else:
            x['mesh']+=base
            lookup.setdefault(x['mesh'],x)
        node=x.pop('node')
        x['props']=dict(service=x.pop('system'),node=node)
        if study['nodes'][node].get('move'):x['props']['swing']=True
        ids.append(len(items))
        items.append(x)
    assert len(lookup)==study['meshes']
    assert len(ids)==len(set(ids))==study['placed']
    bundle(str(path)+'.glb',lookup,'shop')
    scenes['48']={**study.pop('scene'),'items':ids}
    catalogue['workshop']=dict(start=first,firstMesh=base,**study)
    print('Workshop',len(lookup),'meshes,',len(items)-first,'additional parts,',len(study['channels']),'independent channels',flush=True)
