"""Find and verify the clear travel on pairs that share a volume.

Run with an uncoordinated prototype for MODE=measure. After assigning limits,
MODE=check confirms the permitted poses. The measurements belong to this model.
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
        return ('High lift'in x.get('drivers',[]) or x.get('show',[''])[0]=='High lift') and not x['name'].startswith('FD')
    names=[alias.get(x['name'],x['name'])for x in original['items']if active(x)]
    surfaces=[s.objects[n]for n in names if n in s.objects]
    def moves(o):return bool(o.animation_data or o.constraints or o.parent and moves(o.parent))
    added=[o for o in s.objects if o.type=='MESH'and 'Source / 48'in o and moves(o)]
    def key(o):
        if o.get('Rig system') not in ('gear_service','cowls'):return None
        obj=o
        while obj and 'Source / 48'in obj:
            if obj.animation_data:
                for f in obj.animation_data.drivers:
                    for var in f.driver.variables:
                        if var.targets[0].id==s.objects[r.BRIDGE]:
                            return json.loads(var.targets[0].data_path)[0]
            obj=obj.parent
        return None
    elements=[(o,key(o))for o in added if key(o)]
    elements=[(o,k) for o,k in elements if k not in ('Nose gear doors',)]
    print('Moving elements',len(surfaces),'lift parts,',len(elements),'service parts,',Counter(k for o,k in elements),flush=True)
    stats=Counter()
    start=time.monotonic()
    class Data:
        __slots__='lo','hi','point','indices','_tree'
        def __init__(self,o):
            v=np.empty((len(o.data.vertices),3),dtype='f')
            o.data.vertices.foreach_get('co',v.ravel())
            a=np.array(o.matrix_world,dtype='f')
            p=v@a[:3,:3].T+a[:3,3]
            self.lo=p.min(0);self.hi=p.max(0);self.point=p
            self.indices=np.empty((len(o.data.loop_triangles),3),dtype='i')
            o.data.loop_triangles.foreach_get('vertices',self.indices.ravel())
            self._tree=None
        def tree(self):
            if self._tree is None:self._tree=BVHTree.FromPolygons(self.point.tolist(),self.indices.tolist(),all_triangles=True)
            return self._tree
    orig[r.TRAVEL]=0.
    bychannel={}
    for o,k in elements:bychannel.setdefault(k,[]).append(o)
    steps=int(os.getenv('PANEL_STEPS','33'))
    mode=os.getenv('MODE','check')
    if mode=='measure':assert 'Panel clearances'not in s
    def move(lift,opening):
        orig['High lift']=float(lift)
        for k in keys:(orig if k in orig else more)[k]=float(opening)
        orig.update_tag();more.update_tag();ctx.view_layer.update()
        return ctx.evaluated_depsgraph_get()
    grid=np.linspace(0,1,steps)
    def row(seq,dg):
        return {ob.name:Data(ob.evaluated_get(dg))for ob in seq if not (ob.hide_render or ob.hide_viewport)}
    # Save the wing in each position independently of panel travel.
    fixed=[]
    for f in grid:fixed.append(row(surfaces,move(f,0)))
    # Discard parts which cannot approach any of the moving doors.
    pair={};incidents=[]
    def index(bounds):
        labels=list(bounds.keys())
        return labels,np.stack([a.lo for a in bounds.values()]),np.stack([a.hi for a in bounds.values()])
    limits={k:[None]*steps for k in bychannel}
    indexes=[index(m) for m in fixed]
    if mode=='check':
        # The airframe protects the envelope through its own drivers.
        # Samples from the actual merged scene test the fully requested
        # opening and random fractional settings, including both endpoints.
        rng=np.random.default_rng(380)
        tests=[(j,1.)for j in range(steps)]+[(j,float(rng.uniform(.25,1.)))for j in range(steps)]
    else:tests=[(None,float(t)) for t in grid]
    nkeys={o.name:k for o,k in elements}
    for l,(a,t)in enumerate(tests):
        dg=move(0 if a is None else grid[a],t)
        dynamic=row([o for o,k in elements],dg)
        labels,lo,hi=index(dynamic)
        for j in (range(steps)if a is None else [a]):
            names,fr,to=indexes[j]
            mask=((lo[:,None,:]<=to[None,:,:]) & (hi[:,None,:]>=fr[None,:,:])).all(-1)
            stats['bounds']+=int(mask.size)
            for i,b in zip(*np.where(mask)):
                x,y=labels[i],names[b]
                stats['bvh']+=1
                hits=dynamic[x].tree().overlap(fixed[j][y].tree())
                if hits:
                    stats['colliding pairs']+=1
                    k=nkeys[x]
                    if limits[k][j]is None:limits[k][j]=round(t,7)
                    label=x+' / '+y
                    if label not in pair:pair[label]=dict(channel=k,high_lift=round(grid[j],7),opening=t)
                    if mode=='check':incidents.append([k,label,float(grid[j]),t])
        if l%10==0:print(l,'of',len(tests),'elapsed',round(time.monotonic()-start,1),'sec',dict(stats),flush=True)
    report=dict(counts=dict(stats),lift=list(grid),first_intersection=limits,pairs=pair,incidents=incidents)
    p=Path(os.environ.get('PANEL_AUDIT','qa/panel-sweep.json'))
    p.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print('Sweep',len(tests),'travel samples',stats,len(pair),'unique overlaps',flush=True)
    for k,v in limits.items():
        w=[j for j,z in enumerate(v)if z is not None]
        if w:print(k,'first at lift',grid[w[0]],v[w[0]],'minimum',min(v[j]for j in w))
    if mode=='check':assert not pair,list(pair)[:5]
if __name__=='__main__':run()
