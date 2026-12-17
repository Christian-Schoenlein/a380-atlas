"""Compare the cowl geometry with Airbus door clearances on the refitted aircraft."""
from pathlib import Path
import os,json,sys,bpy,math
from collections import Counter
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import cowls,workshop

def check_cowls(scene,strict,steps):
    info=json.loads(scene[workshop.KEYS])['cowls']
    grp=bpy.data.collections[info['collection']]
    ctx=bpy.context
    control=scene.objects[workshop.CTL]
    link=scene.objects[workshop.BUS]
    control['Play']=0.
    keys=info['props']
    def set_value(v):
        for k in keys:control[k]=float(v)
        control.update_tag();ctx.view_layer.update()
        assert max(abs(link[k]-v)for k in keys)<.00001
    def coords(o,m=None):
        v=np.empty((len(o.data.vertices),3),'f')
        o.data.vertices.foreach_get('co',v.ravel())
        a=np.array(m@o.matrix_world if m is not None else o.matrix_world,dtype='f')
        return v@a[:3,:3].T+a[:3,3]
    def bound(o):
        a=np.array(o.matrix_world,dtype='f')
        y=np.array(o.bound_box,dtype='f')@a[:3,:3].T+a[:3,3]
        return y.min(0),y.max(0)
    def tree(o):
        coords0=coords(o)
        tris=np.empty((len(o.data.loop_triangles),3),np.int32)
        o.data.loop_triangles.foreach_get('vertices',tris.ravel())
        return BVHTree.FromPolygons(coords0.tolist(),tris.tolist(),all_triangles=True),coords0,tris
    set_value(0.)
    moving=[o for o in grp.all_objects if o.type=='MESH'and 'Cowl control' in o]
    outer=[o for o in moving if '  02  Fan cowls' in o['Source object']] if all('Source object'in o for o in moving) else [o for o in moving if '  02  Fan cowls' in o.get('Source object','')]
    assert len(outer)==16,len(outer)
    panels={p:[o for o in outer if p==o['Cowl control']]for p in keys}
    axes={p:panels[p][0].parent.parent.matrix_world.inverted() for p in keys}
    for p,obs in panels.items():
        assert len(obs)==2 and max(np.max(np.abs(np.array(axes[p]@o.matrix_world)-np.eye(4))) for o in obs)<1e-5
    readings=[]
    for aft in (False,True):
        for angle in (0,1):
            t=cowls.aircraft_envelope(1,aft);u=t[angle][0]/t[1][0]
            set_value(u)
            for i in range(1,5):
                p=cowls.control(i,aft)
                pts=np.concatenate([coords(o,axes[p])for o in panels[p]])
                z=min(coords(o)[:,2].min() for o in panels[p])
                w=np.ptp(pts[:,1])
                a,b,c=cowls.aircraft_envelope(i,aft)[angle]
                assert max(abs(w-b),abs(z-c))<.00012,(p,a,w,b,z,c)
                readings.append((p,a,float(w),float(z)))
    print('Access drawings',len(readings),'pairs of deployed envelope checks',flush=True)
    tested=Counter();issues=Counter();points={}
    for i in [int(k)for k in os.getenv('ENGINES','1,2,3,4').split(',')]:
        prefix=f'E{i}  '
        fixed=[o for o in scene.objects if o.type=='MESH' and (o.name.startswith(prefix)or o.get('Engine')==i) and o.name not in grp.all_objects]
        mounts=[o for o in grp.all_objects if o.type=='MESH' and o.get('Source object','').startswith(prefix)and 'Cowl control'not in o]
        fixed+=mounts
        covers=[o for o in moving if o['Cowl control'].startswith('E'+str(i))]
        if not steps:continue
        side='Port' if i<=2 else 'Starboard'
        base=bpy.data.collections.get(side+' • Wing box & fairings')
        if base:fixed.extend(o for o in base.all_objects if o.type=='MESH'and o.name in scene.objects)
        assert len(fixed)>200,(i,len(fixed))
        cache={};bounds={o:bound(o)for o in fixed}
        def compare(a,b,family):
            l1,h1=bounds[a];l2,h2=bounds[b]
            if np.min(np.minimum(h1,h2)-np.maximum(l1,l2))<.00065:return
            tested[family]+=1
            if a not in cache:cache[a]=tree(a)
            if b not in cache:cache[b]=tree(b)
            g,xy,t=cache[a];h,yx,r=cache[b]
            c=g.overlap(h)
            if not c:return
            pair=a.name+' / '+b.name
            issues[pair]+=1
            ids=np.array(c,np.int32)
            x=xy[t[ids[:,0]]];y=yx[r[ids[:,1]]]
            l=np.maximum(x.min((0,1)),y.min((0,1)))
            hq=np.minimum(x.max((0,1)),y.max((0,1)))
            points.setdefault(pair,[]).append((u,len(c),l,hq))
        for u in steps:
            set_value(u)
            for a in covers:
                bounds[a]=bound(a)
                cache.pop(a,None)
                for b in fixed:compare(a,b,'structure')
            if u>0:
                for a in covers:
                    if 'fan' not in a['Cowl control']:continue
                    for b in covers:
                        if a['Cowl side']==b['Cowl side'] and 'aft'in b['Cowl control']:compare(a,b,'adjacent covers')
        cache.clear()
        print('Trent',i,len(covers),'covers and detail meshes against',len(fixed),'fixed pieces across',len(steps),'steps',flush=True)
    set_value(1.)
    control['Play']=1.;control.update_tag();ctx.view_layer.update()
    print('Service check',dict(tested),'contacts',len(issues),flush=True)
    for p,count in issues.most_common():
        rows=points[p];extent=np.round(np.array([x[2:]for x in rows]),4)
        print(f'{count} interactions, {rows[0][0]} to {rows[-1][0]} •',p,extent[:,0].min(axis=0),extent[:,1].max(axis=0),flush=True)
    if strict:assert not len(issues),len(issues)
    return dict(envelopes=readings,tested=dict(tested),intersections=dict(issues))

def run(s):
    ctx=bpy.context
    ctx.window.scene=s
    ctl=s.objects[workshop.CTL]
    bus=s.objects[workshop.BUS]
    entries=json.loads(s[workshop.KEYS])
    report={}
    for f in (1,49,97,145,s.frame_end):
        s.frame_set(f);u=.5+.5*math.cos(2*math.pi*(f-1)/workshop.PERIOD)
        assert max(abs(bus[k]-u)for k in bus.keys())<.00001,(f,u,dict(bus.items()))
    s.frame_set(1)
    for k,node in entries.items():
        grp=bpy.data.collections[node['collection']]
        for o in grp.all_objects:
            if o.type=='MESH':
                assert o.data.polygons and np.isfinite(np.array(o.matrix_world)).all(),o.name
            for src in [o,o.data]:
                if src and src.animation_data:
                    for fc in src.animation_data.drivers:
                        assert fc.driver.is_simple_expression and fc.driver.is_valid,(o.name,fc.data_path,fc.driver.expression)
    if 'cowls'in entries:
        steps=[float(t)for t in os.getenv('STEPS','0,.025,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,1').split(',')if t]
        report['cowls']=check_cowls(s,os.getenv('STRICT')=='1',steps)
    s.frame_set(1)
    if os.getenv('WORKSHOP_QA'):Path(os.environ['WORKSHOP_QA']).write_text(json.dumps(report,indent=2))
    print('Verified service timeline and controllers',len(bus.keys()),'channels',flush=True)

if __name__=='__main__':run(next(s for s in bpy.data.scenes if s.name.startswith('48 ')))
