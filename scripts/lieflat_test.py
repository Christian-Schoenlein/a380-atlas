"""Companion-only audit, run with scripts/blender -P scripts/lieflat_test.py.

LF_SOURCE=isolated / linked / full. LF_SHOTS=F:0,F:.45,F:1,C:0,C:.45,C:1
All renders are written to qa/lieflat*. Never writes the aircraft.
"""
import bpy,sys,os,re,json,collections,math
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
os.chdir(root)
import seats,lieflat,rig,studio
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
settings=os.getenv('LF_SOURCE','linked')
source={}
if settings=='isolated':
    source=seats.build()
    bpy.context.view_layer.update()
    wall=studio.collection('Forward screens')
    seats.business_headwalls(wall,7.90)
    source.update({o.name:o for o in wall.objects})
    for n,o in source.items():
        if lieflat.replace(n):
            o.name='Base '+n
            for c in list(o.users_collection):c.objects.unlink(o)
else:
    cat=json.loads(Path('build/catalogue.json').read_text())
    names={cat['items'][i]['path'][0] for i in cat['scenes']['01']['items']}
    if settings=='linked':names={'Seats • Upper','Cabin • Partitions and crew stations'}
    else:names.update(['Studio • Sun & sky','Studio • Apron','Main • Cabin lighting','Upper • Cabin lighting'])
    with bpy.data.libraries.load(str(root/'output/A380-841.blend'),link=True) as (available,linked):
        linked.collections=sorted(names)
        linked.worlds=['Studio • High cloud']
    s.world=linked.worlds[0]
    for c in linked.collections:s.collection.children.link(c)
    bpy.context.view_layer.update()
    source={o.name:o for c in linked.collections for o in c.all_objects}
    col=studio.collection('Unaltered aircraft')
    for c in linked.collections:
        if c.name=='Seats • Upper':
            for o in c.objects:
                if not lieflat.replace(o.name):col.objects.link(o)
            s.collection.children.unlink(c)
bpy.context.view_layer.update()
master=bpy.data.objects.new('Test',None)
demo=bpy.data.objects.new('Demonstration',None)
for o in (master,demo):s.collection.objects.link(o)
params={}
keys=[]
code=Path('scripts/controls.py').read_text()
exec(code[code.index('def prop('):code.index("prop('Passenger doors'")])
exec(code[code.index('def clip('):code.index('def visibility(')])
lieflat.install(prop)
master['Play example']=0.
parent=studio.collection('Beds')
lieflat.build(source,parent,drive)
bpy.context.view_layer.update()
parts={n:[o for o in parent.all_objects if o.get('Cabin station')==n and o.type=='MESH'] for n in lieflat.layout()}
shell={o['seat_id']:o for o in parent.all_objects if 'seat_id' in o}
assert len(shell)==86
assert sum(o['travel_class']=='First' for o in shell.values())==8
assert all(o.name==o['Source object']==n for n,o in shell.items())
drivers=[fc for o in [*parent.all_objects,*bpy.data.shape_keys] if o.animation_data for fc in o.animation_data.drivers]
# Match the portable motion sampler: hidden cloth still needs a fresh matrix.
for fc in drivers:
    if fc.data_path=='hide_viewport':
        fc.mute=True
        fc.id_data.hide_viewport=False
def setval(value,b=None):
    master[lieflat.FIRST]=float(value)
    master[lieflat.BUSINESS]=float(value if b is None else b)
    master.update_tag()
    bpy.context.view_layer.update()
    for d in drivers:assert d.is_valid and d.driver.is_valid and d.driver.is_simple_expression,(d.id_data.name,d.driver.expression)
def points(o,inv=None):
    v=np.empty((len(o.data.vertices),3),np.float32)
    o.data.vertices.foreach_get('co',v.ravel())
    if o.data.shape_keys:
        for key in o.data.shape_keys.key_blocks[1:]:
            alt=np.empty_like(v)
            key.data.foreach_get('co',alt.ravel())
            v+=(alt-v)*key.value
    a=np.asarray(o.matrix_world if inv is None else inv@o.matrix_world,dtype=np.float64)
    return v@a[:3,:3].T+a[:3,3]
def seq(o):
    return tuple((o.name.split(' • ')[0],o.hide_render,*np.asarray(o.matrix_world).round(6).ravel()))
setval(0)
before={o:seq(o) for sub in parts.values() for o in sub}
setval(1,0)
for o,p in before.items():assert (p==seq(o))==(o['Cabin control']==lieflat.BUSINESS),o.name
setval(0,1)
for o,p in before.items():assert (p==seq(o))==(o['Cabin control']==lieflat.FIRST),o.name
setval(0)
peak=0
patterns={}
for n,(k,e,v) in lieflat.layout().items():
    if (k,e,v) not in patterns:
        g=lieflat.Sections()
        (seats.first if k=='F' else seats.business)(g,e,v)
        ids=collections.defaultdict(list)
        for (a,key),(b,_) in zip(g.cuts,g.cuts[1:]+[(len(g.v),None)]):ids[key].extend(range(a,b))
        patterns[k,e,v]=ids
    ids=patterns[k,e,v]
    original=source[n]
    m=original.matrix_world.inverted()
    xyz=points(original,m)
    assert sum(len(o.data.polygons) for o in [shell[n],*parts[n]] if not o.hide_render)==len(original.data.polygons)
    for key,idx in ids.items():
        o=shell[n] if key=='Shell' else next(p for p in parts[n] if p.name==key+' • '+n)
        err=np.abs(points(o,m)-xyz[idx]).max()
        assert err<1e-5,(n,key,err)
        peak=max(peak,err)
