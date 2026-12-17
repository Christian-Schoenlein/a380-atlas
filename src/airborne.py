"""Lifted wing and scooped gear bays, local to the airborne study.

A curved span axis and a rotation of each local section keep the skin,
ribs, fasteners, ducts and lights together. Pylons, pods and accessories
ride on a common tangent frame for each engine. This is a visual load
state and does not use a structural analysis or a manufacturer load case.
"""
import bpy,bmesh,numpy as np,math,re
from mathutils import Matrix,Vector as V
from studio import collection,paint
import noseup,retracted as u
from machinery import X,Y,Z
from collections import Counter

SPAN=39.87606-6.60
ROOT=6.60
LIFT=2.25

def rise(y):
    f=np.maximum(0,(np.abs(y)-ROOT)/SPAN)
    return LIFT*f**2*(1.30-.30*f)
def gradient(y):
    f=np.maximum(0,(np.abs(y)-ROOT)/SPAN)
    return LIFT/SPAN*f*(2.60-.90*f)
def position(y):
    """Horizontal shortening from the change in spanwise slope.

    Integrate the difference between the parked span and the arc projected
    onto the ground, including the first-order effect of the existing dihedral.
    """
    t=np.maximum(0,(np.abs(y)-ROOT)/SPAN)
    shift1=.083*rise(y)
    shift2=LIFT**2/(2*SPAN)*(2.60**2/3*t**3-2*2.60*.9/4*t**4+.90**2/5*t**5)
    return np.abs(y)-shift1-shift2

def neutral(y):
    return 4.632+.0817*(np.abs(y)-ROOT)+.75*(1-np.exp(-(np.abs(y)-ROOT)/6.7))

def lift(points):
    v=points.copy()
    y=points[:,1];w=points[:,2]
    dz=w-neutral(y)
    angle=np.arctan(gradient(y))
    v[:,1]=np.sign(y)*(position(y)-dz*np.sin(angle))
    v[:,2]+=rise(y)+dz*(np.cos(angle)-1)
    return v

def power(y):
    p=V((0,y,neutral(y)))
    q=V((0,math.copysign(position(y),y),p.z+rise(y)))
    rot=Matrix.Rotation(math.copysign(math.atan(gradient(y)),y),4,'X')
    return Matrix.Translation(q)@rot@Matrix.Translation(-p)

def fade(x,a,b):
    v=np.clip((x-a)/(b-a),0,1)
    return v*v*(3-2*v)

def fluid(v):
    pts=v.copy()
    pts[:,1]*=1-.355*fade(v[:,0],28.98,30.52)
    return pts

def aft(v):
    pts=v.copy()
    pts[:,0]-=.274*fade(v[:,0],30.51,31.54)
    return pts

def deform(me,matrix,fn):
    vert=np.empty(len(me.vertices)*3,np.float32)
    me.vertices.foreach_get('co',vert)
    m=np.asarray(matrix,dtype=np.float64)
    vert=vert.reshape(-1,3)
    world=vert@m[:3,:3].T+m[:3,3]
    warped=fn(world)
    local=(warped-m[:3,3])@np.linalg.inv(m[:3,:3]).T
    # Inverse transpose of the local differential for hand-painted normals.
    if me.has_custom_normals:
        vid=np.empty(len(me.loops),np.int32)
        normal=np.empty((len(vid),3),np.float32)
        me.loops.foreach_get('vertex_index',vid)
        me.corner_normals.foreach_get('vector',normal.ravel())
        dh=.0005
        jac=np.broadcast_to(np.eye(3),(len(vert),3,3)).copy()
        for i in range(3):
            delta=m[:3,i]*dh
            d=(fn(world+delta)-fn(world-delta))/(2*dh)
            jac[:,:,i]=d@np.linalg.inv(m[:3,:3]).T
        n=np.einsum('ij,ijk->ik',normal,np.linalg.inv(jac)[vid])
        n/=np.maximum(1e-14,np.linalg.norm(n,axis=1)[:,None])
    me.vertices.foreach_set('co',local.astype(np.float32).ravel())
    me.update()
    if me.has_custom_normals:me.normals_split_custom_set(n.tolist())

