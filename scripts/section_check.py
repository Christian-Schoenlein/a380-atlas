"""Verify the assembled views, all four engine placements, casings and drive axes."""
from pathlib import Path
import math,sys,os,json
import bpy,numpy as np
from mathutils import Matrix,Vector
from collections import Counter
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
import machinery
from trent_display import SPEED,SHORT,CTL,LENGTH

def xyz(m):
    v=np.empty((len(m.vertices),3),np.float32)
    m.vertices.foreach_get('co',v.ravel())
    return v

def ship(s):
    omit={o for c in s.collection.children if c.name.startswith(('Studio','Views')) for o in c.all_objects}
    return [o for o in s.objects if o.type=='MESH' and o not in omit]

def inspect(s):
    aircraft=ship(s)
    meshes={o.data for o in aircraft}
    upper=np.array([-np.inf]*3);lower=-upper
    for o in aircraft:
        u=np.asarray(o.matrix_world,dtype=np.float32)
        t=xyz(o.data)@u[:3,:3].T+u[:3,3]
        assert np.isfinite(t).all(),o.name
        upper=np.maximum(t.max(0),upper)
        lower=np.minimum(t.min(0),lower)
    assert np.abs((upper-lower)-np.array([72.73,79.75212,24.10])).max()<.001,(lower,upper)
    assert abs(lower[0])<.001 and abs(lower[2])<.001,(lower,upper)
    assert sum(o.get('Painted fasteners',0) for o in aircraft)==54708
    seats=[o for o in aircraft if 'seat_id' in o]
    assert len({o['seat_id'] for o in seats})==len(seats)==509
    info=dict(dimensions=(upper-lower).round(5).tolist(),lo=lower.round(5).tolist(),hi=upper.round(5).tolist(),
        instances=len(aircraft),unique_meshes=len(meshes),triangles=sum(len(o.data.loop_triangles) for o in aircraft),
        unique_triangles=sum(len(m.loop_triangles) for m in meshes),vertices=sum(len(o.data.vertices) for o in aircraft),
        unique_vertices=sum(len(m.vertices) for m in meshes),seats=Counter(o['travel_class'] for o in seats),
        painted_fasteners=54708,doors=len({o['leaf_id'] for o in aircraft if 'leaf_id' in o}),
        frames=sum('frame' in o for o in aircraft)//2,ribs=sum('Rib' in o for o in aircraft),
        gear_tyres=sum('Tyre • loaded' in o.name for o in aircraft))
    print('Aircraft',info,flush=True)
    assert info['gear_tyres']==22 and info['doors']==19 and info['frames']==81 and info['ribs']==98
    return info

def fitted(sc,full=False,archive=None):
    main=sc[1]
    bpy.context.window.scene=main
    main.frame_set(1)
    bpy.context.view_layer.update()
    info=inspect(main)
    if archive:Path(archive).write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
    assert set(('Detailed • Pylons','Detailed • Trent 970 • Engine 1'))<=set(c.name for c in main.collection.children)
    obs=ship(main)
    assert info['triangles']>49000000
    assert len([o for o in obs if o.get('Layer')=='Fan' and o.get('Count per ring')==24])==4
    for k in (41,42):
        s=sc[k]
        bpy.context.window.scene=s
        for marker in sorted(s.timeline_markers,key=lambda m:m.frame):
            s.frame_set(marker.frame)
            assert s.camera==marker.camera
            assert abs(s.view_settings.exposure-s.camera['exposure'])<1e-4
        s.frame_set(1)
        assert len({o['seat_id'] for o in s.objects if 'seat_id' in o})==509
        for j in range(1,5):
            parts=[o for o in s.objects if o.get('Engine')==j]
            rows=[o['Piece'][:3] for o in parts if o['Half']!='Near' and o['Layer']=='Blades']
            assert Counter(rows)==dict(IPC=8,HPC=6,HPT=1,IPT=1,LPT=5)
        print(k,len(s.objects),'objects, 509 places, all four engines present',flush=True)
    assert s.render.fps==24 and s.frame_end==len(s.timeline_markers)*LENGTH
    assert s.objects[CTL]==sc[37].objects[CTL]
    active=bpy.context.view_layer.objects.active
    assert active==s.objects[CTL] and active.select_get()
    closed=ship(s)
    assert len(closed)==len(obs) and Counter(o.data for o in closed)==Counter(o.data for o in obs)
    order=lambda o:(o.get('Engine'),o['Piece'],o['Half'])
    a={order(o):o for o in obs if 'Engine' in o}
    b={order(o):o for o in closed if 'Engine' in o}
    assert len(a)==len(b) and a.keys()==b.keys()
    diff=max(np.abs(np.asarray(a[i].matrix_world-b[i].matrix_world)).max() for i in a)
    assert diff<.00002,diff
    worst=0.
    rotor={o.name:o for o in s.objects if o.type=='EMPTY' and o.parent and 'Installation' in o.parent}
    assert len(rotor)==12
    for o in rotor.values():
        members=[p for p in b.values() if p.parent==o]
        assert members and all(p['Spool']==o['Spool'] and p['Engine']==o.parent['Installation'] for p in members)
    seq=range(1,s.frame_end+1) if full else [1,2,7,28,44,47,83,151,192,193,311,s.frame_end]
    rates={SHORT[q]:v for q,v in SPEED.items()}
    for f in seq:
        s.frame_set(f)
        for p in rotor.values():
            expected=p.parent.matrix_world@Matrix.Rotation((f-1)*math.tau*rates[p['Spool']]/LENGTH,4,'X')
            worst=max(worst,np.abs(np.asarray(p.matrix_world-expected)).max())
    assert worst<.000025,worst
    print('Mounted',len(a),'engine parts, max delta',diff,'over',len(seq),'frames × 12 shafts, rotation error',worst,flush=True)
    s.frame_set(1)
    return info

def clearance(s):
    """Samples against the external cowl profile. Include all axial placements."""
    bpy.context.window.scene=s;s.frame_set(1)
    bpy.context.view_layer.update()
    for j in range(1,5):
        old=next((o for o in s.objects if o.name.startswith(f'E{j}  01  ')),None)
        assert old
        # The engine centre line is offset 38 mm down in the tilted inlet frame.
        ref=old.matrix_world@Matrix.Translation((0,0,-.038))
        within=[o for o in s.objects if o.get('Engine')==j]
        xx=np.linspace(.37,6.182,2907)
        wall=np.asarray([machinery._cowl(t) for t in xx])
        worst=(99.,'')
        total=0
        for o in within:
            xform=np.asarray(ref.inverted_safe()@o.matrix_world)
            points=xyz(o.data)@xform[:3,:3].T+xform[:3,3]
            x,y,z=points.T
            assert np.isfinite(x).all()
            r=np.hypot(y,z)
            if o.get('Count per ring')==24 and o.get('Layer')=='Fan':
                assert abs(r.max()-1.475)<.003,r.max()
            d=np.interp(x,xx,wall)-r
            worst=min(worst,(float(d.min()),o.name))
            total+=len(x)
        print('Nacelle',j,total,'vertices, external radial margin',worst,flush=True)
        assert worst[0]>.008,worst
    return worst

if __name__=='__main__':
    sc={int(s.name[:2]):s for s in bpy.data.scenes}
    if not bpy.data.libraries[:]:
        fitted(sc,os.getenv('EXTENSIVE')=='1',os.getenv('MEASURE'))
    clearance(sc[42])
