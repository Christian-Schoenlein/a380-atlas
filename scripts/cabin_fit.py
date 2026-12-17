"""Fittings at rest and in travel. Query the actual triangles in the rig.

Focus on upholstery, work surfaces and the surrounding trim. Designed contacts
include latch pins, hinge knuckles, slider guides and open roller-blind rails.
"""
from pathlib import Path
src=Path(__file__).resolve().parent
exec((src/'clearance.py').read_text().split("wc=items(")[0])
import itertools,collections,math
from mathutils import Vector
s.frame_set(1)
ctrl=s.objects['A380   |   Controls']
ctrl['Play example']=0.
seats={o['seat_id']:o for o in s.objects if 'seat_id' in o}
assert len(seats)==509
lids=[o for o in s.objects if 'pose_delta' in o]
shades=[o for o in s.objects if 'Window count' in o]
assert len(lids)==182 and sum(o['Window count'] for o in shades)==202
tray=[o for o in s.objects if o.name.startswith('Seatback tray • ')]
cover=[o for o in s.objects if o.name.startswith('Table well cover • ')]
leaves=[o for o in s.objects if o.name.startswith(('Outer leaf • ','Inner leaf • '))]
assert len(cover)==52 and len(leaves)==104 and len(tray)>300
bags=[o for o in s.objects if 'Carry-ons • Row' in o.name]
assert len(bags)==1
ceiling=[ob for ob in s.objects if 'Ceiling &' in ob.name or 'Ceiling mouldings' in ob.name]
print('Cabin travel',len(lids),'bins,',len(shades),'roller banks,',len(tray),'Economy,',len(cover),'Premium',flush=True)
series=int(os.getenv('SERIES','16'))
contacts=collections.defaultdict(list)
visits=collections.Counter()
focus={'50A','50C','52D','52E','52F','52G','54A','54C','57K','57H','60K','63J','70A','70B','70C','78F','78G','90A','90B','93K','93J','96A','98E','98D','98G'}
short=[o for o in leaves+cover+tray if o['Cabin station'] in focus]
stationary={o.name:tree(o) for o in seats.values() if o.name in focus}
def overlap(key,a,b,frame):
    visits[key]+=1
    if not contains(a,b,.001):return
    visits[key+' close']+=1
    u,xyz,tri=stationary.get(a.name) or tree(a)
    v,xyz2,tri2=stationary.get(b.name) or tree(b)
    hit=u.overlap(v)
    if hit:
        pair=(key,a.name,b.name)
        if os.getenv('DEBUG') and (a.name.split(' • ')[-1] in ('52E','54C','54A','54G','50A') or '01.02' in a.name or b in bags):
            def material(ob,j):
                me=ob.data
                return me.materials[me.polygons[me.loop_triangles[j].polygon_index].material_index].name
            which=collections.Counter((material(a,j),material(b,k)) for j,k in hit)
            print('PAIR',*pair,frame,len(hit),list(which.items())[:5])
        ids=np.asarray(hit,np.int32)
        aa=xyz[tri[ids[:,0]]];bb=xyz2[tri2[ids[:,1]]]
        l=np.maximum(aa.min((0,1)),bb.min((0,1)))
        h=np.minimum(aa.max((0,1)),bb.max((0,1)))
        contacts[pair].append((frame,len(hit),l,h))
for frame in range(series+1):
    f=frame/series
    for k in ('Main bins','Upper bins','Main shades','Upper shades','Economy trays','Premium trays'):
        ctrl[k]=f*(float(os.getenv('MAX_LID','1.')) if k.endswith('bins') else 1.)
    ctrl.update_tag();bpy.context.view_layer.update()
    tree.cache_clear();bounds.clear()
    check=leaves+cover+tray if frame in (0,series) else short
    for obj in check:
        key=obj['Cabin station']
        sid=seats[key]
        for adj in seats.values():
            if abs(adj.location.x-sid.location.x)>1.05 or abs(adj.location.y-sid.location.y)>.68 or abs(adj.location.z-sid.location.z)>1:continue
            if sid==adj and obj in tray:continue
            overlap('local' if adj==sid else 'seat',obj,adj,frame)
        if frame==series and obj not in cover:
            a=obj.matrix_world.to_3x3()
            n=Vector((.0,1.,.0)) if obj in leaves else Vector((1.,0.,-.165))
            assert abs((a@n).normalized().z)>.99999,(obj.name,a@n)
    for left,right in itertools.combinations(check,2):
        if left['Cabin station']==right['Cabin station'] and left in leaves and right in leaves:continue
        if abs(left.matrix_world.translation.x-right.matrix_world.translation.x)>.95:continue
        overlap('table',left,right,frame)
    for o in lids:
        if frame%2==0:
            for slab in ceiling+bags:overlap('ceiling',o,slab,frame)
        for t in lids:
            if o.name<t.name and abs(o.location.x-t.location.x)<1.9 and abs(o.location.y-t.location.y)<1.95:
                overlap('lid',o,t,frame)
    for ob in shades:
        assert abs(sum(k.value*(n+1)*.25 for n,k in enumerate(ob.data.shape_keys.key_blocks[1:]))-f)<.00001
    print('Step',frame,'of',series,'contacts',len(contacts),flush=True)
for k,vs in list(contacts.items())[:500]:
    peak=max(vs,key=lambda t:t[1])
    print(*k,'steps',min(x[0] for x in vs),'to',max(x[0] for x in vs),'worst',peak[0],peak[1],np.round(peak[2],4),np.round(peak[3],4))
print('PAIR TESTS',dict(visits))
print('CONTACTS',dict(collections.Counter(k[0] for k in contacts)),flush=True)
if os.getenv('STRICT')=='1':assert not contacts
s.frame_set(1)

