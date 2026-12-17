"""Use the complete native rig in the viewer, with no additional geometry.

The linked scene is a subset of the original motion controls, the opening
bodies in 48 and the full engines installed on 42. A single part id always
denotes one of these existing placements. All angles use their original datums.
"""
from web_model import *
import sys
sys.path.insert(0,str(ROOT/'src'))
from panel_limits import LIMITS

def extend():
    root=os.environ.get('RIG_DATA','build/installed')
    if 'workshop'not in catalogue or not Path(root+'-cues.json').exists():return
    study=json.loads(Path(root+'.json').read_text())
    cues=json.loads(Path(root+'-cues.json').read_text())
    drive=catalogue['motion']
    active={items[i]['name']:i for i in drive['active']}
    assert len(active)==len(drive['active'])==6098
    # Keep the original order so grouping and draw batching remain stable.
    keep=set(study['carry'])
    ids=[v for key,v in active.items()if key in keep]
    assert len(ids)==len(keep)
    archive=set(ids)
    drive['items']=[obj for obj in drive['items']if obj['index']in archive]
    engines={items[i]['name'].removeprefix('Running '):i for i in scenes['42']['items']}
    shop=catalogue['workshop']
    changes={k:items[k]['props']['node']for k in scenes['48']['items']if items[k].get('props',{}).get('service')}
    parts={shop['nodes'][v]['name']:k for k,v in changes.items()}
    row=[]
    for j,d in enumerate(study['nodes']):
        if 'mesh'not in d:continue
        label=d['name'].removeprefix('Rig • ')
        i=(engines if d['group']=='engines'else parts)[label]
        row.append((j,i))
        ids.append(i)
    assert len(ids)==len(set(ids))==len(keep)+study['added']
    assert len(row)==study['added']
    assert len(parts)==sum(1 for j,i in row if i in changes)
    spins=[i for i in ids if items[i].get('props',{}).get('shaft')in ('LP','IP','HP')]
    assert len(spins)==408
    drive['active']=ids
    drive['complete']=dict(shafts=spins,speed=cues['speed'],limits=LIMITS)
    drive['frames']=study['frames']
    drive['keys'].update({k:[0.,1.]for k in cues['extra']})
    for k in ('IP','HP'):
        drive['keys'][k+' speed']=[0.,2.]
        for j in range(1,5):drive['keys'][k+' '+str(j)]=[-1.,1.]
    for curve in drive['animation'].values():
        assert len(curve)==1320
        curve.extend([curve[-1]]*(study['frames']-len(curve)))
    drive['animation'].update(cues['extra'])
    for j,cam in enumerate(cues['lenses']):
        if j<29:
            assert cam['f']==drive['shots'][j]['frame']
            if j==0:
                drive['shots'][0].update(world=cam['eye'],lens=cam['lens'],sensor=cam['sensor'],
                                         dx=cam['sx'],dy=cam['sy'],focus=scenes['01']['cameras'][0]['focus'])
            continue
        drive['shots'].append(dict(frame=cam['f'],name=cam['name'],world=cam['eye'],lens=cam['lens'],
            ev=cam['ev'],focus=cam['focus'],sensor=cam['sensor'],dx=cam['sx'],dy=cam['sy']))
    assert len(drive['shots'])==39
    # A numerical test replays the identical rig in JS without using any of
    # these records to construct its animation curves.
    raw=np.load(root+'.npz')
    k=[j for j,i in row]
    sample=raw['world'][:,k].swapaxes(-1,-2)
    truth=np.column_stack([raw['checks'],raw['invisible'][:,k].astype(float),sample.reshape(len(sample),-1)])
    truth.astype('<f4').tofile(root+'-web.bin')
    Path(root+'-web.json').write_text(json.dumps([i for j,i in row]))
    print('Complete airframe',len(ids),'placements',len(spins),'rotor parts',
          len(drive['items']),'covered by original drives',len(drive['shots']),'camera positions')