print('Verified all 86 upright meshes, max deviation',peak,'m.',len(drivers),'native curves. Independent controls.',flush=True)
frozen={}
def tree(o):
    if o in frozen:return frozen[o]
    v=points(o)
    loop=np.empty((len(o.data.loop_triangles),3),np.int32)
    o.data.loop_triangles.foreach_get('vertices',loop.ravel())
    info=(BVHTree.FromPolygons(v.tolist(),loop.tolist(),all_triangles=True),v,loop,v.min(axis=0),v.max(axis=0))
    frozen[o]=info
    return info
pairs=collections.defaultdict(list)
tests=collections.Counter()
def overlap(tag,o,p,t):
    a=tree(o)
    b=tree(p)
    tests[tag]+=1
    if np.any(a[4]<b[3]) or np.any(b[4]<a[3]):return
    hits=a[0].overlap(b[0])
    if not hits:return
    ij=np.array(hits)
    va=a[1][a[2][ij[:,0]]]
    vb=b[1][b[2][ij[:,1]]]
    lo=np.maximum(va.min((0,1)),vb.min((0,1)))-np.array(shell[o['Cabin station']].location)
    hi=np.minimum(va.max((0,1)),vb.max((0,1)))-np.array(shell[o['Cabin station']].location)
    pairs[(tag,o.name,p.name)].append((t,len(hits),lo,hi))
series=int(os.getenv('LF_STEPS','8'))
for i in range(series+1):
    t=i/series
    setval(t)
    for sub in parts.values():
        for o in sub:frozen.pop(o,None)
    if i==series:
        for n in shell:
            for name in ('Backrest','Calf rest'):
                o=next(p for p in parts[n] if p.name==name+' • '+n)
                assert abs((o.matrix_world.to_3x3()@Vector((1,0,0))).normalized().z)>.99999
    if os.getenv('LF_COLLIDE','1')=='0':continue
    focus=set('1A 1D 1G 1K 2A 2D 2G 2K 10A 10C 10D 10G 10H 10K 11A 11C 11D 11G 11H 11K 21A 21C 21D 21G 21H 21K 22A 22C 22D 22G 22H 22K'.split())
    if os.getenv('LF_ALL','0')=='1':focus=set(shell)
    for n in sorted(focus):
        a=shell[n]
        adjacent=[m for m,b in shell.items() if m!=n and abs(a.location.x-b.location.x)<2.13 and abs(a.location.y-b.location.y)<1.1]
        for o in parts[n]:
            if o.hide_render:continue
            for m in adjacent:
                overlap('other shell',o,shell[m],i)
                if m>n:
                    for p in parts[m]:
                        if not p.hide_render:overlap('other moving',o,p,i)
            target=source.get('Upper • Forward screen '+n)
            if target:overlap('screen',o,target,i)
            if n in ('1A','11A','11C','11D','21A','10C','21C','1D'):
                overlap('own shell',o,a,i)
                for p in parts[n]:
                    if not p.hide_render and o.name<p.name:overlap('internals',o,p,i)
print('Contacts',dict(collections.Counter(k[0] for k in pairs)),'tests',dict(tests),flush=True)
for k,vs in sorted(pairs.items()):
    worst=max(vs,key=lambda t:t[1])
    print(*k,'range',vs[0][0],vs[-1][0],'peak',worst[0],worst[1],np.round(worst[2],3),np.round(worst[3],3))
if os.getenv('LF_STRICT')=='1':assert not any(k[0] in ('other shell','other moving','screen') for k in pairs)
print('Lie-flat verification passed',flush=True)
shots={
'C21':((42.544,-1.157,9.546),(43.005,-1.868,8.411),18.6),
'C10':((24.502,-1.034,9.586),(25.055,-1.861,8.5),19.6),
'Fd':((12.796,-1.685,9.522),(13.588,-2.131,8.558),19.6),
'Fe':((13.107,-1.769,9.576),(13.601,-2.097,8.551),18.6),
'Ff':((12.737,-1.022,9.504),(13.568,-2.085,8.647),21.1),
'Cd':((25.916,-1.249,9.550),(26.601,-1.923,8.565),18.3),
'Ce':((26.012,-1.197,9.570),(26.462,-1.896,8.512),18.5),
'F':((12.865,-1.167,9.441),(13.764,-2.059,8.666),23.5),
'Fb':((12.923,-1.001,9.538),(13.549,-2.120,8.468),21.5),
'Fc':((15.256,-1.245,9.592),(15.806,-.420,8.585),19),
'C':((25.905,-.998,9.386),(26.646,-1.924,8.632),21),
'Cb':((26.165,-1.034,9.615),(26.524,-1.946,8.478),20.5),
'Cc':((25.668,-.829,9.515),(26.014,-.033,8.514),20),
}
if os.getenv('LF_SHOTS'):
    rig.configure(s,int(os.getenv('LF_SAMPLES','5')))
    s.view_settings.exposure=1.74
    s.render.resolution_x=int(os.getenv('LF_WIDTH','800'))
    s.render.resolution_y=round(s.render.resolution_x*.575)
    for item in os.getenv('LF_SHOTS').split(','):
        name,t=item.split(':')
        setval(float(t))
        s.camera=rig.camera(parent,'Detail '+name,*shots[name])
        s.render.filepath=str(root/'qa'/('lieflat-'+name+'-'+t+'.png'))
        bpy.ops.render.render(write_still=True)
