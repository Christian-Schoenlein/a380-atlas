"""Inspect the actual split meshes and exercises driven shafts in the reopened engine."""
from pathlib import Path
import math,sys,os,numpy as np,bpy
from collections import Counter
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from trent_display import LP,IP,HP,SHORT,SPEED,LEVEL,LENGTH,CTL,TITLES,views,GUIDE

def check(scenes,every=False):
    stages={'IPC':8,'HPC':6,'HPT':1,'IPT':1,'LPT':5}
    assert GUIDE in bpy.data.texts
    assert not bpy.data.libraries[:]
    for k in TITLES:
        s=scenes[k]
        bpy.context.window.scene=s
        s.frame_set(1)
        go=k in (37,40)
        assert s.frame_end==len(views[k])*(LENGTH if go else 1)
        assert s.render.fps==(24 if go else 1)
        assert s.camera==min(s.timeline_markers,key=lambda m:m.frame).camera
        for i,m in enumerate(sorted(s.timeline_markers,key=lambda m:m.frame)):
            assert m.name==views[k][i][0]
            s.frame_set(m.frame)
            if k==39:
                covers=[o for o in s.objects if o.get('Half')=='Near' and o['Piece'].startswith('Inspection •')]
                assert len(covers)==3
                assert all(o.hide_render==o.hide_viewport==(m.frame==4) for o in covers)
            assert m.camera==s.camera and s.camera.name in s.objects
        s.frame_set(1)
        parts=[o for o in s.objects if o.type=='MESH']
        assert all(o.get('Spool') in ('IP','HP','LP','Fixed') and o['Layer'] and o['Assembly'] for o in parts)
        blades=[o for o in parts if o['Half']!='Near' and o['Layer']=='Blades']
        guides=[o for o in parts if o['Half']!='Near' and o['Layer']=='Vanes']
        assert Counter(o['Piece'][:3] for o in blades)==stages
        if k==40:
            assert not guides and not any(o['Spool']=='Fixed' for o in parts)
        else:
            assert Counter(o['Piece'][:3] for o in guides if o['Piece'][:3] in stages and o['Piece'][4:6].isdigit())==stages
        if k!=38:
            assert sum(o['Layer']=='Fan' and o.get('Count per ring')==24 for o in parts)==1
        if k==38:assert all(o['Half']!='Near' for o in parts)
        if k==39:
            assert sum(o['Half']=='Near' for o in parts)==sum(o['Half']=='Far' for o in parts)
        if go:
            ctl=s.objects[CTL]
            assert bpy.context.view_layer.objects.active==ctl and ctl.select_get() and len(ctl.keys())==7
            nodes={o['Spool']:o for o in s.objects if o.type=='EMPTY' and o!=ctl}
            assert len(nodes)==3
            assert all(o.parent==(nodes.get(o['Spool'])) for o in parts)
            seq=range(1,s.frame_end+1) if every else sorted({1,3,7,17,62,171,192,193,403,s.frame_end})
            for f in seq:
                s.frame_set(f)
                for q,v in SPEED.items():
                    ob=nodes[SHORT[q]]
                    angle=(f-1)*v*math.tau/LENGTH
                    c,t=math.cos(angle),math.sin(angle)
                    rot=Matrix(((1,0,0),(0,c,-t),(0,t,c)))
                    assert abs(ob.rotation_euler.x-angle)<.000022,(f,angle,ob.rotation_euler.x)
                    assert np.abs(np.array(ob.matrix_world.to_3x3()-rot)).max()<.000022,(k,f,q,angle,ob.rotation_euler.x,np.abs(np.array(ob.matrix_world.to_3x3()-rot)).max())
                    assert abs(ob.location.z-(LEVEL[q] if k==40 else 0))<1e-5
            ctl['Play']=0.
            for j,q in enumerate(SPEED):ctl[SHORT[q]+' angle']=float(17+j*26)
            ctl.update_tag();bpy.context.view_layer.update()
            for j,(q,v) in enumerate(SPEED.items()):
                assert abs(nodes[SHORT[q]].rotation_euler.x-math.copysign(math.radians(17+j*26),v))<.000001
            for q in SPEED:ctl[SHORT[q]+' angle']=0.
            ctl['Play']=1.
            ctl.update_tag();bpy.context.view_layer.update()
            s.frame_set(1)
            assert max(abs(p.rotation_euler.x) for p in nodes.values())<.000001
            print(k,len(seq),'driven poses and manual override checked',flush=True)
        print(k,TITLES[k],len(parts),'meshes',sum(len(o.data.loop_triangles) for o in parts),'triangles',len(views[k]),'angles',flush=True)
    bpy.context.window.scene=scenes[37]
    scenes[37].frame_set(1)

