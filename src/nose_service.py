"""Exploded A380 nose and two-axis weather antenna for the inspection scene.

The shell separates at the existing curved paint joint. The display offsets,
socket depths and gimbal detail are visual reconstructions. See QA notes.
"""
from math import sin, cos, pi, tau, radians
from types import SimpleNamespace
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from studio import Batch, collection, mesh, mat, unit, frame, circle
from section import point, half
from equipment import rounded

PROPS=[
    ('Radome','Separate the bolted nose cover and turn its lining into view.'),
    ('Weather antenna','Sweep the weather array. One cycle from centre to port, starboard and back.'),
    ('Weather tilt','Tilt the array on its cross-shaft. One cycle from level to up, down and back.'),
]
X,Y,Z=[Vector(v) for v in ((1,0,0),(0,1,0),(0,0,1))]
HUB=Vector((.808,0,4.747))
CENTRE=Vector((1.27,0,4.817))
SWEEP=radians(58)
TILT=radians(12)
SIDES=((-1,'LH','Port',''),(1,'RH','Starboard','.001'))
# Centreline crown and eight mirrored pairs, traced from a frontal Lufthansa photo.
SOCKETS=[pi/2]+[q for t in (-1.369,-.985,-.493,-.119,.370,.727,.983,1.257) for q in (t,pi-t)]

def finishes():
    p=SimpleNamespace()
    for key,c,r,m in [
        ('quartz','dbc99f',.49,.035),('resin','c3a871',.37,.095),('glass','ece2c0',.41,.03),
        ('core','b48042',.58,.08),('tape','ccb584',.43,.045),('copper','a4754d',.41,.54),
        ('washer','a7b3b8',.34,.74),('pewter','7a8589',.40,.62),('brite','d6dbd8',.26,.78),
        ('dull','b3bcb9',.43,.39),('rib','9aab96',.46,.32),('primer','788c80',.48,.29),
        ('nut','655338',.34,.59),('bronze','aa8557',.38,.67),('gold','c8ac73',.36,.63),
        ('deep','161e23',.53,.1),('seal','313739',.65,.05),('boot','343e43',.49,.19),
        ('steel','53616b',.36,.65),('cast','8b9696',.4,.51),('ox','44545b',.43,.55),
        ('insulator','dfddce',.46,.03),('cap','38577a',.4,.36),('red','8e3630',.4,.18),
        ('dot','e7a945',.42,.09),('wire','796347',.52,.23),('trim','56656a',.4,.59)]:
        grain=(216,.11,.00026,.125) if m>.2 else (195,.12,.00023,.09)
        if key=='quartz':grain=(39,.15,.00027,.116)
        setattr(p,key,mat('Nose • '+key,c,r,m,noise=grain))
    print_through(p.quartz)
    return p

