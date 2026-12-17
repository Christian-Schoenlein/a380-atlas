"""Shared lightweight surface and hardware library for the A380 study."""
import bpy, math, mathutils, os
from mathutils import Vector,Matrix,Euler
from math import *
from pathlib import Path
import numpy as np
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[1]
ASSET=ROOT/'assets'
def collection(name,parent=None):
    if isinstance(parent,str):parent=bpy.data.collections[parent]
    new=bpy.data.collections.new(name)
    (parent if parent is not None else bpy.context.scene.collection).children.link(new)
    return new

def srgb(code):
    if not isinstance(code,str):return tuple(code)[:3]
    s=code.strip('#')
    f=lambda t:t/12.92 if t<=.04045 else ((t+.055)/1.055)**2.4
    return tuple(f(int(s[k:k+2],16)/255) for k in (0,2,4))
def mat(name,c,r=.42,m=0,emit=0,coat=0,noise=None,sheen=0):
    exist=bpy.data.materials.get(name)
    if exist:return exist
    ma=bpy.data.materials.new(name);ma.use_nodes=True
    ma.diffuse_color=(*srgb(c),1)
    ma.roughness=r;ma.metallic=m
    tree=ma.node_tree; nodes=tree.nodes; bs=nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=ma.diffuse_color
    bs.inputs['Roughness'].default_value=r
    bs.inputs['Metallic'].default_value=m
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=r*.64
    bs.inputs['Sheen Weight'].default_value=sheen
    if emit:
        bs.inputs['Emission Color'].default_value=ma.diffuse_color
        bs.inputs['Emission Strength'].default_value=emit
    if noise:
        scale,strength,dist,*other=noise
        tx=nodes.new("ShaderNodeTexCoord");tx.location=(-900,0)
        n=nodes.new('ShaderNodeTexNoise');n.location=(-690,0)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=2.8
        tree.links.new(tx.outputs['Object'],n.inputs['Vector'])
        bump=nodes.new('ShaderNodeBump');bump.location=(-225,-245)
        bump.inputs['Strength'].default_value=strength
        bump.inputs['Distance'].default_value=dist
        tree.links.new(n.outputs['Fac'],bump.inputs['Height'])
        tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
        if other:
            ramp=nodes.new('ShaderNodeValToRGB'); ramp.location=(-430,95)
            for i,t in enumerate([1-other[0],1+other[0]]):
                ramp.color_ramp.elements[i].color=(*[min(1,v*t) for v in ma.diffuse_color[:3]],1)
                ramp.color_ramp.elements[i].position=.2+.6*i
            tree.links.new(n.outputs['Fac'],ramp.inputs['Fac'])
            tree.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    return ma

def imgmat(name,img,base='ffffff',rough=.38,metal=0,emit=0):
    if bpy.data.materials.get(name):return bpy.data.materials[name]
    ma=mat(name,base,rough,metal,emit=emit)
    nt=ma.node_tree
    tex=nt.nodes.new("ShaderNodeTexImage")
    tex.location=(-480,160);tex.image=bpy.data.images.load(str(img),check_existing=True)
    bs=nt.nodes.get("Principled BSDF")
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if emit:nt.links.new(tex.outputs['Color'],bs.inputs['Emission Color'])
    return ma
def glazing(name,colour,opacity=.24):
    if bpy.data.materials.get(name):return bpy.data.materials[name]
    ma=mat(name,colour,.097,.38,coat=.33)
    nt=ma.node_tree
    bs=nt.nodes.get('Principled BSDF')
    # A thin laminate, modelled as optical thickness to avoid black stacked
    # refraction paths when looking in through either layer of the fuselage.
    nt.nodes["Material Output"].location=(680,200)
    tr=nt.nodes.new('ShaderNodeBsdfTransparent');tr.location=(-220,-205)
    tr.inputs['Color'].default_value=(.85,.94,.98,1.)
    fres=nt.nodes.new('ShaderNodeLayerWeight');fres.location=(-690,-45)
    fres.inputs['Blend'].default_value=.32
    calc=nt.nodes.new('ShaderNodeMath');calc.location=(-445,40);calc.operation='MULTIPLY_ADD'
    calc.inputs[1].default_value=1-opacity;calc.inputs[2].default_value=opacity
    nt.links.new(fres.outputs['Facing'],calc.inputs[0])
    mx=nt.nodes.new('ShaderNodeMixShader');mx.location=(390,200)
    nt.links.new(calc.outputs[0],mx.inputs[0]);nt.links.new(tr.outputs[0],mx.inputs[1]);nt.links.new(bs.outputs[0],mx.inputs[2])
    nt.links.new(mx.outputs[0],nt.nodes['Material Output'].inputs[0])
    ma.diffuse_color=(*srgb(colour),.54)
    return ma

