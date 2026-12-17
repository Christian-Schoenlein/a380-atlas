"""Re-import the published GLB into an empty Blender process and verify actual geometry."""
from pathlib import Path
import bpy,sys,numpy as np,os,json
from collections import Counter
import mathutils
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
expected=json.loads((root/'assets/measurements.json').read_text())
flying=os.getenv('FLYING')=='1'
prefix='Cruise' if flying else 'GLB'
source='output/A380-841.glb'
if flying:
    info=json.loads((root/'build/flight.json').read_text())['counts']
    expected.update(instances=info['placed'],unique_meshes=info['unique'],triangles=info['triangles'],unique_triangles=info['unique_triangles'])
    source='output/Portable/A380-841 in flight.glb'
if os.getenv('FULL_GLB'):
    source=os.environ['FULL_GLB']
    prefix='Atlas'
    expected=json.loads((root/source).with_suffix('.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root/source),import_pack_images=True)
bpy.context.view_layer.update()
s=bpy.context.scene
objects=[o for o in s.objects if o.type=='MESH']
data={o.data for o in objects}
lo=np.full(3,np.inf);hi=-lo
cache={}
for o in objects:
    me=o.data
    if me not in cache:
        buf=np.empty((len(me.vertices),3),'f')
        me.vertices.foreach_get('co',buf.ravel())
        cache[me]=buf
    tr=np.asarray(o.matrix_world,dtype='f')
    transformed=cache[me]@tr[:3,:3].T+tr[:3,3]
    assert np.isfinite(transformed).all()
    lo=np.minimum(lo,transformed.min(axis=0))
    hi=np.maximum(hi,transformed.max(axis=0))
cache.clear()
seats={o['seat_id']:o['travel_class'] for o in objects if 'seat_id' in o}
unpacked=[im.name for im in bpy.data.images if im.source=='FILE' and not im.packed_file]
totals=dict(objects=len(objects),meshes=len(data),triangles=sum(len(o.data.loop_triangles) for o in objects),
         unique=sum(len(me.loop_triangles) for me in data),lo=lo.tolist(),hi=hi.tolist(),size=(hi-lo).tolist(),seats=Counter(seats.values()),images=len(bpy.data.images),loose=unpacked)
print('Result',json.dumps(totals),flush=True)
(root/f'qa/{prefix}-measurements.json').write_text(json.dumps(totals,indent=2))
assert not unpacked
if os.getenv('FULL_GLB'):
    tracks=[o for o in s.objects if o.type=='EMPTY' and o.name.endswith(' rotor') and o.animation_data]
    assert len(tracks)==12,[o.name for o in tracks]
    assert sum(o.type=='CAMERA' for o in s.objects)==expected['camera_count']
    initial=[o.matrix_world.copy() for o in tracks]
    s.frame_set(19)
    for q,start in zip(tracks,initial):
        r=start.inverted_safe()@q.matrix_world
        assert r.translation.length<.00003,(q.name,r.translation)
        assert np.max(np.abs(np.asarray(r.to_3x3())-np.eye(3)))>.05,(q.name,r)
    s.frame_set(1)
    print('Re-imported 12 active rotor tracks and',expected['camera_count'],'cameras')
    if 'assembly_groups' in expected:
        from separation import progression,LENGTH,factor
        entries={g['code']:g for g in expected['assembly_layout']}
        blocks=[o for o in s.objects if 'assembly_id' in o]
        assert len({o['assembly_code'] for o in blocks})==len(blocks)==expected['assembly_groups']
        assert all(o['assembly_code'] in entries for o in blocks)
        assert s.render.fps==24
        for o in blocks:
            slot=o.animation_data.nla_tracks['Exploded assembly'].strips[0]
            o.animation_data.action=slot.action
            o.animation_data.action_slot=slot.action_slot
        starts=[slot.action.frame_range[0] for slot in (o.animation_data for o in blocks)]
        assert len(set(starts))==1
        worst=0.
        for j in (0,25,57,121,147,192,218,285,354,384):
            s.frame_set(int(starts[0])+j)
            p=progression(1+(j+LENGTH//2)%LENGTH)
            for o in blocks:
                g=entries[o['assembly_code']]
                goal=np.array(g['delta'])*factor(g,p)
                err=float(np.abs(np.array(o.matrix_world.translation)-goal).max())
                assert err<.00008,(o.name,j,list(o.matrix_world.translation),goal)
                worst=max(worst,err)
        s.frame_set(1)
        print('Re-imported',len(blocks),'assembly tracks, maximum position discrepancy',worst,flush=True)
assert len(objects)==expected['instances'] and len(data)==expected['unique_meshes']
assert totals['triangles']==expected['triangles'] and totals['unique']==expected['unique_triangles']
if flying:
    assert abs(hi[0]-lo[0]-72.73)<.0002 and abs(hi[2]-24.1)<.0002 and 79.<hi[1]-lo[1]<79.755
    assert sum('Radial tyre' in o.name or 'Tyre station' in o for o in objects)==22
    assert lo[2]>1.
else:assert np.max(np.abs(hi-lo-np.asarray((72.73,79.75212,24.1))))<.0002,(hi-lo)
assert len(seats)==509 and sorted(totals['seats'].values())==[8,52,78,371]
print('Full GLB import passed',flush=True)
if os.getenv('PROOF'):
    import rig,apron,exhibition as e,studio
    rig.configure(s,8)
    apron.environment(s)
    s.world=e.stage_world(s.world,'Exhibit',(.043,.075,.122),.955)
    c=studio.collection('Proof')
    studio.mesh('Floor',[(x,y,-.004) for x,y in [(-1450,-1450),(1450,-1450),(1450,1450),(-1450,1450)]],[(0,1,2,3)],c,e.infinite_floor(True),False)
    cam=rig.camera(c,'Re-import',(-35,-106,42),(34,0,8.2),56.2,shift=.026,dx=.061)
    rig.render(s,cam,root/f'qa/{prefix}-exterior.png',width=1360,samples=12)
    studio.area('Soft light',(23.04,-.90,9.87),(25,-1.7,8.62),2.,21,c,(1,.889,.814),.95)
    cam=rig.camera(c,'Re-import Business',(24.211,-.975,9.38),(25.74,-1.295,8.73),21)
    rig.render(s,cam,root/f'qa/{prefix}-cabin.png',width=1040,samples=12,exposure=1.28)