def print_through(ma):
    """Low-contrast repeat below the resin. Object coordinates stay on the shell."""
    nt=ma.node_tree
    if nt.nodes.get('Quartz • print-through'):return
    def node(key,x,y):
        ob=nt.nodes.new('ShaderNode'+key)
        ob.location=(x,y)
        return ob
    link=nt.links.new
    tc=node('TexCoord',-1410,-710)
    # Three projections at 60 degrees produce the cell pattern without
    # a texture file, across the centreline and over the apex.
    fields=[]
    for j in range(3):
        t=j*pi/3
        vec=node('VectorMath',-1170,-600-j*174);vec.operation='DOT_PRODUCT'
        link(tc.outputs['Object'],vec.inputs[0])
        vec.inputs[1].default_value=(0,cos(t)*tau/.0084,sin(t)*tau/.0084)
        band=node('Math',-960,-600-j*174);band.operation='COSINE'
        link(vec.outputs['Value'],band.inputs[0])
        fields.append(band.outputs[0])
    tot=fields[0]
    for j,new in enumerate(fields[1:]):
        add=node('Math',-770+180*j,-713);add.operation='ADD'
        link(tot,add.inputs[0]);link(new,add.inputs[1])
        tot=add.outputs[0]
    ramp=node('MapRange',-395,-655);ramp.clamp=True
    for i,f in enumerate((-.99,.37,.944,1.),1):ramp.inputs[i].default_value=f
    link(tot,ramp.inputs[0])
    bs=nt.nodes.get('Principled BSDF')
    bs.location=(215,145)
    nt.nodes.get('Material Output').location=(495,150)
    tint=node('MixRGB',-149,45);tint.name='Quartz • print-through'
    tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1.
    link(bs.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
    link(ramp.outputs[0],tint.inputs[2])
    link(tint.outputs[0],bs.inputs['Base Color'])

def axis(col,name,pivot):
    ob=bpy.data.objects.new('Nose • '+name,None)
    col.objects.link(ob)
    ob.empty_display_size=.027
    ob.location=pivot
    return ob

def attach(ob,parent,pivot):
    ob.parent=parent
    ob.matrix_parent_inverse=Matrix.Translation(-pivot)
    return ob

def duplicate(src,name,col,data):
    ob=bpy.data.objects.new('Nose • '+name,data)
    col.objects.link(ob)
    ob.matrix_world=src.matrix_world.copy()
    for k in src.keys():ob[k]=src[k]
    return ob

def subset(src,name,col,choose,keep=True):
    """Retain complete mesh islands including their UVs and hard edges."""
    bm=bmesh.new()
    bm.from_mesh(src.data)
    marked={v for f in bm.faces if choose(f) for v in f.verts}
    todo=list(marked)
    while todo:
        v=todo.pop()
        for edge in v.link_edges:
            w=edge.other_vert(v)
            if w not in marked:
                marked.add(w)
                todo.append(w)
    drop=[v for v in bm.verts if (v in marked)!=keep]
    assert drop and len(drop)<len(bm.verts),name
    bmesh.ops.delete(bm,geom=drop,context='VERTS')
    me=bpy.data.meshes.new('Nose • '+name)
    for ma in src.data.materials:me.materials.append(ma)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return duplicate(src,name,col,me)

def ring(t,d=0.,dx=0.):
    """Local reference on the closed surface. Positive d is towards the array."""
    x=1.27+.087*sin(t)
    _,y,z=point(x,t)
    return Vector((x+dx,y-d*cos(t),z-d*sin(t)))

def interior(v):
    a=np.asarray(v,dtype=float)
    u=a[...,0]/1.27
    c=np.asarray(CENTRE)
    out=a+(c-a)*(.019+.010*u**2)[...,None]
    out[...,0]-=.024*u**4
    return out

def read(seq,key,count,kind=np.float32):
    a=np.empty((len(seq),count),kind)
    seq.foreach_get(key,a.ravel())
    return a

def divide(src,side,still,cover,p):
    """Clip the current hull without relying on its topology or object name.

    Intersections use one vertex per original edge. Only crossing triangles
    are split. Split corner normals and any UVs follow the same interpolation.
    """
    me=src.data
    v=read(me.vertices,'co',3)
    world=np.asarray(src.matrix_world)
    pos=v@world[:3,:3].T+world[:3,3]
    samples=np.array([ring(t) for t in np.linspace(-pi/2,pi/2,1201)])
    dist=pos[:,0]-np.interp(pos[:,2],samples[:,2],samples[:,0])
    faces=read(me.loop_triangles,'vertices',3,np.int32)
    loops=read(me.loop_triangles,'loops',3,np.int32)
    poly=read(me.loop_triangles,'polygon_index',1,np.int32).ravel()
    mats=read(me.polygons,'material_index',1,np.int32).ravel()[poly]
    smooth=read(me.polygons,'use_smooth',1,bool).ravel()[poly]
    normals=read(me.corner_normals,'vector',3)
    uv=[read(layer.data,'uv',2) for layer in me.uv_layers]
    layer=np.hstack([normals,*uv])
    counts=np.sum(dist[faces]<0,1)
    edges={}
    cuts=[]
    pieces=[([],[],[],[]) for _ in range(2)]
    for i in np.flatnonzero((counts>0)&(counts<3)):
        for mode,(f,mi,sm,attr) in enumerate(pieces):
            ids=[];corners=[]
            for j,a in enumerate(faces[i]):
                k=(j+1)%3
                b=faces[i,k]
                if (dist[a]<0)==bool(mode):
                    ids.append(a)
                    corners.append(layer[loops[i,j]])
                if (dist[a]<0)!=(dist[b]<0):
                    key=min(a,b),max(a,b)
                    u=dist[a]/(dist[a]-dist[b])
                    if key not in edges:
                        edges[key]=len(v)+len(cuts)
                        cuts.append(v[a]*(1-u)+v[b]*u)
                    ids.append(edges[key])
                    corners.append(layer[loops[i,j]]*(1-u)+layer[loops[i,k]]*u)
            for k in range(1,len(ids)-1):
                f.append([ids[0],ids[k],ids[k+1]])
                mi.append(mats[i]);sm.append(smooth[i])
                attr.extend([corners[0],corners[k],corners[k+1]])
    all_v=np.vstack((v,cuts)).astype(np.float32)
    parts=[]
    for mode,(f,mi,sm,attr) in enumerate(pieces):
        mask=counts==(3 if mode else 0)
        ff=np.vstack([faces[mask],f])
        ids=np.unique(ff)
        idx=np.empty(len(all_v),np.int32)
        idx[ids]=np.arange(len(ids),dtype=np.int32)
        label=side+(' • radome outer face' if mode else ' • fixed hull')
        ob=mesh('Nose • '+label,all_v[ids],idx[ff],cover if mode else still,
                list(me.materials),np.r_[smooth[mask],sm],np.r_[mats[mask],mi],all_tri=True)
        ob.matrix_world=src.matrix_world.copy()
        for k in src.keys():ob[k]=src[k]
        attrib=np.vstack([layer[loops[mask].ravel()],attr]).astype(np.float32)
        ns=attrib[:,:3].copy()
        ns/=np.maximum(np.linalg.norm(ns,axis=1)[:,None],1.e-10)
        ob.data.normals_split_custom_set(ns.tolist())
        for k,orig in enumerate(me.uv_layers):
            dst=ob.data.uv_layers.new(name=orig.name)
            dst.data.foreach_set('uv',attrib[:,3+2*k:5+2*k].ravel())
        parts.append(ob)
        if mode:
            inner=interior(all_v[ids]@world[:3,:3].T+world[:3,3])
            mesh('Nose • '+side+' • quartz inner skin',inner,idx[ff][:,::-1],
                 cover,[p.quartz],True,all_tri=True)
    edge=all_v[len(v):]@world[:3,:3].T+world[:3,3]
    return parts[0],edge[np.argsort(edge[:,2])]

def cap(src,side,cover,p):
    duplicate(src,side+' • radome apex',cover,src.data)
    v=read(src.data.vertices,'co',3)
    m=np.asarray(src.matrix_world)
    v=interior(v@m[:3,:3].T+m[:3,3])
    f=read(src.data.loop_triangles,'vertices',3,np.int32)
    mesh('Nose • '+side+' • inner nose cap',v,f[:,::-1],cover,[p.quartz],True,all_tri=True)

def rims(still,cover,edge,p):
    """Each step of the trailing return follows the actual shared cut edge."""
    radial=edge-np.asarray(CENTRE)
    radial[:,0]=0
    radial/=np.linalg.norm(radial,axis=1)[:,None]
    def profile(rows):
        return [edge-n*radial+np.array((dx,0,0)) for dx,n in rows]
    b=Batch()
    layers=profile([(0,0),(-.002,.002),(-.003,.004),(-.003,.011),(-.003,.013),
                    (-.004,.021),(-.005,.023),(-.007,.027),(-.017,.030)])
    layers.append(interior(edge))
    faces=[p.glass,p.resin,p.core,p.glass,p.core,p.glass,p.resin,p.resin,p.quartz]
    b.grid(layers,lambda i,j:faces[i],closed=True)
    b.finish('Nose • double sandwich and sealed laminate edge',cover)
    b=Batch()
    shank=profile([(-.018,.027),(-.01,.028),(-.008,.032),(-.008,.048),(-.009,.053),
                   (-.009,.119),(-.014,.125),(-.025,.125),(-.030,.119),(-.030,.052),
                   (-.062,.056),(-.068,.049),(-.026,.036)])
    b.grid(shank,lambda i,j:[p.resin,p.copper,p.gold,p.nut,p.dull,p.washer,p.rib,
                            p.bronze,p.rib,p.rib,p.primer,p.rib,p.resin][i],
           closed=True,wrap=True,s=False)
    b.tube(profile([(-.009,.044)])[0],.0025,p.seal,9,loop=True)
    b.tube(profile([(-.009,.119)])[0],.0022,p.washer,8,loop=True)
    b.finish('Nose • inner annular shoe and bonding bus',cover)
    b=Batch()
    steps=profile([(0,0),(.016,.004),(.044,.014),(.055,.039),(.062,.182),(.057,.188),
                   (.009,.188),(.005,.182),(.005,.169),(.013,.161),(.013,.149),
                   (.004,.144),(.004,.038),(.008,.028),(.008,.012),(.003,.008)])
    faces=[p.dull,p.cast,p.primer,p.primer,p.ox,p.ox,p.steel,p.washer,p.seal,
           p.seal,p.steel,p.dull,p.brite,p.dull,p.pewter,p.dull]
    b.grid(steps,lambda i,j:faces[i],closed=True,wrap=True,s=False)
    b.tube(profile([(.008,.155)])[0],.007,p.seal,10,loop=True)
    b.tube(profile([(.004,.032)])[0],.003,p.steel,8,loop=True)
    return b.finish('Nose • continuous sill and captured perimeter seals',still)

def stud(b,p,q,n,r=.006,finish=None):
    """Washer, chamfered head, small dark drive recess."""
    b.cylinder(q-n*r*.2,q+n*r*.22,r*1.30,p.pewter,12)
    b.cylinder(q+n*r*.21,q+n*r*.59,r,finish or p.brite,8,r*.89)
    b.cylinder(q+n*r*.58,q+n*r*.62,r*.397,p.ox,6)

def collar(b,p,q,n,r):
    """The mouth of each ferrule has a dark recess and two turned lands."""
    u,v,a=frame(n)
    profile=[(1,-.002),(.98,.001),(.87,.002),(.78,.002),(.72,.0035),
             (.7,.005),(.61,.006),(.57,.006),(.48,.005),(.46,.001)]
    rows=[[q+a*h+(u*c+v*s)*r*k for c,s in circle(32)] for k,h in profile]
    b.grid(rows,lambda i,j:[p.pewter,p.brite,p.cast,p.steel,p.pewter,p.washer,p.brite,p.steel,p.deep][i],
           closed=True)
    b.cylinder(q-a*.0003,q+a*.001,r*.47,p.deep,32)
    b.ring(q+a*.0014,a,r*.36,.001,p.ox,24,6)

def bolts(still,cover,p):
    fixed=Batch();moving=Batch()
    a=unit((1,0,-.057))
    for t in SOCKETS:
        radial=unit(Vector((0,cos(t),sin(t))))
        tangent=unit(a.cross(radial))
        across=tangent.cross(a)
        R=Matrix([a,across,tangent]).transposed()
        f=ring(t,.091,.004)
        m=ring(t,.091,-.0085)
        collar(fixed,p,f,-a,.039)
        # A local reinforced pad and retained centre fitting opposite each seat.
        moving.box(m-a*.0056,(.011,.086,.117),p.rib,.004,R,seg=2)
        moving.box(m-a*.0006,(.002,.071,.104),p.gold,.0009,R,seg=1)
        collar(moving,p,m,a,.034)
        moving.cylinder(m+a*.001,m+a*.0058,.014,p.nut,12)
        moving.cylinder(m+a*.0058,m+a*.0067,.012,p.bronze,12,.0113)
        moving.cylinder(m+a*.0067,m+a*.0070,.0065,p.steel,6)
        for e in (-1,1):
            for d in (-1,1):
                stud(moving,p,m+e*tangent*.043+d*across*.024,a,.0047)
                stud(fixed,p,f+e*tangent*.056+d*across*.028,-a,.0044)
            stud(fixed,p,f+e*tangent*.048,-a,.0042)
            fixed.box(f+e*tangent*.037-a*.002,(.0012,.005,.009),p.ox,.0005,R,seg=1)
        # Split identification bands around the inside of the casting.
        moving.box(m+tangent*.075-a*.011,(.018,.072,.005),p.trim,.0015,R,seg=1)
    for i in range(156):
        t=tau*(i+.5)/156
        if min(abs((t-u+pi)%tau-pi) for u in SOCKETS)<.049:continue
        f=ring(t,.059,.004)
        stud(fixed,p,f,-a,.0047)
        if i%2==0:stud(fixed,p,ring(t,.127,.004),-a,.0039)
        stud(moving,p,ring(t,.081,-.009),a,.0057)
        if i%4==0:
            stud(moving,p,ring(t,.105,-.009),a,.004)
    fixed.finish('Nose • 17 recessed seats and sill hardware',still)
    moving.finish('Nose • 17 retained fittings and backing pads',cover)

def bonds(cover,p):
    b=Batch()
    for s,_,_,_ in SIDES:
        for t in (-.83,-.185,.392,.964):
            end=1.27+.087*sin(t)
            def q(x,dt=0.):
                return Vector(interior(point(x,t+dt,s)))
            def ribbon(x):
                center=q(x)
                ahead=unit(q(x+.001)-q(x-.001))
                lateral=unit(q(x,.001)-q(x,-.001))
                inward=s*unit(ahead.cross(lateral))
                return center,lateral,inward
            # Bonded returns registered to the existing external diverters.
            rows=[]
            for x in np.linspace(.178,end-.041,65):
                c,u,n=ribbon(x)
                rows.append([c+u*d+n*h for d,h in
                             ((-.015,-.0004),(-.015,.0005),(-.012,.0013),(-.006,.0016),
                              (.006,.0016),(.012,.0013),(.015,.0005),(.015,-.0004))])
            b.grid(rows,lambda i,j:p.resin if j in (0,1,5,6) else p.tape,
                   closed=True,cap=True,rev=s>0)
            for x in np.linspace(.181,end-.13,8):
                c,u,n=ribbon(x)
                b.cylinder(c+n*.001,c+n*.0024,.0064,p.dull,14,.0058)
                b.cylinder(c+n*.0024,c+n*.0027,.0023,p.pewter,8)
            c,u,n=ribbon(end-.282)
            tip=q(end-.216)
            axis=unit(tip-c)
            b.beam(c+n*.002,tip+n*.002,.042,.006,p.bronze,.002,hint=n)
            for d in (.013,.045):stud(b,p,c+n*.005+axis*d,n,.0065)
            tang=unit(X.cross(Vector((0,cos(t)*s,sin(t)))))
            anchor=ring(t if s>0 else pi-t,.115,-.031)
            inward=unit(tang.cross(X))
            b.beam(anchor-X*.002-inward*.024,anchor-X*.002+inward*.026,.035,.01,p.gold,.002,hint=X)
            # Flattened woven braid forms a shallow arch between the two shoes.
            pts=[c+axis*.054+n*.007,c+axis*.082+n*.045,anchor-X*.068-inward*.067,anchor-X*.008]
            for k in range(9):
                chain=[]
                for l in range(33):
                    h=l/32
                    v=sum((pts[j]*f for j,f in enumerate(((1-h)**3,3*h*(1-h)**2,3*h*h*(1-h),h**3))),Vector())
                    chain.append(v+tang*((k-4)*.002)+n*(.0007*sin(l*pi/2+k*pi)))
                b.tube(chain,.00118,p.brite if k%2 else p.copper,5)
            b.cylinder(anchor+X*.003,anchor-X*.003,.015,p.bronze,20)
            stud(b,p,anchor-X*.003,-X,.009)
    b.finish('Nose • bonded tapes, braid links and ferrules',cover)

def upper_wall(still,p,src):
    b=Batch()
    def face(y,z):
        return Vector((1.322+.056*(z-4.815),y,z))
    old={ma.name:ma for ma in src.data.materials}
    ma=lambda name,alt:old.get('Nose bay • '+name,alt)
    rows=[]
    for z in np.linspace(5.785,6.566,50):
        w=half(face(0,z).x,z)-.089
        a=face(-w,z);d=face(w,z)
        rows.append([a,d,d+X*.011,a+X*.011])
    b.grid(rows,ma('plane',p.dull),closed=True,cap=True,rev=True,s=False)
    for s in (-1,1):
        # Continue the pressed twin returns which the equipment cutaway
        # deliberately terminates at the flight deck floor.
        outline=[face(.468*s,5.783),face(.493*s,5.892),face(.486*s,6.007)]
        outline.extend(face((.322+.161*cos(t))*s,6.024+.191*sin(t)-.049*cos(t))
                       for t in np.linspace(0,pi,39))
        outline.append(face(.122*s,5.783))
        corners=[q-X*.009 for q in outline]
        b.poly(corners,ma('slate',p.ox),rev=s>0)
        b.tube(corners,.017,ma('mouse',p.washer),12)
        b.tube([q-X*.012 for q in corners],.006,ma('alloy',p.cast),10)
        for q in corners[3:-1:6]:
            stud(b,p,q-X*.018,-X,.0045)
        a=face(.785*s,5.77)-X*.002;d=face(.888*s,5.942)-X*.002
        b.tube([a,d],.002,ma('mouse',p.washer),8)
        for t in (.26,.58):stud(b,p,a.lerp(d,t),-X,.005)
        for z in np.linspace(5.844,6.43,6):
            stud(b,p,face(.052*s,z),-X,.0048)
    b.finish('Nose • upper front wall and pressed returns',still)

def connector(b,p,q,n):
    """Fluted circular coupling, locking index and stepped backshell."""
    u,v,a=frame(n)
    for r,l,h,ma in [(.031,0,.007,p.bronze),(.028,.007,.011,p.seal),
                     (.031,.011,.036,p.washer),(.028,.036,.041,p.cap),
                     (.024,.041,.045,p.pewter),(.021,.045,.054,p.ox),
                     (.018,.054,.068,p.boot)]:
        b.cylinder(q+a*l,q+a*h,r,ma,28)
    for i,(c,t) in enumerate(circle(24)):
        off=(u*c+v*t)
        b.cylinder(q+a*.013+off*.0308,q+a*.034+off*.0308,.0016,p.brite,6)
        if i in (0,8,16):
            b.cylinder(q+a*.037+off*.028,q+a*.041+off*.028,.0024,p.dot,8)
    for l in (.055,.059,.063):b.ring(q+a*l,a,.0176,.002,p.seal,20,6)

def lead(b,p,path,r):
    pts=rounded(path,.046,6)
    b.tube(pts,r,p.boot,14)
    cumulative=0.
    next_ring=.003
    for a,c in zip(pts,pts[1:]):
        d=(c-a).length
        while next_ring<cumulative+d:
            t=unit(c-a);q=a+(next_ring-cumulative)*t
            b.cylinder(q-t*.001,q+t*.001,r+.0007,p.steel,10)
            next_ring+=.006
        cumulative+=d

def drive_parts(still,moving,p,yaw,tilt):
    """Rebuild the rigid yoke as a fork, turntable and separate pitch clevis."""
    def q(x,y=0,z=0):return Vector((x,y,HUB.z+z))
    base=Batch();rotor=Batch();head=Batch()
    base.cylinder(q(.908),q(.922),.150,p.cast,48)
    base.cylinder(q(.904),q(.908),.13,p.ox,48,.144)
    base.cylinder(q(.898),q(.904),.101,p.cast,48,.108)
    base.ring(q(.907),X,.117,.003,p.washer,48,8)
    for c,t in circle(12):stud(base,p,q(.904,c*.118,t*.118),-X,.0075)
    for s in (-1,1):
        # The fixed forks stop on either side of the yaw journal.
        n=Z*s;z=HUB+n*.084
        base.box(z+X*.063,(.116,.095,.044),p.cast,.008,seg=3)
        base.cylinder(HUB+n*.065,HUB+n*.106,.048,p.cast,38)
        base.cylinder(HUB+n*.106,HUB+n*.111,.044,p.washer,38,.042)
        base.ring(HUB+n*.111,Z,.038,.0024,p.steel,32,8)
        base.cylinder(HUB+n*.111,HUB+n*.121,.028,p.ox,32,.024)
        base.cylinder(HUB+n*.121,HUB+n*.123,.017,p.washer,14)
        for c,t in circle(8):
            stud(base,p,HUB+n*.111+X*(c*.033)+Y*(t*.033),n,.0034)
        for d in (-1,1):
            base.beam(q(.823,d*.033,s*.097),q(.91,d*.046,s*.139),.011,.023,p.cast,.002,hint=Z)
            stud(base,p,q(.883,d*.031,s*.106),n,.005)
        base.cylinder(HUB+n*.059,HUB+n*.065,.044,p.bronze,36)
        base.ring(HUB+n*.062,Z,.044,.0018,p.steel,32,7)
        rotor.cylinder(HUB+n*.044,HUB+n*.055,.034,p.steel,32)
        rotor.cylinder(HUB+n*.055,HUB+n*.0587,.030,p.washer,32)
        rotor.ring(HUB+n*.055,Z,.031,.0017,p.brite,32,6)
        # Rear bridge sockets and two curved, ribbed looms fixed to the housing.
        connector(base,p,q(1.249,s*.31,-.15),-X)
        lead(base,p,[q(1.182,s*.31,-.15),q(1.136,s*.31,-.15),q(1.108,s*.295,-.194),
                     q(1.094,s*.275,-.194),q(1.094,s*.26,-.194)],.012)
        connector(base,p,q(1.094,s*.192,-.194),s*Y)
        for x in (1.017,1.205):
            stud(base,p,q(x,s*.193,-.194),s*Y,.0085)
        for j in range(13):
            x=1.01+.013*j
            base.box(q(x,s*.152,-.23),(.006,.069,.009),p.ox,.0015,seg=1)
        for j in range(10):
            x=.954+.018*j
            base.box(q(x,s*.159),(.006,.019,.081),p.cast,.002,seg=1)
        base.box(q(1.048,s*.174,.003),(.099,.012,.056),p.steel,.004)
        base.box(q(1.048,s*.181,.003),(.082,.003,.042),p.washer,.001)
        for j in range(6):
            base.box(q(1.043,s*.183,.013-j*.004),(.049+.004*(j%3),.00055,.0017),p.ox)
        for d in (-1,1):stud(base,p,q(1.048+d*.036,s*.183,.003),Y*s,.0033)
        # Pitch arms from the moving turntable out to the plate back.
        n=Y*s
        rotor.cylinder(HUB+n*.031,HUB+n*.040,.031,p.ox,32)
        rotor.cylinder(HUB+n*.040,HUB+n*.0447,.026,p.bronze,32)
        head.cylinder(HUB+n*.045,HUB+n*.064,.032,p.cast,32)
        head.cylinder(HUB+n*.064,HUB+n*.067,.028,p.brite,32)
        head.cylinder(HUB+n*.067,HUB+n*.070,.023,p.ox,32)
        head.ring(HUB+n*.070,Y,.019,.0016,p.gold,24,7)
        stud(head,p,HUB+n*.070,n,.0095)
        for c,t in circle(6):
            stud(head,p,HUB+n*.067+X*(c*.025)+Z*(t*.025),n,.0025)
        head.beam(q(.692,s*.054),q(.808,s*.054),.016,.047,p.cast,.004,hint=Z)
        head.beam(q(.706,s*.063),q(.781,s*.063),.003,.022,p.steel,.001,hint=Z)
        for d in (-1,1):
            head.beam(q(.678,s*.109,d*.080),q(.79,s*.055,d*.016),.011,.015,p.washer,.002)
            head.cylinder(q(.664,s*.109,d*.08),q(.685,s*.109,d*.08),.019,p.cast,22)
            stud(head,p,q(.685,s*.109,d*.08),X,.0069)
            stud(head,p,q(.724,s*.064,d*.014),n,.004)
    rotor.box(HUB,(.072,.066,.094),p.ox,.012,seg=3)
    rotor.cylinder(HUB-X*.035,HUB-X*.047,.026,p.steel,24,.023)
    rotor.cylinder(HUB-X*.047,HUB-X*.05,.017,p.brite,16)
    for x,end,r,ma in [
        (.664,.672,.091,p.cast),(.672,.679,.084,p.washer),(.679,.702,.072,p.cast),
        (.702,.709,.043,p.ox),(.709,.721,.031,p.steel),(.721,.727,.025,p.gold)]:
        head.cylinder(q(x),q(end),r,ma,40)
    for c,t in circle(12):stud(head,p,q(.679,c*.078,t*.078),X,.005)
    base.finish('Nose • fork, indexed plugs and ribbed looms',still)
    attach(rotor.finish('Nose • weather turntable and trunnions',moving),yaw,HUB)
    attach(head.finish('Nose • weather tilt clevis and backplate',moving),tilt,HUB)

def weather(root,source,drive,remove,p):
    still=collection('Nose   03   Antenna drive and plugs',root)
    moving=collection('Nose   04   Weather antenna',root)
    yaw=axis(moving,'weather sweep',HUB)
    tilt=attach(axis(moving,'weather tilt',HUB),yaw,HUB)
    drive(yaw,'rotation_euler',2,'Weather antenna',f'{SWEEP:.12f}*sin({tau:.13f}*u)')
    drive(tilt,'rotation_euler',1,'Weather tilt',f'{TILT:.12f}*sin({tau:.13f}*u)')
    plate='EQ • scalloped ivory weather array'
    yoke='EQ • weather array pedestal and cast yoke'
    ref=source[plate]
    attach(duplicate(ref,'scalloped ivory weather array',moving,ref.data),tilt,HUB)
    remove[plate]=None
    # Keep the original mounting stack, two lower boxes and bulkhead plugs.
    remove[yoke]=subset(source[yoke],'weather pedestal and drive housings',still,
                        lambda f:any(v.co.x<.9 for v in f.verts),keep=False)
    drive_parts(still,moving,p,yaw,tilt)

def build(scene,root,source,drive):
    p=finishes()
    remove={}
    still=collection('Nose   01   Fixed shoulder and sockets',root)
    moving=collection('Nose   02   Lift-away radome',root)
    cradle=axis(moving,'exploded view carrier',CENTRE)
    # First clear the aircraft axially, then present the inside of the
    # detached cover. No unsupported hinge or stay is implied.
    drive(cradle,'location',0,'Radome','1.27-3.13*u')
    drive(cradle,'location',1,'Radome','1.14*(1-cos(3.14159265359*max(0,(u-.35)/.65)))')
    drive(cradle,'rotation_euler',2,'Radome','-.97738438112*(1-cos(3.14159265359*max(0,(u-.43)/.57)))')
    edges={}
    for s,side,title,suffix in SIDES:
        key=title+' • Cut skin'
        remove[key],edges[s]=divide(source[key],side,still,moving,p)
        key='Radome • apex'+suffix
        cap(source[key],side,moving,p)
        remove[key]=None
        key='Air data probes • bonding strips • access panels'+suffix
        ob=source[key]
        def tape(f):
            return ob.data.materials[f.material_index].name.startswith('Skin lap') and f.verts[0].co.x<1.38
        remove[key]=subset(ob,side+' • fixed probes and panel markings',still,tape,False)
        subset(ob,side+' • external bonding strips',moving,tape)
        # Replace the cropped internal bands with full-circumference returns.
        remove['EQ '+side+' • dielectric shell edge strips']=None
        remove['EQ '+side+' • stepped rebate, seal & collar bushings']=None
    edge=np.vstack([edges[1][:-1],edges[-1][:0:-1]])
    ring_obj=rims(still,moving,edge,p)
    remove['EQ LH • stepped rebate, seal & collar bushings']=ring_obj
    bolts(still,moving,p)
    bonds(moving,p)
    upper_wall(still,p,source['EQ • sloped front wall, pressed returns and lower cover'])
    for o in moving.objects:
        if o!=cradle:attach(o,cradle,CENTRE)
    weather(root,source,drive,remove,p)
    assert set(remove)<=set(source)
    return remove
