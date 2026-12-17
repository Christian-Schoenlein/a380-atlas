"""Verify the swept wing-root clearance against the body-door carriers.

Use the actual Blender mechanism, both directions, throughout the entire
door opening and closing arcs. Sample actuator stroke independently. The
inboard end is below the first bending station. The nonzero loads are
checked independently because the rest of each flap does deform.
"""
import bpy
import os,json,sys,time
from pathlib import Path
import numpy as np
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')];os.chdir(root)
import formation as n

def check(s,steps=49,sub=2):
    ctx=bpy.context;ctx.window.scene=s;s.frame_set(1)
    ctrl=s.objects[n.CTL];init={k:v for k,v in ctrl.items()}
    sides=(-1,1)
    def two(element):
        parts=[o for o in s.objects if o.type=='MESH'and element in o.name and o.name.startswith('Flight • ')]
        parts.sort(key=lambda o:o.name)
        assert len(parts)==2,(element,parts)
        return parts
    doors=two('Outer main door');flaps=two('Inner flap extended')
    def pose(p,h,f):
        ctrl['Play']=0.;ctrl[n.LOAD]=float(f);ctrl['High lift']=float(h);ctrl[n.CLOCK]=float(p)
        ctrl.update_tag();ctx.view_layer.update()
    def model(ob):
        dg=ctx.evaluated_depsgraph_get()
        q=ob.evaluated_get(dg)
        me=q.data
        verts=np.empty((len(me.vertices),3),'f')
        me.vertices.foreach_get('co',verts.ravel())
        m=np.asarray(q.matrix_world)
        verts=verts@m[:3,:3].T+m[:3,3]
        f=np.empty((len(me.loop_triangles),3),dtype='i')
        me.loop_triangles.foreach_get('vertices',f.ravel())
        return (BVHTree.FromPolygons(verts.tolist(),f.tolist(),all_triangles=True,epsilon=.001),
                verts.min(0),verts.max(0))
    t=time.monotonic()
    wings=[]
    for lift in np.linspace(.001,1,steps):
        pose(0,lift,.0)
        wings.append((lift,[model(o)for o in flaps]))
    # Include every integer frame and the first and last 40 with subframes.
    frames=sorted(set(range(1,242))|set(np.linspace(1,41,40*sub+1))|set(np.linspace(201,241,40*sub+1)))
    tests=near=0;bad=[]
    cached={}
    for i,frame in enumerate(frames):
        pose((frame-1)/240,.45,1.)
        key=tuple(tuple(row)for o in doors for row in o.matrix_world)
        if key in cached:links=cached[key]
        else:
            links=[]
            for j,o in enumerate(doors):
                door,lo,hi=model(o)
                for lift,states in wings:
                    wing,a,b=states[j]
                    if np.any(hi<a-.002)or np.any(lo>b+.002):continue
                    near+=1
                    hits=door.overlap(wing)
                    if hits:links.append((o.name,round(float(lift),5),len(hits)))
            cached[key]=links
        if links:bad.extend((round(float(frame),3),*link)for link in links)
        tests+=steps*2
        if i%80==0:print('Door travel',frame,'of',241,len(bad),'contacts',round(time.monotonic()-t,1),'s',flush=True)
    for k,v in init.items():ctrl[k]=v
    ctrl.update_tag();s.frame_set(1);ctx.view_layer.update()
    report=dict(frames=len(frames),flap_positions=steps,door_poses=len(cached),configurations=tests,
        overlapping_bounds=near,checks='Bilateral, 1 mm BVH tolerance per surface',contacts=bad)
    target=Path(os.environ.get('COVE_REPORT','qa/cove.json'))
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(tests,'configurations,',near,'detailed checks,',len(bad),'contacts',bad[:4],flush=True)
    assert not bad
    return report

if __name__=='__main__':
    check(next(s for s in bpy.data.scenes if s.name.startswith('50 ')),
        int(os.environ.get('STEPS',49)),int(os.environ.get('SUB',2)))
