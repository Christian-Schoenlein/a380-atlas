"""Link the elastic wings to the full-size aircraft already in the viewer.

Only new surface topology consumes a second geometry stream. The rail
samples are common to every piece of a rotor or the corresponding fixed
case. The extending legs keep the reusable high-rate gear tracks.
"""
from web_model import *
from shop_tracks import channels
import base64

def extend():
    root=os.environ.get('FLY_DATA','build/flight50')
    if 'travel' not in catalogue or not Path(root+'.json').is_file():return
    study=json.loads(Path(root+'.json').read_text())
    raw=np.load(root+'.npz')
    tracks=raw['tracks']
    air={items[i]['name']:i for i in scenes['43']['items']}
    power={items[i]['name'].removeprefix('Running '):i for i in scenes['42']['items']}
    bodies=study['items']
    start=len(items);base=len(meshes)
    lookup={};placed=[];native=[]
    drives={};poses={};frames=study['frames']
    channelsByRoot={}
    def rail(j):
        if j in poses:return poses[j]
        p=bodies[j];id=p['parent']
        track=tracks[:,p['animated']] if 'animated'in p else np.array(p['local']).reshape(4,4).T
        if id>=0:track=rail(id)@track
        poses[j]=track
        return track
    for j,d in enumerate(bodies):
        if 'mesh'not in d:continue
        branch=d['group']
        if branch=='flight':
            rec=dict(name=d['name'],path=d['path'],mesh=d['mesh']+base,matrix=d['local'])
            rec['props']=dict(d.get('props',{}),departure=True)
            if 'shapes'in d:rec['props']['shapes']=d['shapes']
            if 'show'in d:rec['props']['gate']=d['show']
            lookup.setdefault(rec['mesh'],rec)
            i=len(items);items.append(rec)
        elif branch=='engine':
            i=power[d['source']]
            key=d['parent'];assert key>=0
            if key not in channelsByRoot:
                channelsByRoot[key]=channels(rail(key)).round(9).ravel().tolist()
            drives[i]=[list(channelsByRoot).index(key),d['local']]
        else:
            assert branch in ('gear','aircraft'),d
            opts=(d['name'],d['source'],'Travel • '+d['source'])
            keys=[v for v in opts if v in air]
            assert keys,opts
            i=air[keys[0]]
            if branch=='aircraft':
                matrix=items[i].get('matrix',np.eye(4).ravel())
                assert np.abs(np.asarray(matrix)-d['local']).max()<.00002,(d['name'],items[i]['name'])
        placed.append(i);native.append(j)
    assert len(lookup)==study['meshes'],(len(lookup),study['meshes'])
    assert len(placed)==len(set(placed))==len(native)
    assert len(drives)==950 and len(channelsByRoot)==16
    assert sum('seat_id'in items[i].get('props',{})for i in placed)==509
    assert sum('travel'in items[i].get('props',{})for i in placed)==329
    # Export an independent test fixture with the original Blender poses.
    samples=raw['truth'][:,native].transpose(0,1,3,2)
    visible=~raw['invisible'][:,native]
    checks=raw['checks']
    arrays=np.column_stack([checks,visible,samples.reshape(len(checks),-1)])
    arrays.astype('<f4').tofile(root+'-web.bin')
    weights=raw['weights'].astype('<f4')
    weights.tofile(root+'-web-weights.bin')
    packed=base64.b64encode(weights.tobytes()).decode()
    bundle(root+'-flex.glb',lookup,'departure')
    catalogue['flight']['skies']['50']='cruise'
    catalogue['departure']=dict(start=start,firstMesh=base,meshes=study['meshes'],triangles=study['triangles'],
        frames=frames,fps=study['fps'],rails=list(channelsByRoot.values()),drives=drives,controls=study['commands'],
        values=packed,width=weights.shape[1],visible=study['visible'])
    scenes['50']=dict(title='Departure',cameras=study['cameras'],items=placed,placed=sum(bodies[j]['triangles']for j in native))
    print('Flight',len(placed),'parts,',len(lookup),'meshes,',len(drives),'engine components,',weights.shape,'deformation samples')
