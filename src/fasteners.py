"""Fuselage skin stitching. Shallow painted heads snap to the tessellated skin.
Station locations are drawing-derived. Fastening pitch and detail are illustrative.
"""
from studio import *
from section import *
from outlines import *
from airframe import station,FOREHEAD
from mathutils.bvhtree import BVHTree

def make(s,side):
    skin=bpy.data.objects[side+' • Cut skin']
    col=collection(side+' • Flush fasteners',skin.users_collection[0])
    me=skin.data
    V=np.empty((len(me.vertices),3),np.float32)
    I=np.empty((len(me.loop_triangles),3),np.int32)
    palette=np.empty(len(me.polygons),np.int32)
    me.vertices.foreach_get("co",V.ravel())
    me.loop_triangles.foreach_get("vertices",I.ravel())
    me.polygons.foreach_get("material_index",palette)
    tree=BVHTree.FromPolygons(V.tolist(),I.tolist(),all_triangles=True)
    colors=[mat('Fastener • Painted pearl','eaedf0',.294,.112,coat=.25),
            mat('Fastener • Bevel','d2d7dc',.378,.22),
            mat('Fastener • Blue','062043',.307,.109,coat=.22),
            mat('Fastener • Blue bevel','123155',.451,.234)]
    heads=[];occupied=set()
    def snap(p,r=.0047):
        # The nearest triangle also identifies the correct livery colour.
        hit,n,i,dist=tree.find_nearest(p,.014)
        if hit is None:return
        x,y,z=hit
        if abs(y)<.025:return
        if n.dot(Vector((0,y,z-section(x)[3])))<0:n=-n
        key=(round(x*47),round(y*47),round(z*47))
        if key in occupied:return
        occupied.add(key)
        heads.append((tuple(hit),tuple(n),int(palette[i]),r))
    def assembly(label):
        if not heads:return
        x,n,finish,r=zip(*heads)
        x=np.array(x);n=np.array(n)
        finish=np.asarray(finish,dtype=np.int32);r=np.array(r)
        # 8-sided ring with a slightly recessed centre. Tangents are local
        # and share the parent skin's normal to within one triangle.
        tangent=np.cross(np.array([1.,0.,0.]),n)
        tangent=tangent/np.maximum(np.linalg.norm(tangent,axis=1)[:,None],1.e-8)
        cross=np.cross(n,tangent)
        steps=8
        angles=np.arange(steps)*tau/steps
        delta=tangent[:,None,:]*np.cos(angles)[None,:,None]+cross[:,None,:]*np.sin(angles)[None,:,None]
        delta*=r[:,None,None]
        def ring(q,h):return x[:,None,:]+h*n[:,None,:]+delta*q
        v=np.concatenate([ring(1.,.000248),ring(.84,.000515)],axis=1).reshape(-1,3)
        f=[];indices=[]
        for j in range(steps):
            k=(j+1)%steps
            f.extend([[j,k,k+steps],[j,k+steps,j+steps]])
            indices.extend([1,1])
        for j in range(1,steps-1):
            f.append([steps,steps+j,steps+j+1]);indices.append(0)
        f=(np.array(f)[None,:,:]+np.arange(len(heads))[:,None,None]*2*steps).reshape(-1,3)
        idx=(np.asarray(indices)[None,:]+2*finish[:,None]).reshape(-1)
        ob=mesh(side+' • '+label,v,f,col,colors,False,idx,all_tri=True)
        ob['Painted fasteners']=len(heads)
        heads.clear()
    # Discontinuities in the shell, along with a small edge distance.
    holes=[[(x,6.18 if deck=='M' else 8.951,.194,.257) for x in windows(deck)] for deck in ('M','U')]
    holes=holes[0]+holes[1]
    for deck,ls in [('M',MD),('U',UD)]:
        for i in range(len(ls)):
            x,z,w,h=door(deck,i);holes.append((x,z,w*.5+.101,h*.5+.086))
    if s==1:
        holes.extend([(x,z+h*.5,w*.5+.063,h*.5+(.151 if x>50 else .075)) for x,z,w,h in CARGO])
    holes.extend([(2.83,7.128,1.08,.531),(3.04,5.60,.439,.357)])
    def ring(x,double=False):
        w,lo,hi,mid=section(x)
        h=(hi-lo)*.5
        a=pi*(w+h)/2
        n=round(a/(.049 if double else .063))
        nearby=[(zc,height) for xc,zc,width,height in holes if abs(xc-x)<width]
        for j in range(n):
            t=pi*((j+.5)/n-.5)
            p=point(x,t,s)
            if any(abs(p[2]-z)<d for z,d in nearby):continue
            snap(p,.0051 if double else .0045)
    for k,mm in FOREHEAD:ring((mm-7330)/1000)
    assembly('Forward crown and cheek rivets')
    for fr in range(17,98):
        ring(station(fr)-.018)
        if fr in [19,30,38,42,44,56,59,61,73,81,91,95,97]:ring(station(fr)+.014,True)
        if fr in (35,58,79,97):assembly('Frame fasteners to FR '+str(fr))
    for x in np.linspace(57.7,66.242,16):ring(x)
    assembly('Tail cone and APU shroud rivets')
    # Rows parallel to the visible longitudinal skin splices.
    for z in [4.925,7.544,9.578]:
        pairs=([(5,10),(10.2,45.5),(45.62,53)] if z<5 else [(20.9,39.55),(41.1,48.37)] if z<8 else [(13.2,20.2),(21.72,39.45),(41.11,48.37),(50.05,53.42)])
        for xa,xb in pairs:
            if z<5 and s==1:continue
            for sign in (-1,1):
                for x in np.arange(xa+.051+.012*sign,xb-.029,.066):
                    if any(abs(z-hz)<height+.018 and abs(x-hx)<width for hx,hz,width,height in holes):continue
                    snap(at_z(x,z+sign*.027,s),.0042)
    assembly('Lapped panel joints')
    for tag,i,uv in openings(s):
        if tag=='wind':continue
        outline=np.array([point(float(x),float(t),s) for x,t in uv])
        centre=outline.mean(0)
        iswindow=tag.endswith('window')
        dist=.031 if iswindow else .037
        # Local surface normal to the developed edge. The inner and outer
        # rows are staggered around every exit and freight aperture.
        direction=np.roll(outline,-1,axis=0)-np.roll(outline,1,axis=0)
        off=outline-centre
        off-=np.sum(direction*off,axis=1)[:,None]*direction/np.maximum(1.e-10,np.sum(direction**2,axis=1))[:,None]
        off/=np.maximum(1.e-10,np.linalg.norm(off,axis=1))[:,None]
        for k,d in enumerate([dist] if iswindow else [dist,dist+.027]):
            border=outline+off*d
            border=np.concatenate([border,border[:1]])
            t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(border,axis=0),axis=1))]
            tt=np.linspace(.021*k,t[-1]+.021*k,max(4,round(t[-1]/(.045 if iswindow else .058))),endpoint=False)
            for p in np.array([np.interp(tt,t,col) for col in border.T]).T:snap(p,.0043 if iswindow else .0052)
    assembly('Aperture surrounds and doublers')

def build():
    for s,where in [(-1,'Port'),(1,'Starboard')]:make(s,where)