class Paint:pass
P=Paint()
def paint():
    P.white=mat('Airframe • Porcelain white','f2f4f6',.245,.048,coat=.34,noise=(105,.055,.00028))
    P.white2=mat('Airframe • Composite panel','e8ebee',.29,.033,coat=.31)
    P.blue=mat('Airframe • Deep navy','001b41',.237,.066,coat=.42)
    P.bluelight=mat('Airframe • Blue access panel','062249',.27,.064,coat=.38)
    P.al=mat('Brushed alloy','acb7bd',.312,.79,noise=(205,.13,.00015))
    P.nickel=mat('Nickel leading edge','cfd6dd',.247,.805,coat=.18)
    P.dark=mat('Deep recess','121921',.49,.18)
    P.gloss=mat('Gloss graphite','18232c',.16,.52)
    P.gasket=mat('EPDM gaskets','232b31',.58,.04)
    P.trim=mat('Anodised titanium','63727f',.34,.72)
    P.ink=mat('Marking • Placard grey','394755',.391,.12)
    P.seam=mat('Skin joints','81909f',.39,.18)
    P.subtle=mat('Skin lap','b9c3cf',.335,.18)
    P.rivet=mat('Flush fasteners','b6c1cb',.30,.52)
    P.red=mat('Safety red','c52431',.34,.06)
    P.yellow=mat('Lufthansa yellow','ffc51a',.315,.04)
    P.green=mat('Sea green','006858',.38,.066)
    P.lamp=mat('Lamp • Quartz','ffeed2',.18,.08,emit=3)
    P.glass=glazing('Acrylic • Double glazing','254059',.25)
    P.screen=glazing('Heated flight deck windshield','153743',.246)
    P.liner=mat('Cabin • Oyster white','e9e6dd',.38,.01,coat=.088,noise=(360,.05,.00035))
    P.wall=mat('Cabin • Warm grey','cfcbc2',.40,.01,noise=(280,.09,.00055))
    P.sill=mat('Cabin • Shadow grey','a2a3a2',.40,.02)
    P.cove=mat('Cabin • Light guide','ffefd5',.31,emit=3.0)
    P.satin=mat('Cabin • Satin insert','928977',.271,.53)
    P.wing=mat('Wing • BAC grey','c4cbd0',.332,.218,coat=.18)
    P.wing2=mat('Wing • Corogard','99a3ae',.42,.412,noise=(83,.13,.00044))
    P.wing3=mat('Wing • Movable surface','cdd2d7',.38,.156)
    P.stringer=mat('Aluminium • Primer','8a9b88',.496,.39)
    P.cut=mat('Section • Safety orange','ed8032',.345,.305)
    return P

def mesh(name,verts,faces,col,mats=(),smooth=True,indices=None,uv=None,normals=None,all_tri=False):
    me=bpy.data.meshes.new(name)
    if all_tri:
        v=np.asarray(verts,dtype=np.float32);f=np.ascontiguousarray(faces,dtype=np.int32)
        me.vertices.add(len(v));me.vertices.foreach_set('co',v.ravel())
        me.loops.add(f.size);me.loops.foreach_set('vertex_index',f.ravel())
        me.polygons.add(len(f));me.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype=np.int32))
        me.update(calc_edges=True)
    else:
        me.from_pydata(verts,[],faces);me.update()
    if hasattr(mats,'node_tree'):mats=[mats]
    for ma in mats:me.materials.append(ma)
    if indices is not None:
        me.polygons.foreach_set('material_index',np.asarray(indices,dtype=np.int32))
    if type(smooth)==bool:smooth=np.full(len(me.polygons),smooth,dtype=bool)
    me.polygons.foreach_set('use_smooth',np.asarray(smooth,dtype=bool))
    if uv is not None:
        uvl=me.uv_layers.new(name='Surface')
        uvl.data.foreach_set('uv',np.asarray(uv,dtype=np.float32).reshape(-1))
    if normals is not None:me.normals_split_custom_set_from_vertices(normals)
    obj=bpy.data.objects.new(name,me);col.objects.link(obj)
    return obj

