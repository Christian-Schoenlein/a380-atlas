"""Collision sampling on the complete rig, across previously separate modes.

Use Blender's evaluated geometry including shape keys. Test animated access
panels against the original cabin, undercarriage, doors and wing mechanisms,
and the rotated Trent stages against the opening nacelles. The fixed frames,
hinges and bearings have their own construction checks in their native builds.
"""
from pathlib import Path
import math,sys,os,json,bpy,time
import numpy as np
from collections import Counter
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
import airliner as r
def run():
    ctx=bpy.context
    s=next(o for o in bpy.data.scenes if o.name.startswith('49 '))
    ctx.window.scene=s
    s.frame_set(1);ctx.view_layer.update()
    orig=s.objects[r.MAIN];more=s.objects[r.EXTRA]
    keys=list(s.objects[r.BRIDGE].keys())
    original=json.loads(Path('build/motion.json').read_text())
    alias=json.loads(Path('build/atlas-aliases.json').read_text())['28']
    def active(x):
        return bool(x.get('show') or 'weights'in x or 'samples'in x)
    names=[alias.get(x['name'],x['name'])for x in original['items']if active(x)]
    other=[s.objects[n]for n in names if n in s.objects]
    assert len(set(other))==len(other)
    def moves(o):
        return bool(o.animation_data or o.constraints or o.parent and moves(o.parent))
    added=[o for o in s.objects if o.type=='MESH'and 'Source / 48'in o and moves(o)]
    cores=[o for o in s.objects if o.type=='MESH'and 'Source / 01'in o]
    # Some tracking constraints are stationary over the entire stroke.
    assert 299<=len(added)<=330 and len(cores)==408,(len(added),len(cores))
    assert len(other)==2900,len(other)
    print('Moving parts',len(other),'cabin or exterior objects,',len(added),'covers and components,',
          len(cores),'rotating engine meshes',flush=True)
    stats=Counter()
    issues={}
    start=time.monotonic()
    def evaluated(seq,dg):
        return [o.evaluated_get(dg)for o in seq if not (o.hide_render or o.hide_viewport)]
    def bounds(seq):
        x=np.array([o.bound_box for o in seq])
        m=np.array([o.matrix_world for o in seq])
        x=x@m[:,:3,:3].swapaxes(1,2)+m[:,None,:3,3]
        return x.min(1),x.max(1)
    def tree(o):
        v=np.empty((len(o.data.vertices),3),dtype='f')
        o.data.vertices.foreach_get('co',v.ravel())
        m=np.array(o.matrix_world)
        v=v@m[:3,:3].T+m[:3,3]
        tris=np.empty((len(o.data.loop_triangles),3),dtype='i')
        o.data.loop_triangles.foreach_get('vertices',tris.ravel())
        return BVHTree.FromPolygons(v.tolist(),tris.tolist(),all_triangles=True),v,tris
    def inspect(a,b,label):
        stats[label]+=len(a)*len(b)
        lo,hi=bounds(a);u,v=bounds(b)
        gate=np.logical_and(lo[:,None,:]<=v[None,:,:],hi[:,None,:]>=u[None,:,:]).all(-1)
        active={}
        for i,j in zip(*np.where(gate)):
            x,y=a[i],b[j]
            for ob in (x,y):
                if ob not in active:active[ob]=tree(ob)
            stats[label+' nearby']+=1
            X,P,S=active[x];Y,Q,T=active[y]
            # Reject the loose rotated bounds before testing each face.
            if (P.min(0)>Q.max(0)).any()or(Q.min(0)>P.max(0)).any():continue
            stats[label+' BVH']+=1
            pairs=X.overlap(Y)
            if not pairs:continue
            ids=np.array(pairs,'i')
            p=P[S[ids[:,0]]];q=Q[T[ids[:,1]]]
            low=np.maximum(p.min((0,1)),q.min((0,1)))
            high=np.minimum(p.max((0,1)),q.max((0,1)))
            pair=x.name+' / '+y.name
            issues.setdefault(pair,[]).append(dict(step=step,count=len(pairs),lo=low.tolist(),hi=high.tolist()))
    # Begin with closed, fully exposed and opposite settings then use the
    # irrational phases to sweep different controls past each other.
    n=int(os.getenv('COMBINATIONS','29'))
    orig[r.TRAVEL]=0.
    rng=np.random.default_rng(864)
    for step in range(n):
        def position(j):
            if step<4:return float([[0,0],[1,1],[0,1],[1,0]][step][j%2])
            if step<=10:return (step-3)/8.
            return float(rng.random())
        u=position(0)
        for k in keys:
            (orig if k in orig else more)[k]=position(0)
        for k in ['Steering','Rudder','Ailerons','Elevator']:
            orig[k]=2*position(1)-1
        for k in ['High lift','Spoilers','Passenger doors','Freight doors','Thrust',
                  'Main shades','Upper shades','Main bins','Upper bins','Premium trays',
                  'Economy trays','First beds','Business beds']:
            orig[k]=position(1)
        orig['Fan turns']=float((step*.61803398875)%3)
        orig.update_tag();more.update_tag();ctx.view_layer.update()
        dg=ctx.evaluated_depsgraph_get()
        h=evaluated(added,dg)
        inspect(h,evaluated(other,dg),'panels to original drives')
        if step<12 or step%3==0:
            # One complete new shaft set varies through every attested cover pose.
            inspect([o for o in h if o.get('Rig system')=='cowls'],evaluated(cores,dg),'cover to rotors')
        if step%5==0:print(step,'elapsed',round(time.monotonic()-start,1),'sec',dict(stats),'issues',len(issues),flush=True)
    where=Path(os.getenv('CROSS_AUDIT','qa/rig-cross.json'))
    report=dict(pairs=dict(stats),sampled=n,panels=len(added),driven=len(other),rotating=len(cores),contacts=issues)
    where.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print('Tested',dict(stats),'intersections',len(issues),flush=True)
    for q,runs in list(issues.items())[:25]:print(q,len(runs),runs[0]['step'],runs[0]['count'],np.round(runs[0]['lo'],3))
    assert not issues,len(issues)
if __name__=='__main__':run()
