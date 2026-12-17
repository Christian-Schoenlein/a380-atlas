"""Assess stowed envelopes against the actual airplane and its fairing."""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
sys.path.insert(0,str(src.parent/'src'))
from belly import keel
from collections import Counter
import os,json
assert s.name=='01   Cruise'
obs=[o for o in s.objects if o.type=='MESH']
main=[o for o in obs if o.name.startswith(('WU–','BU–'))]
body=[o for o in obs if o not in main]
tyres=[o for o in main if 'Tyre station' in o]
front=[o for o in obs if o.name.startswith('NU • ') and 'Radial tyre' in o.name]
assert len(tyres)==20 and len(front)==2,(len(tyres),len(front))
assert all('Tyre • loaded' not in o.name and 'Parked gear doors' not in o.name for o in obs)
assert len([o for o in obs if 'seat_id' in o])==509
assert all(i.packed_file for i in bpy.data.images if i.users and i.source=='FILE')
print('Cruise',len(obs),'meshes',len(set(o.data for o in obs)),'unique meshes',sum(len(o.data.loop_triangles) for o in obs),'triangles')
print('New main gear',len(main),'objects',sum(len(o.data.loop_triangles) for o in main),'triangles',flush=True)
distribution=Counter()
for o in obs:
    if o.library or o.data.library:continue
    vs=np.array([tuple(o.matrix_world@Vector(p)) for p in o.bound_box])
    if not np.isfinite(vs).all():print('Nonfinite',o.name)
    if os.getenv('FLIGHT_VALIDATE','1')=='1':
        me=o.data.copy()
        if me.validate(verbose=False):print('Validation failed',o.name)
        bpy.data.meshes.remove(me)
    if o.name.startswith(('WU–','BU–')):
        m=o.data
        areas=np.empty(len(m.polygons),np.float32)
        m.polygons.foreach_get('area',areas)
        if areas.min()<=1.e-14:print('Zero area',o.name,(areas<=1.e-14).sum())
for k in ('WU–','BU–'):
    subset=[o for o in tyres if o.name.startswith(k)]
    xyz=np.concatenate([tree(o)[1] for o in subset],axis=0)
    print(k,'tyre limits',xyz.min(axis=0),xyz.max(axis=0))
    keep=xyz[xyz[:,1]>0][::8]
    d=min(z-keel(round(float(x),3),round(float(y),3)) for x,y,z in keep)
    print('Estimated minimum height above the keel',round(float(d),4),flush=True)
    assert d>.1
gear=[o for o in main if ' • ' in o.name and not any(k in o.name for k in ('Tyre •','Split rim','legends','Carbon discs','Axle beam'))]
test('tire surfaces',tyres,body+gear)
test('mechanisms',[o for o in gear if 'Door •' not in o.name and 'Pocket •' not in o.name],body)
test('rims and bogies',[o for o in main if o not in gear and o not in tyres],body)
test('pockets',[o for o in gear if 'Pocket •' in o.name],body)
test('nose wheels',front,[o for o in obs if not o.name.startswith('NU • ')])
test('doors',tyres,[o for o in gear if 'Door •' in o.name])
print('All instrumented gear interfaces checked',flush=True)