def copy(ob,name,col,loc=(0,0,0),rot=None):
    c=bpy.data.objects.new(name,ob.data)
    c.location=loc
    if rot is not None:c.rotation_euler=rot
    col.objects.link(c)
    return c

def unit(p):
    u=Vector(p)
    if u.length>1e-12:u.normalize()
    return u

def frame(direction,hint=None):
    axis=unit(direction)
    if hint is None:hint=(0.,0.,1.) if abs(axis.z)<.92 else (0.,1.,0.)
    a=unit(Vector(hint).cross(axis));b=axis.cross(a)
    return a,b,axis

@lru_cache(maxsize=256)
def circle(n):return [(cos(i*2*pi/n),sin(i*2*pi/n)) for i in range(n)]
@lru_cache(maxsize=1024)
def fillet_cube(dim,r,seg):
    # Six offset grids meeting around a filleted orthotope. Corner normals
    # are continuous, including where radii blend into a planar face.
    h=[v*.5 for v in dim];r=min(r,min(h)*.998)
    a=[d-r for d in h]
    grid=[]
    for i in range(3):
        q=[a[i]+r*tan(pi*k/(4*seg)) for k in range(seg+1)]
        grid.append([-v for v in q[::-1]]+q)
    points=[];faces=[];lookup={}
    for i in range(3):
        u=(i+1)%3;v=(i+2)%3
        for sign in (-1,1):
            ids=[]
            for b in grid[v]:
                row=[]
                for c in grid[u]:
                    p=[0.,0.,0.];p[i]=h[i]*sign;p[u]=c;p[v]=b
                    key=tuple(round(vv,7) for vv in p)
                    if key not in lookup:
                        cl=[min(d,max(-d,w)) for d,w in zip(a,p)]
                        off=Vector(p)-Vector(cl);off.normalize()
                        point=tuple(Vector(cl)+off*r)
                        lookup[key]=len(points);points.append(point)
                    row.append(lookup[key])
                ids.append(row)
            for j in range(len(ids)-1):
                for k in range(len(ids[0])-1):
                    face=[ids[j][k],ids[j][k+1],ids[j+1][k+1],ids[j+1][k]]
                    faces.append(face if sign==1 else face[::-1])
    return points,faces

_cube=(((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)),
       ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)))

