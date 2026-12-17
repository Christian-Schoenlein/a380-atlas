"""Append four Trent study chapters, with shared mesh blocks and shaft pivots."""
from web_model import *
def extend():
    path=Path('build/rotor.json')
    if not path.is_file() or os.getenv('ROTOR_STUDY','1')=='0':return
    engine=json.loads(path.read_text())
    first=len(items);base=len(meshes)
    lookup={}
    for item in engine.pop('items'):
        item['mesh']+=base
        items.append(item)
        lookup.setdefault(item['mesh'],item)
    assert len(lookup)==engine['meshes']
    bundle('build/rotor.glb',lookup,'rotor')
    add=engine.pop('scenes')
    for key,scene in add.items():
        assert key not in scenes
        scene['items']=[first+i for i in scene['items']]
        scenes[key]=scene
    catalogue['rotor']=dict(start=first,firstMesh=base,scenes=list(add),**engine)
    print('Trent •',len(items)-first,'placements',len(lookup),'meshes',engine['triangles'],'triangles')


    sectioned=Path('build/anatomy.json')
    if not sectioned.is_file() or os.getenv('SECTION','1')=='0':return
    exp=json.loads(sectioned.read_text())
    first=len(items);addbase=len(meshes)
    lookup={};placed=[]
    for position in exp.pop('items'):
        if 'base' in position:
            placed.append(position['base'])
            continue
        if 'study' in position:
            position['mesh']=base+position.pop('study')
        else:
            position['mesh']+=addbase
            lookup.setdefault(position['mesh'],position)
        placed.append(len(items))
        items.append(position)
    assert len(lookup)==exp['meshes']
    bundle('build/anatomy.glb',lookup,'anatomy')
    for key,scene in exp.pop('scenes').items():
        scene['items']=[placed[i] for i in scene['items']]
        scenes[key]=scene
    # The studio and airport cameras both observe the parked airframe.
    # Preserve the static reference set for comparison with the modular GLB.
    reference=scenes['01']['items']
    assert set(reference)==set(scenes['02']['items'])
    for num in ('01','02'):
        scenes[num]['items']=scenes['42']['items']
        scenes[num]['placed']=scenes['42']['placed']
    catalogue['anatomy']=dict(start=first,firstMesh=addbase,reference=reference,**exp)
    catalogue['rotor']['spinning'].append('42')
    print('Anatomy',len(placed),'placements',len(lookup),'meshes',exp['triangles'],'triangles')
