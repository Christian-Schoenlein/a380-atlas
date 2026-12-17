"""From repo root: scripts/blender -P scripts/centrebox_test.py"""
import sys,os,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from studio import *
from mathutils.bvhtree import BVHTree
import centrebox,rig,section,belly,foils
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
paint()
t0=time.monotonic()
model=centrebox.build()
bpy.context.view_layer.update()
objects=list(model.all_objects)
assert len(objects)<120
assert sum(len(o.data.loop_triangles) for o in objects)<660000
assert all(o.type=='MESH' for o in objects)
assert sum(o.get('rod_count',0) for o in objects)==143
def points(o):
    v=np.empty(len(o.data.vertices)*3,np.float32)
    o.data.vertices.foreach_get('co',v)
    m=np.asarray(o.matrix_world)
    return v.reshape(-1,3)@m[:3,:3].T+m[:3,3]
@lru_cache(maxsize=130)
def tree(o):
    faces=np.empty(len(o.data.loop_triangles)*3,np.int32)
    o.data.loop_triangles.foreach_get('vertices',faces)
    return BVHTree.FromPolygons(points(o),faces.reshape(-1,3),all_triangles=True)
def bb(o):
    p=np.asarray([o.matrix_world@Vector(q) for q in o.bound_box])
    return np.array([p.min(0),p.max(0)])
for c in model.children:
    meshes={o.data for o in c.all_objects}
    v=np.vstack([points(o) for o in c.all_objects])
    print(c.name,len(meshes),'meshes',sum(len(m.loop_triangles) for m in meshes),'tris',v.min(0),v.max(0),flush=True)
    if c.name.startswith('Wing'):
        # Check both skins continuously using the loft, independent of the BVH.
        low=min((z-foils.wing(float(x),float(y),False),(x,y,z)) for x,y,z in v)
        high=min((foils.wing(float(x),float(y),True)-z,(x,y,z)) for x,y,z in v)
        print('Wing skin gaps',low,high)
        assert min(low[0],high[0])>0
    if c.name.startswith("Section 21"):
        assert v[:,0].min()>=23.95 and v[:,0].max()<=31.59
        assert np.abs(v[:,1]).max()<=2.49 and v[:,2].min()>=2.58 and v[:,2].max()<=4.975
        gap=min(z-section.surface(x,y,False) for x,y,z in v)
        print('Shell vertical gap',gap)
        assert gap>.18
    if c.name.startswith('Canoe'):
        for o in list(c.all_objects):
            vs=points(o)
            clear=min((z-belly.keel(float(x),float(y)),(x,y,z)) for x,y,z in vs)
            upper=min((section.surface(x,y,False)-z,(x,y,z)) for x,y,z in vs)
            if clear[0]<.095 or upper[0]<.04:print('CLEARANCE',o.name,clear,upper)
            assert clear[0]>=.095 and upper[0]>=.04,o.name
        assert v[:,0].min()>=20.6 and v[:,0].max()<=34.45
        print('Gaps',min(z-belly.keel(float(x),float(y)) for x,y,z in v),min(section.surface(x,y,False)-z for x,y,z in v))
print('Generated',len(objects),'objects',sum(len(m.loop_triangles) for m in {o.data for o in objects}),'unique tris',round(time.monotonic()-t0,2),'s',flush=True)
for o in objects:
    assert not o.data.validate(verbose=False),o.name
def fit():
    import skin,holds,machinery,wings,decks,airframe
    import auxiliary,equipment
    for mod in (airframe,skin,belly,wings,decks,holds,machinery,auxiliary,equipment):
        before=set(sc.objects)
        if mod==machinery:machinery.gear(collection('Landing gear'))
        else:mod.build()
        bpy.context.view_layer.update()
        others=[o for o in set(sc.objects)-before if o.type=='MESH']
        boxes={o:bb(o) for o in others+objects}
        count=hits=0
        for a in objects:
            lo,hi=boxes[a]
            for b in others:
                q,r=boxes[b]
                if (hi<q).any() or (r<lo).any():continue
                count+=1
                contact=tree(a).overlap(tree(b))
                if contact:
                    hits+=1
                    xx=points(a)[list(a.data.loop_triangles[contact[0][0]].vertices)]
                    print('HIT',a.name,b.name,len(contact),xx.mean(0),flush=True)
        print('BVH',mod.__name__,len(others),'meshes',count,'pairs',hits,'contacts',flush=True)
        assert not hits,mod.__name__
        for o in set(sc.objects)-before:o.hide_render=True
if os.getenv('FIT'):fit()
views={
    'cut':((32.4,-9.6,8.35),(27.78,0,3.8),49),
    'rib':((26.55,-4.1,4.18),(27.22,-.3,3.72),39),
    'rear':((34.75,-1.74,4.43),(30.59,0,3.64),30),
    'box':((33.82,-10.48,8.65),(27.77,0,3.86),47),
    'cru':((29.49,-6.29,-.39),(27.136,-1.45,2.174),41),
    'plant':((29.3,-7.2,-11.4),(27.4,0,2.09),32),
    'agu':((18.94,-8.32,2.6),(23.78,-5.435,4.31),42),
    'macro':((26.617,-3.86,5.226),(26.968,-1.699,3.951),40),
    'line':((31.69,-3.971,.666),(30.164,-1.442,2.106),37)
}
if os.getenv('VIEWS','cut,rib'):
    rig.configure(sc)
    sc.world=bpy.data.worlds.new('Test environment')
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.54,.66,.82,1);bg.inputs[1].default_value=.65
    col=collection('Review only')
    for i,(p,d,w,color) in enumerate([((24,-4,9),5,1350,(1,.89,.76)),((32,4,7),4,1050,(.72,.87,1)),((27,-6,3),5,520,(.83,.92,1)),((29,1,-2),5,920,(1,.92,.78))]):
        area(str(i),p,(27,0,3),d,w,col,color)
    for name in os.getenv('VIEWS','cut,rib').split(','):
        for c in model.children:
            for o in list(c.all_objects):
                key=o.users_collection[0].name
                show=c.name.startswith('Canoe' if name in ('cru','plant','line') else 'Wing' if name=='agu' else 'Section')
                if name in ('cut','rib','rear','macro'):
                    if 'Floor cradles' in key or 'End frame • Diagonal clips' in o.name:show=False
                    if name!='rear' and ('Port' in key or 'Upper' in key):show=False
                    if name=='rear' and 'LH' in o.name:show=False
                o.hide_render=not show

        cam=rig.camera(col,name,*views[name])
        rig.render(sc,cam,ROOT/'qa'/('centrebox_'+name+'.png'),width=int(os.getenv('WIDTH','1180')),samples=int(os.getenv('SAMPLES','9')))