class Batch:
    """One named, editable mesh with material slots. All dimensions in metres."""
    def __init__(self):
        self.v=[];self.f=[];self.s=[];self.i=[];self.mats=[];self.ids={};self.uvs={}
    def mid(self,m):
        if m not in self.ids:self.ids[m]=len(self.mats);self.mats.append(m)
        return self.ids[m]
    def face(self,ids,m,s=False,rev=False,uv=None):
        if uv is not None:self.uvs[len(self.f)]=uv[::-1] if rev else uv
        self.f.append(ids[::-1] if rev else ids);self.i.append(self.mid(m));self.s.append(s)
    def poly(self,arr,m,s=False,rev=False,uv=None):
        i=len(self.v);self.v.extend(arr);self.face(tuple(range(i,len(self.v))),m,s,rev,uv)
    def add(self,verts,faces,m,s=True,rev=False):
        i=len(self.v)
        self.v.extend(verts);self.f.extend(tuple(i+j for j in (f[::-1] if rev else f)) for f in faces)
        self.i.extend([self.mid(m)]*len(faces));self.s.extend([s]*len(faces))
    def grid(self,rows,m,closed=False,wrap=False,s=True,rev=False,cap=False):
        n=len(rows);l=len(rows[0]);start=len(self.v)
        if n<2 or l<2:return
        for row in rows:self.v.extend(row)
        f=self.face
        for i in range(n if wrap else n-1):
            a=start+i*l;b=start+((i+1)%n)*l
            for j in range(l if closed else l-1):
                j2=(j+1)%l
                f((a+j,a+j2,b+j2,b+j),m(i,j) if callable(m) else m,s,rev)
        if cap:
            f(tuple(range(start,start+l)),m(0,0) if callable(m) else m,False,not rev); f(tuple(range(start+(n-1)*l,start+n*l)),m(n-2,0) if callable(m) else m,False,rev)
    def box(self,p,d,m,r=0,rot=None,seg=2):
        if r>0:
            pts,fs=fillet_cube(tuple(d),r,seg)
        else:
            pts=[tuple(v*h*.5 for v,h in zip(q,d)) for q in _cube[0]];fs=_cube[1]
        if rot is not None:
            R=rot if isinstance(rot,Matrix) else Euler(rot).to_matrix()
            c=Vector(p)
            verts=[tuple(c+R@Vector(u)) for u in pts]
        else:
            x,y,z=p;verts=[(x+a,y+b,z+c) for a,b,c in pts]
        self.add(verts,fs,m,r>0)
    def beam(self,a,b,width,height,m,r=0,hint=None):
        c=Vector(a);d=Vector(b);u,v,w=frame(d-c,hint)
        self.box((c+d)*.5,(width,height,(d-c).length),m,r,Matrix([u,v,w]).transposed())
    def cylinder(self,a,b,r,m,n=16,r2=None,cap=True):
        a,b=Vector(a),Vector(b)
        if (b-a).length<1e-7:return
        u,v,w=frame(b-a);circlevec=[u*c+v*s for c,s in circle(n)]
        ring0=[tuple(a+q*r) for q in circlevec]
        ring1=[tuple(b+q*(r if r2 is None else r2)) for q in circlevec]
        self.grid([ring0,ring1],m,True,cap=cap)
    def ball(self,p,d,m,n=16,ny=9,rot=None):
        rows=[]
        R=rot if rot is None or isinstance(rot,Matrix) else Euler(rot).to_matrix()
        for j in range(ny+1):
            a=pi*(j/ny-.5)*.995
            row=[]
            for c,s in circle(n):
                q=(c*cos(a)*d[0],s*cos(a)*d[1],sin(a)*d[2])
                if R is not None:q=R@Vector(q)
                row.append((p[0]+q[0],p[1]+q[1],p[2]+q[2]))
            rows.append(row)
        self.grid(rows,m,True,cap=True)
    def tube(self,pts,r,m,n=8,loop=False,cap=True):
        # Rotation minimizing local frames for long bent conduits.
        pts=[Vector(p) for p in pts]; nn=len(pts)
        if nn<2:return
        rows=[];u=None
        for j,p in enumerate(pts):
            prev=pts[(j-1)%nn] if j>0 or loop else p
            nxt=pts[(j+1)%nn] if j+1<nn or loop else p
            w=(nxt-prev).normalized()
            if u is None or abs(w.dot(u))>.955:u=frame(w)[0]
            else:u=(u-w*w.dot(u)).normalized()
            v=w.cross(u)
            rr=r[j] if not isinstance(r,(float,int)) else r
            rows.append([tuple(p+(u*c+v*s)*rr) for c,s in circle(n)])
        self.grid(rows,m,True,loop,cap=cap and not loop)
    def ring(self,p,axis,r,rt,m,n=32,sub=7):
        a,b,w=frame(axis)
        o=Vector(p)
        rows=[]
        for i,j in circle(n):
            off=(a*i+b*j)
            rows.append([tuple(o+off*(r+c*rt)+w*(s*rt)) for c,s in circle(sub)])
        self.grid(rows,m,True,True,rev=True)
    def finish(self,name,col,move=None):
        if not self.f:return None
        uv=None
        if self.uvs:
            uv=[uv for i,f in enumerate(self.f) for uv in self.uvs.get(i,[(0.,0.)]*len(f))]
        ob=mesh(name,self.v,self.f,col,self.mats,self.s,self.i,uv)
        if move is not None:ob.location=move
        return ob

def area(name,where,target,size,energy,col,color=(1,1,1),rect=None):
    data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.color=color
    data.shape='DISK' if rect is None else 'RECTANGLE';data.size=size
    if rect is not None:data.size_y=rect
    ob=bpy.data.objects.new(name,data);col.objects.link(ob)
    ob.location=where;ob.rotation_euler=(Vector(target)-Vector(where)).to_track_quat('-Z','Y').to_euler()
    return ob

