"""Geometry and proof images. Run from repo root with scripts/blender -P scripts/tailstructure_test.py."""
from pathlib import Path
import sys,time,os
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
from mathutils.bvhtree import BVHTree
import tail,tailstructure as ts,rig,auxiliary
bpy.ops.wm.read_factory_settings(use_empty=True)
paint()
t=time.monotonic();ts.build()
scene=bpy.context.scene
objects=list(scene.objects)
fin=set(bpy.data.collections['Vertical stabiliser • Skeleton'].all_objects)
port=set(bpy.data.collections['Port • THS skeleton'].all_objects)
stbd=set(bpy.data.collections['Starboard • THS skeleton'].all_objects)
bpy.context.view_layer.update()
print('Assembly',len(objects),len(set(o.data for o in objects)),round(time.monotonic()-t,3),'seconds',flush=True)
tri=sum(len(me.loop_triangles) for me in set(o.data for o in objects))
print('Unique triangles',tri,'Instanced total',sum(len(o.data.loop_triangles) for o in objects))
print('Vertices',sum(len(o.data.vertices) for o in objects))
g=ts.Foil(False)
def area_at(s):
    step=(g.a-g.f)/64
    return sum((g.point(s,t,.924)-g.point(s,t,-.924)).length for t in
               (g.f+step*(j+.5) for j in range(64)))*g.span(s,.3)*step
step=(4.50-.735)/120
volume=2*sum(area_at(.735+step*(j+.5)) for j in range(120))*step
print('Bilateral gross wet envelope',round(volume,4),'m³ before displacement')
out,bad,clash=0,0,0
if not os.getenv('FAST'):
    auxiliary.build()
    aux=list(set(scene.objects)-set(objects))
    tail.build()
    skins=list(set(scene.objects)-set(objects)-set(aux))
    bpy.context.view_layer.update()
    def tree(o):
        return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
    def bounds(o):
        p=np.array([o.matrix_world@Vector(q) for q in o.bound_box])
        return p.min(0),p.max(0)
    def overlaps(a,b):
        return np.all(a[0]<=b[1]) and np.all(a[1]>=b[0])
    bv=[(o,bounds(o),tree(o)) for o in skins+aux]
    total=0;min_gap=100
    for ob in objects:
        deg=sum(p.area<1e-12 for p in ob.data.polygons)
        bad+=deg
        if deg:print('ZERO AREA',ob.name,deg)
        coords=np.empty(len(ob.data.vertices)*3,dtype='f')
        ob.data.vertices.foreach_get('co',coords)
        errors=[];total+=len(coords)//3
        for x,y,z in coords.reshape(-1,3).tolist():
            if ob in fin:
                le,h,te,r=tail.vertical(z)
                gap=min(x-le,te-x,tail.vpoint(x,z,1)[1]-abs(y),abs(x-h)-.004,z-9.38,24.10-z)
            else:
                y=abs(y)
                le,te,lo,hi=tail.horizontal(y);u=(x-le)/(te-le)
                gap=min(x-le,te-x,tail.hpoint(u,y)[2]-z,z-tail.hpoint(u,y,False)[2],
                    max(.717-u,u-.72)*(te-le),y-(.66 if u<.719 else 1.68),14.7-y)
            min_gap=min(gap,min_gap)
            if gap<0:errors.append((x,y,z,gap))
        if errors:
            print('ENVELOPE',ob.name,len(errors),min(errors,key=lambda e:e[-1]))
            out+=len(errors)
        bb=bounds(ob);v=tree(ob)
        for ref,box,geo in bv:
            if not overlaps(bb,box):continue
            hits=v.overlap(geo)
            if hits:
                print('CONTACT',ob.name,ref.name,len(hits),[tuple(round(a,4) for a in ob.matrix_world@ob.data.polygons[i].center) for i,j in hits[:2]])
                clash+=len(hits)
    print('TEST',total,'vertices, min gap',min_gap,'m, exterior vertices',out,'degenerate faces',bad,'intersection pairs',clash,
        'with',len(aux),'auxiliary objects and',len(skins),'tail objects',flush=True)
    for o in aux+skins:bpy.data.objects.remove(o,do_unlink=True)
shots={
    'fin':((46,-30,23),(63.84,0,16.75),49),
    'plane':((83,-6.8,28.7),(65.6,6.6,8.35),46),
    'crown':((61,-5.7,21.5),(65.8,0,18.09),43),
    'tank':((65.71,-.115,14.55),(62.948,3.306,7.79),36),
    'act':((65.46,-2.015,15.31),(64.586,0,14.78),46),
    'rib':((61.10,-2.16,16.44),(61.92,0,14.77),47),
    'inner':((64.985,2.725,9.599),(65.058,3.143,7.863),49),
    'valve':((63.417,4.88,10.38),(63.38,4.92,7.75),44),
}
targets=os.getenv('SHOTS','').split(',')
if targets[0]:
    # For cutaways retain just the opposite panels of the actual painted skins.
    wings=collection('QA • Retained covers')
    tail.fin(wings);tail.stabiliser(wings,1)
    for o in list(wings.objects):
        fixed=o.name in ('Vertical stabiliser','Upper rudder','Lower rudder')
        if not fixed and not any(k in o.name for k in ('Fixed tailplane','Inner elevator','Outer elevator')):
            bpy.data.objects.remove(o,do_unlink=True);continue
        verts=[v.co.copy() for v in o.data.vertices]
        faces=[]
        for f in o.data.polygons:
            p=f.center
            if (fixed and p.y>.001) or (not fixed and p.z<sum(tail.horizontal(abs(p.y))[2:])/2-.001):
                faces.append(tuple(f.vertices))
        mesh('QA backing',verts,faces,wings,ts.M.carbon,True)
        backing=list(wings.objects)[-1]
        if fixed:fin.add(backing)
        else:stbd.add(backing)
        objects.append(backing)
        bpy.data.objects.remove(o,do_unlink=True)
    rig.configure(scene,8)
    world=bpy.data.worlds.new('Studio');scene.world=world
    world.node_tree.nodes.get('Background').inputs[0].default_value=(.24,.31,.44,1)
    scene.render.film_transparent=True
    scene.render.image_settings.color_mode='RGBA'
    lights=[]
    for k in targets:
        eye,aim,lens=shots[k];aim=Vector(aim)
        for ob in objects:
            name=ob.name
            ob.hide_render=ob not in (fin if k in ('fin','act','rib','crown') else stbd)
            if 'Upper cover' in name:ob.hide_render=True
            if k in ('plane','fin') and 'QA backing' in name:ob.hide_render=True
            if k not in ('fin','plane') and ('Near • Hat' in name or 'Upper • Hat' in name):ob.hide_render=True
        for o in lights:bpy.data.objects.remove(o,do_unlink=True)
        lights=[]
        factor=max(.63,(Vector(eye)-aim).length*.265)
        for i,(p,w,size,col) in enumerate([((-2.2,-3.1,4.5),455,4,(1,.91,.79)),((2.3,-4,.56),191,3,(.8,.89,1)),((3,2,3.8),622,3,(.85,.94,1)),((-3.2,-2.1,-2.8),113,2,(1,.96,.9))]):
            lights.append(area(str(i),aim+Vector(p)*factor,aim,size*factor,w*factor**2,scene.collection,col))
        cam=rig.camera(scene.collection,k,eye,aim,lens)
        width=int(os.getenv('WIDTH',1000))
        rig.render(scene,cam,root/('qa/tailstructure_'+k+'.png'),width,round(width*.696),int(os.getenv('SAMPLES',8)))
if os.getenv('STRICT'):assert not (out or bad or clash)