def contacts(s,rotations):
    """Report contacts between different moving groups, excluding intentional fits."""
    bpy.context.window.scene=s
    s.frame_set(1)
    pool=[o for o in s.objects if o.type=='MESH' and o['Half']!='Near']
    bounds={};data={};tris={}
    for o in pool:
        m=o.data
        verts=np.empty((len(m.vertices),3),np.float32)
        m.vertices.foreach_get('co',verts.ravel())
        rad=np.hypot(*verts[:,1:].T)
        bounds[o]=(verts[:,0].min(),verts[:,0].max(),rad.min(),rad.max())
        data[o]=verts
        a=np.empty((len(m.loop_triangles),3),np.int32)
        m.loop_triangles.foreach_get('vertices',a.ravel())
        tris[o]=a.tolist()
    def overlap(a,b):
        x1,x2,r1,r2=bounds[a];X1,X2,R1,R2=bounds[b]
        return x1<=X2 and x2>=X1 and r1<=R2+.004 and R1+.004>=r2
    def shape(o,theta):
        if not theta:points=data[o]
        else:
            points=data[o]@np.asarray(Matrix.Rotation(theta,3,'X'),dtype=np.float32).T
        return BVHTree.FromPolygons(points.tolist(),tris[o],all_triangles=True,epsilon=0.)
    def possible(a,b):return a['Spool']!=b['Spool']
    pairs=[(a,b) if a['Spool']!='Fixed' else (b,a) for i,a in enumerate(pool) for b in pool[:i] if possible(a,b) and overlap(a,b)]
    print('Candidates',len(pairs),len(pool),'parts',flush=True)
    trees={};hits=Counter();order=Counter()
    for j in range(rotations):
        trees={o:t for o,t in trees.items() if o['Spool']=='Fixed'}
        def bvh(o):
            if o not in trees:
                v={'LP':3,'IP':5,'HP':-7,'Fixed':0}[o['Spool']]
                a=(j/rotations)*math.radians(3.191)*v
                trees[o]=shape(o,a)
            return trees[o]
        for a,b in pairs:
            count=len(bvh(a).overlap(bvh(b)))
            if count:
                key=(a['Piece'],b['Piece'])
                hits[key]+=count;order[key]+=1
        print(j+1,'of',rotations,'shaft phases,',len(hits),'contact pairs',flush=True)
    for (a,b),n in hits.most_common():
        print('CONTACT',n,order[a,b],a,' / ',b)
    print('Contact study',len(pairs)*rotations,'comparisons',len(hits),'contacts',flush=True)
    if os.getenv('STRICT')=='1':assert not hits

def quality(scenes):
    allmeshes={o.data for k in TITLES for o in scenes[k].objects if o.type=='MESH'}
    unique=poor=0
    for m in allmeshes:
        assert not m.validate(verbose=False),m.name
        xyz=np.empty((len(m.vertices),3),np.float32)
        m.vertices.foreach_get('co',xyz.ravel())
        assert np.isfinite(xyz).all() and np.abs(xyz).max()<8
        area=np.empty(len(m.polygons),np.float32)
        m.polygons.foreach_get('area',area)
        bad=int((area<1e-14).sum())
        if bad:
            print('THIN',m.name,bad)
            poor+=bad
        unique+=len(m.loop_triangles)
    print('Topology',len(allmeshes),'unique meshes,',unique,'triangles,',poor,'near-zero faces',flush=True)
    if os.environ.get('STRICT')=='1':assert not poor

if __name__=='__main__':
    scenes={int(s.name[:2]):s for s in bpy.data.scenes}
    check(scenes,os.getenv('EXTENSIVE')=='1')
    quality(scenes)
    rotations=int(os.getenv('CONTACT','0'))
    if rotations:contacts(scenes[39],rotations)
    print('Trent checks complete',flush=True)