def volumes(s):
    # Positive halfspaces describe the material which the gear well replaces.
    for box in (u.WING,u.BODY):
        xa,xb,ya,yb,z=box[:5]
        xa-=.008;xb+=.008;ya-=.014;yb+=.014;z+=.004
        yield [(X,xa),(-X,-xb),(Y*s,ya),(-Y*s,-yb),(Z,1.56),(-Z,-z)], (xa,ya if s>0 else -yb,1.56),(xb,yb if s>0 else -ya,z),'box'
    p=V(u.WING[5:8])
    planes=[(s*Y,3.54),(-s*Y,-u.WEND)]
    for axis,margin in ((X,.493),(Z,.283)):
        w=axis-Y*(axis.dot(u.WPATH))
        planes.extend([(w.x*X+w.z*Z+w.y*s*Y,w.dot(p)-margin),(-w.x*X-w.z*Z-w.y*s*Y,-w.dot(p)-(.352 if axis==Z else margin))])
    yield planes,(32.69,3.54 if s>0 else -u.WEND,2.88),(34.106,u.WEND if s>0 else -3.54,4.212),'passage'

def openings(s,n,target):
    # Recessed skins. A few millimetres of retained material form the rebate
    # beneath the seal, and close the gap between the port and starboard panels.
    if target=='04   Wing root & fairing':
        for a,b,y0,y1 in [(30.919,34.851,1.719,3.919),(35.679,40.831,.939,3.902)]:
            p=[(X,a),(-X,-b),(Y*s,y0),(-Y*s,-y1),(Z,1.52),(-Z,-2.974)]
            yield p,(a,y0 if s>0 else -y1,1.52),(b,y1 if s>0 else -y0,2.974),'lower main'
    if target=='01   Fuselage' and ('Cut skin' in n or 'Frame fasteners' in n or 'Air data probes' in n):
        # The forward edge is trapezoidal. Sample the shallow S-shaped return
        # on the after third next to the fairlead.
        for steps in [[1.429,1.995,3.88,3.974,4.049,4.14],[4.177,5.854]]:
            for a,b in zip(steps,steps[1:]):
                y0=.013;w=noseup.rim_width(a)-.014;u=noseup.rim_width(b)-.014
                m=(u-w)/(b-a)
                p=[(X,a),(-X,-b),(s*Y,y0),(m*X-s*Y,m*a-w),(Z,2.42),(-Z,-3.49)]
                yield p,(a,y0 if s>0 else -.78,2.42),(b,.78 if s>0 else -y0,3.49),'lower nose'

def overlap(lo,hi,bb,be):
    return np.all(hi>bb) and np.all(lo<be)

def carve(mesh,xf,regions):
    """Bisect only faces that reach the recess. UVs follow their original edges."""
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.transform(xf)
    for planes,bb,be,kind in regions:
        low=V(bb);high=V(be)
        bm.faces.ensure_lookup_table()
        # Include the one-ring neighbourhood of the recess.
        bm.verts.index_update()
        pts=np.asarray([tuple(v.co) for v in bm.verts],np.float32)
        iv=np.nonzero(np.all((pts>=np.array(bb)-.21)&(pts<=np.array(be)+.21),axis=1))[0]
        bm.verts.ensure_lookup_table()
        active={f for i in iv for f in bm.verts[i].link_faces}
        if not active:continue
        for direction,offset in planes:
            inboard=set();straddling=set()
            for f in active:
                distance=[v.co.dot(direction)-offset for v in f.verts]
                if max(distance)<=1e-6:continue
                if min(distance)>=-1e-6:inboard.add(f)
                else:straddling.add(f)
            active=inboard
            if straddling:
                ee={e for f in straddling for e in f.edges};vv={v for e in ee for v in e.verts}
                split=bmesh.ops.bisect_plane(bm,geom=list(vv)+list(ee)+list(straddling),
                          plane_co=direction*(offset/direction.length_squared),plane_no=direction,
                          dist=1.e-6,clear_inner=False,clear_outer=False)
                for f in list(straddling)+split['geom']:
                    if isinstance(f,bmesh.types.BMFace) and f.is_valid and f.calc_center_median().dot(direction)>offset:active.add(f)
            if not active:break
        if active:bmesh.ops.delete(bm,geom=list(active),context='FACES')
    bm.transform(xf.inverted())
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

