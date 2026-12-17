"""Solid intersections and centreline measurements for the overnight cabin."""
from pathlib import Path
import bpy,sys,os,json
import numpy as np
from collections import Counter
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'src'),str(root/'scripts')]
os.chdir(root)
import turndown as beds
from berths import plan,pillow
import rig

def audit(s,bunks,strict=True,dest=None,verbose=False):
    bpy.context.window.scene=s
    bpy.context.view_layer.update()
    tested={};cache={}
    def bounds(o):
        if o not in tested:
            m=np.array(o.matrix_world)
            p=np.array(o.bound_box)@m[:3,:3].T+m[:3,3]
            tested[o]=(p.min(0),p.max(0))
        return tested[o]
    def tree(o):
        if o not in cache:
            n=o.data;M=np.array(o.matrix_world)
            vv=np.empty((len(n.vertices),3),'f');n.vertices.foreach_get('co',vv.ravel())
            tris=np.empty((len(n.loop_triangles),3),'i');n.loop_triangles.foreach_get('vertices',tris.ravel())
            xyz=vv@M[:3,:3].T+M[:3,3]
            cache[o]=BVHTree.FromPolygons(xyz.tolist(),tris.tolist(),all_triangles=True)
        return cache[o]
    specs={b.station:b for b in plan()}
    assert len(bunks)==len(set(bunks))==86 and specs.keys()==bunks.keys()
    rows={}
    mesh={ob.data for ob in bunks.values()}
    for n in mesh:
        copy=n.copy();assert not copy.validate(clean_customdata=False),n.name
        bpy.data.meshes.remove(copy)
    for k,o in bunks.items():
        b=specs[k]
        head,foot=o['Head'],o['Foot']
        measured=float(np.linalg.norm(np.array(head)-foot))
        assert abs(b.length-measured)<.000003
        # Probe the continuous mattress at regular spacing under the covers.
        # The topper uses a planar upper grid just below the blankets.
        part=tree(o)
        hits=[]
        # Stop 15 mm inside each end. The actual toe and head
        # are bevelled. Verify their vertex stations separately.
        vv=np.empty((len(o.data.vertices),3),'f')
        o.data.vertices.foreach_get('co',vv.ravel())
        for end in (0.,b.run):
            cap=vv[(abs(vv[:,0]-end)<.00001)&(abs(vv[:,2]-(head[2]-7.90))<.055)]
            assert len(cap)>3 and cap[:,1].min()<b.side*b.axis(end)<cap[:,1].max(),(k,end,cap.shape)
        for t in np.linspace(.008,.992,121):
            x,y,z=b.world(t*b.run,b.axis(t*b.run),.528 if b.first else .442)
            co,normal,i,dist=part.ray_cast((x,y,z-.002),(0,0,1),.01)
            assert co is not None and abs(co.z-z)<.0001,(k,t,co,z)
            hits.append(round(co.z,5))
        rows[k]=dict(length=round(measured,5),pair=b.pair,foot=list(foot),head=list(head),height=hits[0])
    peers=list(bunks.values())
    others=[o for o in s.objects if o.type=='MESH' and o not in peers and not o.hide_render]
    other_bounds=np.array([bounds(o) for o in others])
    contacts=[];counts=Counter()
    # Check that all 86 virtual eyes are clear of the headrests and
    # pillows, then test a central unobstructed forward view.
    crowd=peers+others
    ranges=np.array([bounds(o) for o in crowd])
    for key,b in specs.items():
        eye,aim,lens=pillow(b)
        origin=np.asarray(eye)
        direct=np.subtract(aim,eye);direct/=np.linalg.norm(direct)
        far=origin+direct*1.65
        lo=np.minimum(origin-.18,far);hi=np.maximum(origin+.18,far)
        near=np.where(np.all((hi>ranges[:,0])&(lo<ranges[:,1]),axis=1))[0]
        closest=.18;distance=1.65;front='';match=''
        for i in near:
            obj=crowd[i];geo=tree(obj)
            hit=geo.find_nearest(eye,closest)
            if hit[0] is not None and hit[3]<closest:closest=hit[3];match=obj.name
            hit=geo.ray_cast(eye,direct,distance)
            if hit[0] is not None and hit[3]<distance:distance=hit[3];front=obj.name
        rows[key].update(eye=eye,clearance=round(closest,6),forward=round(distance,6))
        if closest<.055 or distance<.82:
            print('Pillow view',key,round(closest,4),match,round(distance,4),front,flush=True)
            if strict:raise ValueError((key,closest,match,distance,front))
    print('Least eye space',min((v['clearance'],k) for k,v in rows.items()),
        'minimum forward view',min((v['forward'],k) for k,v in rows.items()),flush=True)
    def pair(o,p,cat):
        counts[cat]+=1
        overlap=tree(o).overlap(tree(p))
        if not overlap:return
        def material(o,i):
            t=o.data.loop_triangles[i]
            return o.material_slots[o.data.polygons[t.polygon_index].material_index].name.removeprefix('Cabin | ')
        def probe(o,column):
            ids={v for pair in overlap for v in o.data.loop_triangles[pair[column]].vertices}
            verts=np.array([o.matrix_world@o.data.vertices[i].co for i in ids])
            return [verts.min(0).round(4).tolist(),verts.max(0).round(4).tolist(),
                Counter(material(o,t[column]) for t in overlap).most_common(10)]
        data=[o.name,p.name,len(overlap),probe(o,0),probe(p,1)]
        contacts.append(data)
        if verbose or len(contacts)<22:print('Contact',*data[:3],flush=True)
    for j,o in enumerate(peers):
        a,b=bounds(o)
        for p in peers[j+1:]:
            c,d=bounds(p)
            if np.all((b>c)&(a<d)):pair(o,p,'neighbouring beds')
        near=np.where(np.all((b>other_bounds[:,0])&(a<other_bounds[:,1]),axis=1))[0]
        for k in near:pair(o,others[k],'aircraft and fittings')
    report=dict(beds=rows,mesh_types=len(mesh),checked=dict(counts),samples=len(rows)*121,contacts=contacts)
    print('Upper deck',len(rows),'beds',len(mesh),'patterns',len(rows)*121,'measurements',dict(counts),len(contacts),'contacts',flush=True)
    if dest:Path(dest).write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    if strict:assert not contacts,contacts[:4]
    return report

if __name__=='__main__':
    base=next(q for q in bpy.data.scenes if q.name.startswith('01   '))
    study,bunks,cols,parts=beds.standalone(base)
    ref=bpy.data.collections.new('46   Other equipment')
    study.collection.children.link(ref)
    for o in base.objects:
        if o.type in ('MESH','LIGHT') and not beds.remove(o,bunks,parts):ref.objects.link(o)
    audit(study,bunks,os.getenv('STRICT')=='1',os.getenv('BOUNDS','qa/berth-bounds.json'))
    if os.getenv('PICKS'):
        from sleeping import views
        rig.configure(study,int(os.getenv('SAMPLES','9')))
        views(study)
        study.render.resolution_x=int(os.getenv('WIDTH','1000'))
        study.render.resolution_y=round(.575*study.render.resolution_x)
        dest=Path(os.environ.get('DEST','qa/lie'));dest.mkdir(parents=True,exist_ok=True)
        shots=os.getenv('PICKS')
        for f in (range(1,study.frame_end+1) if shots=='all' else map(int,shots.split(','))):
            study.frame_set(f)
            study.render.filepath=str(dest/f'{f:02d}.png')
            bpy.ops.render.render(write_still=True)
