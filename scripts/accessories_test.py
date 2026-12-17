"""Stand-alone fit & photo test. Run via scripts/blender -P scripts/accessories_test.py."""
from pathlib import Path
import os, sys
import bpy
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import machinery as m, studio as st, rig

bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
st.paint()
m.engines(st.collection('Engines'))
bpy.context.view_layer.update()
anchors=[bpy.data.objects[f'E{i}  19  Fan containment • core casings, flanges and manifolds'].matrix_world.copy() for i in range(1,5)]
before=os.getenv('BEFORE')=='1'
if not before:
    import accessories
    keep={o.name:o.data.name for o in sc.objects if '17  Accessory drive' not in o.name}
    accessories.build()
    bpy.context.view_layer.update()
    assert all(sc.objects[k].data.name==v for k,v in keep.items())
    assert not any('17  Accessory drive' in o.name for o in sc.objects)
    obs=list(bpy.data.collections['Engine accessories'].all_objects)
    meshes=set(o.data for o in obs)
    assert len(meshes)==10 and len(obs)==40 and all(me.users==4 for me in meshes)
    for o in obs:
        assert o.matrix_world==anchors[int(o.name[1])-1]
    vs=[]; faces=[]
    print('GROUPS')
    for me in sorted(meshes,key=lambda m:m.name):
        print(me.name,len(me.loop_triangles))
        off=len(vs)
        vs.extend(tuple(v.co) for v in me.vertices)
        faces.extend(tuple(off+i for i in t.vertices) for t in me.loop_triangles)
    acc=BVHTree.FromPolygons(vs,faces,all_triangles=True)
    x,y,z=np.array(vs).T
    r=np.hypot(y,z)
    gap=np.array([m._cowl(t) for t in x])-r
    print('TOTAL',len(vs),'verts',len(faces),'unique triangles',len(obs),'objects')
    print('Station limits',x.min(),x.max(),'radius',r.min(),r.max(),'cowl clearance',gap.min(),flush=True)
    errors=0
    for o in bpy.data.collections['Engines'].all_objects:
        if not any(k in o.name for k in ('01  ','02  ','03  ','06  ','08  ','18  ','chine','fairing and thermal','Fasteners, hinges')):continue
        local=anchors[int(o.name[1])-1].inverted() @ o.matrix_world
        bvh=BVHTree.FromPolygons([local@v.co for v in o.data.vertices],[tuple(t.vertices) for t in o.data.loop_triangles],all_triangles=True)
        pairs=acc.overlap(bvh)
        print(o.name,len(pairs),'intersections', (vs[faces[pairs[0][0]][0]] if pairs else ''))
        errors+=len(pairs)
        if pairs:
            hits=np.array([vs[faces[a][0]] for a,_ in pairs])
            print('limits',hits.min(axis=0),hits.max(axis=0))
    assert gap.min()>.008 and errors==0 and len(faces)<500000
    print('Clearance tests passed',flush=True)

shots={
    'module':(3,(-2.12,5.74,.34),(2.34,.31,-.02),45),
    'overview':(3,(-1.45,7.35,1.00),(2.68,.56,-.11),52),
    'oil':(3,(3.49,4.14,.47),(2.68,1.76,.08),51),
    'gauge':(3,(2.43,2.88,.50),(2.68,1.82,.22),58),
    'control':(2,(1.72,-4.06,1.69),(2.74,-1.55,.65),47),
    'drive':(2,(1.00,-.92,-4.84),(2.75,0,-1.71),49),
    'closed':(3,(-2.70,9.3,.99),(3.04,.02,-.1),48)
}
if os.getenv('CHECK'):sys.exit(0)
sc.render.engine='CYCLES';sc.cycles.samples=int(os.getenv('SAMPLES',5));sc.cycles.max_bounces=4
sc.cycles.use_denoising=True
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.render.resolution_x=int(os.getenv('WIDTH',760));sc.render.resolution_y=int(sc.render.resolution_x*.73)
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
sc.world=bpy.data.worlds.new('Studio');sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.51,.61,.79,1);bg.inputs[1].default_value=.69
for name in os.getenv('SHOTS',','.join(shots)).split(','):
    i,p,t,lens=shots[name]; transform=anchors[i-1]
    for o in sc.objects:
        if o.type=='MESH':
            o.hide_render=not o.name.startswith(f'E{i} ') or (name!='closed' and any(s in o.name for s in ('02  Fan cowls','04  Latches','05  Danger lines','Inboard vortex chine')))
            if name=='module' and ('01  Intake' in o.name or '18  Inboard' in o.name):o.hide_render=True
        if o.type=='LIGHT':o.hide_render=True
    c=transform@V(t);cam=transform@V(p)
    sc.camera=rig.camera(sc.collection,name,cam,c,lens)
    print(name,'camera',list(cam),'target',list(c),'lens',lens,flush=True)
    s=-1 if i==2 else 1
    for tag,q,w,power,col in [('Key',(-1.5,4*s,3.8),4.4,540,(1,.89,.76)),('Edge',(3,3*s,-1.8),2.6,360,(.76,.89,1)),('Rim',(1,-4*s,3),4.5,500,(.92,.96,1))]:
        if name=='drive':q=(q[0],q[2],q[1]*.9)
        st.area(tag,c+V(q),c,w,power,sc.collection,col,w*.44)
    sc.render.filepath=str(ROOT/'qa'/('accessories-'+('before-' if before else '')+name+'.png'))
    bpy.ops.render.render(write_still=True)
