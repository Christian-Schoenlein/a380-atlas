"""Verify the aircraft in its open, closed and intermediate assembly poses."""
import bpy,numpy as np,sys,json,os
from pathlib import Path
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
from separation import CTL,FAMILIES,LENGTH,progression,factor,parts,assignments

def say(*s):print(*s,flush=True)
def enter(s):
    bpy.context.window.scene=s
    s.frame_set(1)
    bpy.context.view_layer.update()
def collisions(objects,ids,groups):
    b=np.asarray([o.bound_box for o in objects],dtype='f')
    t=np.asarray([o.matrix_world for o in objects],dtype='f')
    world=b@t[:,:3,:3].swapaxes(1,2)+t[:,None,:3,3]
    lo=world.min(1);hi=world.max(1)
    tested=0;bad=0;cache={}
    def tree(k):
        if k not in cache:
            o=objects[k]
            vertices=np.empty((len(o.data.vertices),3),dtype='f')
            o.data.vertices.foreach_get('co',vertices.ravel())
            points=vertices@t[k,:3,:3].T+t[k,:3,3]
            tris=np.empty((len(o.data.loop_triangles),3),dtype='i')
            o.data.loop_triangles.foreach_get('vertices',tris.ravel())
            cache[k]=BVHTree.FromPolygons(points.tolist(),tris.tolist(),all_triangles=True)
        return cache[k]
    for j in range(len(groups)):
        sel=np.flatnonzero(ids==j)
        after=np.flatnonzero(ids>j)
        if not len(after):continue
        li=lo[sel].min(0);ui=hi[sel].max(0)
        sel2=after[((hi[after]>li)&(lo[after]<ui)).all(axis=1)]
        if not len(sel2):continue
        p,q=np.where(((hi[sel,None,:]>lo[sel2])&(lo[sel,None,:]<hi[sel2])).all(axis=-1))
        for i,k in zip(sel[p],sel2[q]):
            tested+=1
            n=len(tree(i).overlap(tree(k)))
            if n:
                bad+=1;say('Contact',objects[i].name,objects[k].name,n)
    say('Exploded end pose',tested,'candidate pairs,',bad,'intersections between assemblies')
    assert bad==0

def check(sc,full=False,archive=None):
    archive=archive or os.getenv('LAYOUT','build/separation.json')
    ref=parts();groups,membership=assignments(ref)
    spec=json.loads(Path(archive).read_text())
    assert spec['membership']==membership
    assert spec['groups']==json.loads(json.dumps(groups))
    ids=np.asarray(membership)
    a,s=sc[1],sc[45]
    enter(a)
    refs=[a.objects[r['name'].removeprefix('Running ')] for r in ref]
    start=np.asarray([o.matrix_world for o in refs])
    enter(s)
    ctl=s.objects[CTL]
    assert ctl.select_get() and bpy.context.view_layer.objects.active==ctl
    assert all(ctl[k]==1. for k in ('Play','Separation',*FAMILIES))
    objects=sorted([o for o in s.objects if o.type=='MESH'],key=lambda x:x['Assembly offset'])
    parents=sorted([o for o in s.objects if 'Assembly ID' in o],key=lambda x:x['Assembly ID'])
    assert len(objects)==len(ref)==4250 and len(parents)==len(groups)
    assert sum(len(o.data.loop_triangles) for o in objects)==50214903
    for i,(o,r,k) in enumerate(zip(objects,refs,ids)):
        assert o.data==r.data and o['Source part']==r.name and o.parent==parents[k]
        assert o.animation_data is None and not o.constraints[:] and not o.hide_render
    shots=spec['scenes']['45']['cameras']
    markers=sorted(s.timeline_markers,key=lambda m:m.frame)
    assert len(markers)==len(shots)
    for v,m in zip(shots,markers):
        s.frame_set(m.frame)
        assert s.camera==m.camera and s.camera.name.endswith(v['name']) and m.frame==v['native']
        assert np.allclose(np.array(s.camera.matrix_world).T.ravel(),v['world'],atol=1e-5)
        assert abs(s.view_settings.exposure-v['ev'])<.001
    s.frame_set(1)
    collisions(objects,ids,groups)
    poses=list(range(1,LENGTH+2)) if full else [1,37,96,138,178,193,240,278,345,384,385]
    def snapshot(amount,controls=None,all_meshes=False):
        a=np.array([p.matrix_world.translation for p in parents])
        predicted=np.array([r['delta'] for r in groups])*np.array([factor(r,amount)*(controls[r['family']] if controls else 1.) for r in groups])[:,None]
        assert np.abs(predicted-a).max()<2e-5,(s.frame_current,np.abs(predicted-a).max())
        if not all_meshes:return 0.
        desired=start.copy();desired[:,:3,3]+=predicted[ids]
        meas=np.asarray([o.matrix_world for o in objects])
        err=np.abs(desired-meas).max()
        assert err<.000045,(s.frame_current,err,objects[np.unravel_index(abs(desired-meas).argmax(),desired.shape)[0]].name)
        return err
    worst=0.
    for f in poses:
        s.frame_set(f)
        worst=max(worst,snapshot(progression(f),all_meshes=(not full or (f-1)%16==0)))
    s.frame_set(193)
    for v in (0.,.61,1.):
        ctl['Play']=0.;ctl['Separation']=v
        for j,k in enumerate(FAMILIES):ctl[k]=j/7
        ctl.update_tag();bpy.context.view_layer.update()
        worst=max(worst,snapshot(v,[j/7 for j in range(8)],True))
    for k in ('Play','Separation',*FAMILIES):ctl[k]=1.
    ctl.update_tag();bpy.context.view_layer.update();s.frame_set(1)
    snapshot(1.,all_meshes=True)
    say('Assembly',len(objects),'parts,',len(parents),'groups,',len(poses),'poses, eight system sliders, worst error',float(worst))
if __name__=='__main__':check({int(s.name[:2]):s for s in bpy.data.scenes},os.getenv('EXTENSIVE')=='1')
