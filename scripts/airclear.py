"""Measure interfaces between the wing, travelling undercarriage and engines.

The folded gear study already checks fixed wheel wells. This pass exercises
both loaded wings, the opening main doors, the moving high-lift hardware and
the installed pods together, at intermediate points as well as end stops.
"""
from pathlib import Path
import math,sys,os,time,json,bpy
from collections import Counter
import numpy as np
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
import formation as n

def check(s,steps=17,strict=False):
    ctx=bpy.context;ctx.window.scene=s
    ctl=s.objects[n.CTL];bus=s.objects[n.VALUES]
    inputs={k:v for k,v in ctl.items()}
    gear=[o for o in s.objects if 'Flight gear'in o and o.type=='MESH' and not o['Flight gear'].startswith(('TN','NU'))]
    engines=[o for o in s.objects if 'Engine source'in o and o.get('Spool') not in n.SPEED and not 'Pylon'in o['Engine source']]
    extended=[o for o in s.objects if 'Lift source'in o]
    fixed=[o for o in s.objects if 'Bent from'in o and 'Extended'not in o]
    clean=[o for o in s.objects if 'Bent from'in o and 'Extended'in o]
    print('Flex checks',len(gear),'gear parts',len(engines),'engine parts',len(extended),'extensions',len(fixed),'fixed members',len(clean),'stowed',flush=True)
    stats=Counter();issues={};joints={}
    def interface(x,y):
        # Record the attached surfaces separately. They do not form the free,
        # moving envelope. A new component pair is always investigated.
        root=x.get('Engine source','')
        name=y.name.removeprefix('Flight • ')
        connection=x.get('Flight gear','')
        if connection.endswith('Fixed hinge brackets'):
            return name.endswith(('fixed wing lower cover','Inner flap','Wing wheel pocket crown'))
        if root.endswith(('Wing junction fairing and thermal shield','Fasteners, hinges and joints')):
            # These are the fixed aerodynamic fillets at the two pylons.
            # The separately travelling slat, track, flap and panels must
            # clear both, and always remain part of the free-envelope pass.
            j=int(root[1])
            k='L' if j<3 else 'R'
            v='5' if j in (1,4) else '2'
            linked={k+' • Slat '+v+' pylon cuff','Slat '+v+' · '+k,k+' • Leading edge shells'}
            if v=='5':linked.update({k+'6 • Flap track fairing','Forward • '+k+'6 • Flap track fairing'})
            return name in linked
        return False
    def table(seq,dg):
        items=[o.evaluated_get(dg)for o in seq if not (o.hide_render or o.hide_viewport)]
        x=np.array([o.bound_box for o in items])
        m=np.array([o.matrix_world for o in items])
        x=x@m[:,:3,:3].swapaxes(1,2)+m[:,None,:3,3]
        return items,x.min(1),x.max(1)
    def tree(o):
        v=np.empty((len(o.data.vertices),3),dtype='f')
        o.data.vertices.foreach_get('co',v.ravel())
        m=np.array(o.matrix_world)
        v=v@m[:3,:3].T+m[:3,3]
        tri=np.empty((len(o.data.loop_triangles),3),dtype='i')
        o.data.loop_triangles.foreach_get('vertices',tri.ravel())
        return BVHTree.FromPolygons(v.tolist(),tri.tolist(),all_triangles=True),v,tri
    def inspect(a,b,label):
        seq,lo,hi=a;other,low,high=b
        stats[label]+=len(seq)*len(other)
        gate=((lo[:,None,:]<=high[None,:,:]) & (hi[:,None,:]>=low[None,:,:])).all(-1)
        for i,j in zip(*np.where(gate)):
            x,y=seq[i],other[j]
            for ob in (x,y):
                if ob not in active:active[ob]=tree(ob)
            stats[label+' nearby']+=1
            X,P,S=active[x];Y,Q,T=active[y]
            # Reject the loose bounds of a rotated section before narrow tests.
            if (P.min(0)>Q.max(0)).any()or(Q.min(0)>P.max(0)).any():continue
            stats[label+' triangles']+=1
            pairs=X.overlap(Y)
            if not pairs:continue
            ids=np.array(pairs,'i')
            p=P[S[ids[:,0]]];q=Q[T[ids[:,1]]]
            l=np.maximum(p.min((0,1)),q.min((0,1)))
            h=np.minimum(p.max((0,1)),q.max((0,1)))
            pair=x.name+' / '+y.name
            bucket=joints if interface(x,y) else issues
            bucket.setdefault(pair,[]).append(dict(step=step,count=len(pairs),lo=l.tolist(),hi=h.tolist()))
    start=time.monotonic()
    s.frame_set(1)
    configs=[]
    for f in np.linspace(1,n.LENGTH,steps):
        s.frame_set(int(f))
        configs.append([float(bus[k])for k in (n.CLOCK,n.LOAD,'High lift','Spoilers','Ailerons')])
    s.frame_set(1)
    flights=len(configs)
    # Include the combinations most likely to bring the doors near the
    # inboard flaps, plus an independent semirandom sweep of both systems.
    for j in np.linspace(0,1,steps):
        configs.append([j,1.,1.,0.,0.])
        configs.append([j*.5,.0,.435,0.,0.])
    for j in range(steps):
        configs.append([(j*t)%1 for t in (.61803398875,.225079,.842635,.391458,.424264) ])
        configs[-1][-1]=2*configs[-1][-1]-1
    ctl['Play']=0.
    for step,values in enumerate(configs):
        for k,t in zip((n.CLOCK,n.LOAD,'High lift','Spoilers','Ailerons'),values):ctl[k]=float(t)
        ctl.update_tag();ctx.view_layer.update()
        dg=ctx.evaluated_depsgraph_get()
        active={}
        g=table(gear,dg)
        wing=table(extended+clean,dg)
        inspect(g,wing,'Gear / moving wing')
        inspect(table(engines,dg),wing,'Engine / moving wing')
        if os.getenv('FIXED','1')=='1':inspect(g,table(fixed,dg),'Gear / flexible wing box')
        if step%5==0:print(step,'/',len(configs),'time',round(time.monotonic()-start,1),'pairs with contact',len(issues),flush=True)
    for k,t in inputs.items():ctl[k]=t
    ctl.update_tag();s.frame_set(1);ctx.view_layer.update()
    out={'checks':dict(stats),'poses':configs,'timeline':flights,'contacts':issues,'fixed_joints':joints}
    if os.getenv('AIRCLEAR'):Path(os.environ['AIRCLEAR']).write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
    print('Checked',dict(stats),len(configs),'poses',len(issues),'contact pairs and',len(joints),'fixed joins',flush=True)
    for k,v in list(issues.items())[:40]:print(k,len(v),'first',v[0]['step'],'peak',max(r['count']for r in v),flush=True)
    if strict:assert not issues,len(issues)
    return out

if __name__=='__main__':
    check(next(o for o in bpy.data.scenes if o.name.startswith('50 ')),int(os.getenv('STEPS','11')),os.getenv('STRICT')=='1')
