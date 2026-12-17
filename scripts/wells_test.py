"""Run from root with scripts/blender -P scripts/wells_test.py."""
from pathlib import Path
import sys,os,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from studio import *
from mathutils.bvhtree import BVHTree
import wells,rig,belly,foils,machinery
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
paint()
before=time.monotonic()
model=wells.build()
bpy.context.view_layer.update()
objects=list(model.all_objects)
assert all(not o.data.validate(verbose=False) for o in objects)
print('Wells build',len(objects),sum(len(o.data.loop_triangles) for o in objects),'tris',round(time.monotonic()-before,3),flush=True)

@lru_cache(maxsize=125)
def geometry(o):
    me=o.data
    v=np.empty(3*len(me.vertices),np.float32)
    f=np.empty(3*len(me.loop_triangles),np.int32)
    me.vertices.foreach_get('co',v)
    me.loop_triangles.foreach_get('vertices',f)
    m=np.asarray(o.matrix_world)
    vert=v.reshape(-1,3)@m[:3,:3].T+m[:3,3]
    face=f.reshape(-1,3)
    return BVHTree.FromPolygons(vert,face,all_triangles=True),vert,face

@lru_cache(maxsize=None)
def box(o):
    pts=np.array([o.matrix_world@Vector(v) for v in o.bound_box])
    return pts.min(0),pts.max(0)

def fit(name,others):
    contacts=pairs=0
    for a in objects:
        lo,hi=box(a)
        for b in others:
            if b.type!='MESH':continue
            u,v=box(b)
            if np.any(u>hi) or np.any(v<lo):continue
            pairs+=1
            g,verts,faces=geometry(a);h,vs,fs=geometry(b)
            ids=g.overlap(h)
            if ids:
                contacts+=1
                if '–L' in a.name:continue
                k,j=np.array(ids,np.int32).T
                x,y=verts[faces[k]],vs[fs[j]]
                print('CONTACT',a.name[:9],b.name,len(ids),np.maximum(x.min((0,1)),y.min((0,1))).round(3),np.minimum(x.max((0,1)),y.max((0,1))).round(3))
    print('FIT',name,len(others),'objects',pairs,'pairs',contacts,'contacts',flush=True)
    return contacts

for o in objects:
    if '–L' in o.name:continue
    v=geometry(o)[1]
    if v[:,1].max()<4:
        gap=min((z-belly.keel(x,y),x,y,z) for x,y,z in v)
        roof=min((wells.surface(x,y,False)-z,x,y,z) for x,y,z in v)
    else:
        gap=min((z-foils.wing(x,y),x,y,z) for x,y,z in v)
        roof=min((foils.wing(x,y,True)-z,x,y,z) for x,y,z in v)
    assert min(gap[0],roof[0])>0,o.name
    print(o.name[:9],v.min(0).round(3),v.max(0).round(3),'clearances',np.round(gap,3),np.round(roof,3))

views={
'vault':((37.919,1.69,.759),(38.735,2.912,2.94),28,'BLG'),
'strut':((32.025,4.848,2.259),(33.482,6.228,3.707),34,'WLG'),
'crown':((38.715,.413,1.347),(39.11,3.069,2.825),35,'BLG'),
'lines':((39.906,2.312,1.628),(39.691,1.726,2.464),42,'BLG'),
'pin':((32.844,5.032,2.917),(33.072,6.262,3.887),42,'WLG'),
'body':((37.823,.891,-3.004),(38.155,2.449,2.373),28,'BLG'),
'brace':((40.814,3.98,1.24),(38.986,2.733,2.847),42,'BLG'),
'wing':((32.789,4.034,1.167),(32.935,5.624,3.681),27,'WLG'),
'leaf':((30.819,.943,3.232),(32.418,3.118,1.941),25,'WLG'),
'jack':((34.14,3.65,1.256),(32.891,2.976,2.189),44,'WLG'),
'truck':((43.807,8.005,.228),(38.097,2.632,1.643),33,'BLG'),
'side':((30.282,2.572,.965),(33.472,5.987,2.267),29,'WLG'),
}
shots=os.getenv('VIEWS','body,wing').split(',')
test=os.getenv('FIT','')
hits=0
if test or {'truck','side','brace','strut'}&set(shots):
    gear=collection('Landing gear')
    machinery.gear(gear)
    bpy.context.view_layer.update()
    if test:hits+=fit('machinery',list(gear.all_objects))
    for o in list(gear.all_objects):o.hide_render=True
if test:
    for name in ('wings','belly','centrebox','airframe','skin','holds','decks','accessories') if test=='1' else test.split(','):
        before=set(sc.objects)
        __import__(name).build()
        bpy.context.view_layer.update()
        other=set(sc.objects)-before
        hits+=fit(name,other)
        for o in other:o.hide_render=True
print('TOTAL CONTACTS',hits,flush=True)
if shots!=['']:
    rig.configure(sc)
    sc.world=bpy.data.worlds.new('Studio test')
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.37,.47,.59,1);bg.inputs[1].default_value=.59
    col=collection('QA only')
    for i,(p,d,w,color) in enumerate([((36,2,7),6,850,(1,.91,.81)),((32,8,2),4,440,(.79,.88,1)),((37,0,.4),4,470,(.89,.94,1)),((39,5,-.4),5,570,(1,.9,.78)),((32,3,1),2,85,(1,.88,.71))]):
        area(str(i),p,(36,3,3),d,w,col,color)
    for name in shots:
        p,t,lens,kind=views[name]
        for o in objects:
            o.hide_render=not o.name.startswith(kind+'–R') or ('Door backs' in o.name)
            if name=='leaf':o.hide_render=not o.name.startswith('WLG–R  04')
            if name in ('wing','side','pin','strut') and o.name[7:9] in ('03','04','05'):o.hide_render=True
        if 'gear' in globals():
            for o in list(gear.all_objects):
                o.hide_render=not (name in ('truck','side','brace','strut') and o.users_collection[0].name.startswith(kind+'–R') and 'Parked' not in o.name)
        cam=rig.camera(col,name,p,t,lens)
        rig.render(sc,cam,ROOT/'qa'/('wells_'+name+'.png'),width=int(os.getenv('WIDTH','880')),samples=int(os.getenv('SAMPLES','6')))
if test:assert hits==0,hits
