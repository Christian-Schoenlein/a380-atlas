"""Standalone QA. Run scripts/blender -P scripts/auxiliary_test.py"""
from pathlib import Path
import os,sys,time
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
import auxiliary,rig,tail
from section import section,surface
bpy.ops.wm.read_factory_settings(use_empty=True)
paint()
t=time.monotonic();auxiliary.build()
scene=bpy.context.scene
objects=list(scene.objects)
print('BUILD',round(time.monotonic()-t,2),'seconds',len(objects),'meshes',flush=True)
tri=0;bad=0;clashes=0;badfaces=0
for ob in objects:
    assert ob.type=='MESH'
    n=len(ob.data.loop_triangles);tri+=n
    ol=[];st=[]
    c=sum(p.area<1e-12 for p in ob.data.polygons)
    badfaces+=c
    coords=np.empty(len(ob.data.vertices)*3,dtype='f')
    ob.data.vertices.foreach_get('co',coords)
    for x,y,z in coords.reshape(-1,3).tolist():
        y=abs(y)
        w,lo,hi,mid=section(x)
        if 'Flush APU' not in ob.name and (x<57.35-.0001 or x>69.4601 or y>w or z<surface(x,y,False) or z>surface(x,y)):
            ol.append((x,y,z))
        if .660001<y<2.8 and x<69.46 and 7.08<z<8.423:
            le,te,low,high=tail.horizontal(y);u=(x-le)/(te-le)
            if (0<u<.717 or (y>1.68 and .72<u<1)) and tail.hpoint(u,y,False)[2]<z<tail.hpoint(u,y)[2]:
                st.append((x,y,z))
    print('%6d tris  %s   degenerate=%d'%(n,ob.name,c))
    for title,ls in [('SKIN',ol),('HTP',st)]:
        if ls:print(title,len(ls),np.round(np.array(ls).min(0),4),np.round(np.array(ls).max(0),4))
    bad+=len(ol);clashes+=len(st)
print('TOTAL',tri,'outside',bad,'stabilizer',clashes,'degenerate',badfaces,flush=True)
# Check the actual shell triangles and both imported tailplane halves too.
if os.getenv('FIT'):
    from mathutils.bvhtree import BVHTree
    import skin
    col=collection('QA envelope')
    for s in [-1,1]:
        shell=np.load(ASSET/'formed'/('shell%d.npz'%s))
        v,n,f=shell['verts'],shell['normals'],shell['faces']
        f=f[v[f,0].max(axis=1)>57.25]
        ids,idx=np.unique(f.ravel(),return_inverse=True)
        vv,nn,ff,mi=skin.laminate(v[ids],n[ids],idx.reshape(-1,3))
        mesh('QA shell',vv,ff,col,[P.white,P.blue],True,mi,normals=nn,all_tri=True)
        tail.stabiliser(col,s)
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    shells=[(o.name,BVHTree.FromObject(o,dg)) for o in col.objects if o.name.startswith('QA shell') or 'Fixed tailplane' in o.name or 'Inner elevator' in o.name]
    n=0
    for ob in objects:
        if 'Flush APU' in ob.name:continue
        tree=BVHTree.FromObject(ob,dg)
        for label,shell in shells:
            hits=tree.overlap(shell)
            if hits:
                print('CONTACT',ob.name,label,len(hits),[tuple(round(v,4) for v in ob.data.polygons[i].center) for i,j in hits[:3]])
                n+=len(hits)
    print('Envelope pairs',n,flush=True)
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    if os.getenv('STRICT'):assert not n
shots={
'APU':((63.447,-4.524,9.789),(67.239,0,8.055),43),
'detail':((64.089,-2.015,8.531),(66.464,-.118,8.029),65),
'unit':((63.273,-3.104,9.946),(67.146,0,8.065),51),
'tail':((59.05,-14.5,9.98),(63.325,0,7.411),41),
'trim':((56.225,-4.456,8.742),(60.282,0,7.959),34),
'bay':((66.639,-4.832,7.379),(67.372,0,8.042),53),
'doors':((66.646,-4.497,4.307),(66.969,0,7.303),57),
'inlet':((63.831,3.535,11.831),(65.848,.603,9.025),72),
}
targets=os.getenv('SHOTS','APU,trim').split(',')
if os.getenv('CHECK'):targets=[]
if any(k in targets for k in ('doors','inlet')):
    from skin import laminate
    for s in (-1,1):
        data=np.load(ASSET/'formed'/('shell%d.npz'%s))
        v,n,f=data['verts'],data['normals'],data['faces']
        f=f[v[f,0].min(axis=1)>59.5]
        ids,idx=np.unique(f.ravel(),return_inverse=True)
        vv,nn,ff,mi=laminate(v[ids],n[ids],idx.reshape(-1,3))
        mesh('QA skin',vv,ff,scene.collection,[P.white,P.blue],True,mi,normals=nn,all_tri=True)
    tail.apu(scene.collection)
rig.configure(scene,8)
world=bpy.data.worlds.new('Studio');scene.world=world
world.node_tree.nodes.get('Background').inputs[0].default_value=(.24,.31,.44,1)
scene.render.film_transparent=True
scene.render.image_settings.color_mode='RGBA'
lights=[]
for k in targets:
    eye,aim,lens=shots[k];aim=Vector(aim)
    for ob in scene.objects:
        if ob.type!='MESH':continue
        name=ob.name
        if k in ('doors','inlet'):ob.hide_render=False
        elif k in ('detail','unit'):ob.hide_render=not name.startswith('PW980')
        else:ob.hide_render=(name.startswith('Port') and not 'hanger' in name) or 'Flush APU' in name or name.startswith(('QA','Tailcone'))
    for o in lights:bpy.data.objects.remove(o,do_unlink=True)
    lights=[]
    for i,(p,w,size,col) in enumerate([((-2.2,-3.1,4.5),455,4,(1,.91,.79)),((2.3,-4,.56),191,3,(.8,.89,1)),((3,2,3.8),622,3,(.85,.94,1)),((-3.2,-2.1,-2.8),113,2,(1,.96,.9))]):
        lights.append(area(str(i),aim+Vector(p),aim,size,w,scene.collection,col))
    cam=rig.camera(scene.collection,k,eye,aim,lens)
    width=int(os.getenv('WIDTH',1250))
    rig.render(scene,cam,root/('qa/auxiliary_'+k+'.png'),width,round(width*.672),int(os.getenv('SAMPLES',8)))
if os.getenv('STRICT'):assert not (bad or clashes or badfaces) and len(objects)<120 and tri<710000

