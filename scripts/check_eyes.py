"""Verify camera links and test all 509 eye positions against nearby triangles."""
from pathlib import Path
import bpy,sys,numpy as np,math,json,os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from functools import lru_cache
root=Path(__file__).resolve().parents[1]
s=bpy.context.scene
assert s.name=='A380 • 509 seat views'
assert len(bpy.data.libraries)==1
lib=bpy.data.libraries[0]
assert lib.filepath=='//A380-841.blend' and not lib.is_missing,lib.filepath
assert len([o for o in s.objects if 'seat_id' in o])==509
assert len([o for o in s.objects if o.type=='CAMERA'])==509
assert len(s.timeline_markers)==509
data=json.loads(Path(bpy.data.filepath).with_suffix('.json').read_text())
assert len(data)==509
meshes=[o for o in s.objects if o.type=='MESH' and not o.hide_render]
geometry=[o for o in meshes if not o.users_collection[0].name.startswith('Studio')]
expected=json.loads((root/'assets/measurements.json').read_text())
assert len(geometry)==expected['instances'],len(geometry)
assert all(im.packed_file for im in bpy.data.images if im.source=='FILE' and im.users>0)
bpy.context.view_layer.update()
@lru_cache(maxsize=355)
def spatial(mesh):
    xyz=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    ix=np.empty((len(mesh.loop_triangles),3),'i4')
    mesh.loop_triangles.foreach_get('vertices',ix.ravel())
    return BVHTree.FromPolygons(xyz.tolist(),ix.tolist(),all_triangles=True)

bounds=[]
for ob in geometry:
    a=np.asarray([tuple(ob.matrix_world@Vector(p)) for p in ob.bound_box])
    bounds.append([a.min(axis=0),a.max(axis=0)])
bounds=np.array(bounds)
# Quantifying clearance is useful near windows and the First suite dividers.
out={};checked=0
for j,(key,value) in enumerate(data.items(),1):
    assert value['frame']==j
    s.frame_set(j)
    assert s.camera.name=='Seat '+key
    cam=s.camera;pt=Vector(value['eye'])
    assert (cam.matrix_world.translation-pt).length<.00001
    forward=cam.matrix_world.to_quaternion()@Vector((0.,0.,-1.))
    assert (forward-Vector(value['direction'])).length<.000015
    close=np.nonzero(np.all((bounds[:,0]<np.asarray(pt)+.24)&(bounds[:,1]>np.asarray(pt)-.24),axis=1))[0]
    distance,name=1.,''
    for k in close:
        ob=geometry[k]
        local=ob.matrix_world.inverted_safe()@pt
        tree=spatial(ob.data)
        p,_,_,d=tree.find_nearest(local,.28)
        checked+=1
        if p is not None and d<distance:distance,name=d,ob.name
    assert distance>.058,(key,distance,name)
    out[key]={'clearance':distance,'nearest':name}
    if j%100==0:print(j,'eyes;',checked,'mesh tests',flush=True)
print('Lowest eye clearances',sorted((round(r['clearance'],4),ident,r['nearest']) for ident,r in out.items())[:8])
print('All',len(data),'seat cameras and frames verified;',checked,'local mesh tests',flush=True)
s.frame_set(1)
(root/'qa/eye-clearances.json').write_text(json.dumps(out,indent=2))
if os.getenv('PROOF'):
    sys.path.insert(0,str(root/'src'))
    import rig
    folder=root/os.getenv('DEST','qa/seat-sightlines');folder.mkdir(exist_ok=True,parents=True)
    rig.configure(s,9)
    s.view_settings.exposure=1.74
    s.render.resolution_x=1000;s.render.resolution_y=575
    keys=os.getenv('PROOF').split(',')
    for key in keys:
        s.frame_set(data[key]['frame'])
        s.render.filepath=str(folder/(key+'.png'))
        bpy.ops.render.render(write_still=True,scene=s.name)
        print('PROOF',key,flush=True)
    print('Proofs rendered',len(keys))
