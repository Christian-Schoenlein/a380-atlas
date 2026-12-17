"""Verify the paired cowls against both access positions in the AC drawings.
Use the actual linked .blend with no external expressions enabled.
"""
import bpy
import sys,os,math
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src.parent/'src'))
exec((src/'clearance.py').read_text().split("wc=items(")[0])
import cowls
from mathutils import Matrix
from collections import Counter
ctrl=s.objects['A380   |   Controls']
s.frame_set(1)
grp=bpy.data.collections['07    Engine panels']
cover=[x for x in grp.all_objects if x.type=='MESH' and 'Cowl control' in x]
for ob in {o.data for o in cover}:
    assert not ob.validate(verbose=True,clean_customdata=False),ob.name
bodies=[o for o in cover if '  02  Fan cowls' in o.name]
assert len(bodies)==16,len(bodies)
def choose(i,aft,value):
    ctrl[cowls.control(i,aft)]=value
    ctrl.update_tag();bpy.context.view_layer.update()
def coords(ob,local=None):
    v=np.empty(len(ob.data.vertices)*3,np.float32)
    ob.data.vertices.foreach_get('co',v)
    mat=ob.matrix_world if local is None else local@ob.matrix_world
    q=np.array(mat)
    return v.reshape(-1,3)@q[:3,:3].T+q[:3,3]
def open_stats(group,axis,step):
    lay=np.concatenate([coords(o,axis) for o in group])
    world=np.concatenate([coords(o) for o in group])
    return np.ptp(lay[:,1]),world[:,2].min()
for i in [1,2,3,4]:
    c='E'+str(i)+'  '
    axle=s.objects[c+'Cowl datum'].matrix_world.inverted()
    for aft in (False,True):
        k=cowls.control(i,aft)
        obs=[o for o in bodies if o['Cowl control']==k]
        assert len(obs)==2
        for o in obs:
            err=np.max(abs(np.array(axle@o.matrix_world)-np.eye(4)))
            assert err<1.e-5,(o.name,err)
        plan=cowls.aircraft_envelope(i,aft)
        for deg,w,z in plan:
            u=deg/plan[1][0]
            choose(i,aft,u)
            rw,rz=open_stats(obs,axle,u)
            assert abs(w-rw)<.0001 and abs(z-rz)<.0001,(k,w,rw,z,rz)
            print(k,deg,'spread',round(rw,5),'height',round(rz,5),flush=True)
        choose(i,aft,0.)
print('All 16 drawing dimensions reproduced in pairs',flush=True)
grid=os.getenv('STEPS','0,.025,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,1')
attempts=Counter()
issues=Counter()
points={}
def overlaps(partners,fixed,key):
    for ob in partners:
        for fix in fixed:
            if not contains(ob,fix,.0008):continue
            u,xyz,tri=tree(ob);v,xyz2,tri2=tree(fix)
            attempts[key]+=1
            q=u.overlap(v)
            if not q:continue
            pair=ob.name+' / '+fix.name
            issues[pair]+=1
            ids=np.array(q,np.int32)
            x=xyz[tri[ids[:,0]]];y=xyz2[tri2[ids[:,1]]]
            l=np.maximum(x.min((0,1)),y.min((0,1)))
            h=np.minimum(x.max((0,1)),y.max((0,1)))
            points.setdefault(pair,[]).append((step,len(q),l,h))
for i in [int(t) for t in os.getenv('ENGINES','1,2').split(',')]:
    c='E'+str(i)+'  '
    fixed=[o for o in s.objects if o.type=='MESH' and o.name.startswith(c) and o.name[len(c):].startswith(('17','19','Wing junction','Fasteners,','09  Core','08  Outlet','06  LP fan','01  Intake'))]
    fixed+=[o for o in grp.all_objects if o.type=='MESH' and 'Cowl segment' in o and 'Cowl control' not in o and (' / '+c) in o.name]
    side='Port' if i<=2 else 'Starboard'
    fixed.extend(items(side+' • Wing box & fairings'))
    for step in (float(x) for x in grid.split(',')):
        for aft in (False,True):
            k=cowls.control(i,aft)
            choose(i,aft,step)
            moving=[o for o in cover if o['Cowl control']==k]
            tree.cache_clear();bounds.clear()
            overlaps(moving,fixed,k)
        if step>0:
            overlapping=[o for o in cover if o['Cowl control'].startswith(c[:2])]
            for batch in ([o for o in overlapping if o['Cowl side']==side] for side in (-1,1)):
                overlaps([o for o in batch if 'aft' in o['Cowl control']],[o for o in batch if 'fan' in o['Cowl control']],'Fore and aft')
    for aft in (False,True):choose(i,aft,0.)
print('Tested',dict(attempts),flush=True)
for p,count in issues.most_common():
    rows=points[p];extent=np.round(np.array([x[2:] for x in rows]),3)
    print(f'{count} intersections from {rows[0][0]} to {rows[-1][0]} •',p,extent[:,0].min(axis=0),extent[:,1].max(axis=0),flush=True)
print('Contact groups',len(issues),flush=True)
if os.getenv('STRICT')=='1':assert not len(issues)