def affected(ob,path,counts):
    n=ob.name
    if noseup.replace(n) or u.replace(n):return None
    if ob.type!='MESH':return ob
    if path[0] in ('Engine accessories','Engines'):
        if not re.match('^E[1-4] ',n):return ob
        y=[-25.7,-14.8,14.8,25.7][int(n[1])-1]
        new=ob.copy();new.matrix_world=power(y)@ob.matrix_world
        new['Source object']=n
        counts['rigid engine']+=1
        return new
    trim=[];warp=None
    if path[0] not in ('01   Fuselage','02   Cabin liners','03   Wings','04   Wing root & fairing','11   Airframe',
                       'Centre wing box & environmental control','Landing gear'):return ob
    box=np.asarray([tuple(ob.matrix_world@V(v)) for v in ob.bound_box])
    lo=box.min(axis=0);hi=box.max(axis=0)
    if path[0]=='03   Wings' or 'fixed HID light' in n:
        if max(-lo[1],hi[1])>ROOT:warp=lift
    if any('Refrigeration & coolant distribution' in level for level in path) and hi[0]>28.98:warp=fluid
    if n in ('Aft • Lower deck end frame','End frame • Diagonal clips & identification'):warp=aft
    if warp not in (fluid,aft):
        for s in (-1,1):
            for region in openings(s,n,path[0]):
                if overlap(lo,hi,region[1],region[2]):trim.append(region)
            for planes,bb,be,tag in volumes(s):
                if not overlap(lo,hi,bb,be):continue
                if path[0]=='04   Wing root & fairing' and tag=='box':
                    if 'Pack outlets' not in n:continue
                    bb=(bb[0],bb[1],2.20)
                    be=(min(be[0],36.804),be[1],be[2])
                    planes=[(X,bb[0]),(-X,-be[0]),(Y,bb[1]),(-Y,-be[1]),(Z,bb[2]),(-Z,-be[2])]
                trim.append((planes,bb,be,tag))
    if not trim and not warp:return ob
    new=ob.copy();new.data=ob.data.copy();new['Source object']=n
    if trim:
        before=len(new.data.polygons)
        carve(new.data,new.matrix_world,trim)
        counts['trim']+=1
        if len(new.data.polygons)==0:
            bpy.data.objects.remove(new,do_unlink=True)
            return None
    if warp:
        # Long extruded suspension channels span both ends of the cooling
        # plant. Give the channels the same curved return as their mounts.
        if warp==fluid and 'Suspension channels' in n:
            bm=bmesh.new();bm.from_mesh(new.data);bm.transform(new.matrix_world)
            for x in (29.524,29.766,30.023,30.268,30.51):
                bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                         plane_co=(x,0,0),plane_no=X,dist=.000001)
            bm.transform(new.matrix_world.inverted())
            bm.to_mesh(new.data);bm.free();new.data.update()
        deform(new.data,new.matrix_world,warp)
        counts[warp.__name__]+=1
    return new

def build(source,groups):
    paint()
    root=collection('01    Aircraft • Cruise')
    counts=Counter()
    def sub(c,p,path):
        node=collection(c.name,p)
        node.color_tag=c.color_tag
        node.hide_render=c.hide_render
        node.hide_viewport=c.hide_viewport
        for ob in c.objects:
            obj=affected(ob,path,counts)
            if obj:
                node.objects.link(obj)
                if obj!=ob:obj.name=ob.name
        for child in c.children:sub(child,node,path+[child.name])
        if not node.objects and not node.children:bpy.data.collections.remove(node)
    for c in groups:
        if c.name=='Main gear bays':continue
        sub(c,root,[c.name])
    print('Flight conversions',dict(counts),flush=True)
    front=collection('02    Nose gear • Forward fold')
    main=collection('03    Main gear • Wheels up')
    noseup.build(source,front)
    u.build(source,main)
    for c,j in [(root,5),(front,2),(main,4)]:c.color_tag='COLOR_0'+str(j)
    return root,front,main
