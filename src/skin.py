"""Fuselage, framed pressure glazing, door leaves and skin detail."""
from studio import *
from outlines import *
from mathutils import Vector,Matrix
from itertools import chain
import json
_STENCILS=json.loads((ASSET/'markings/uv.json').read_text())
def stencil(b,key,s,x,z,w,h,offset=.003,inside=False):
    """UV printed plates, carried on the local double curvature of the fuselage."""
    a,d,c,e=_STENCILS[key]
    ma=imgmat('Airframe • Service stencils',ASSET/'markings/placards.png','f1f0eb',.415,.035)
    u=1 if (s>0)==inside else -1
    cols=max(1,ceil(w/.047));rows=max(1,ceil(h/.034))
    for j in range(rows):
        for i in range(cols):
            xy=[(i/cols,j/rows),((i+1)/cols,j/rows),((i+1)/cols,(j+1)/rows),(i/cols,(j+1)/rows)]
            pts=[at_z(x+u*(f-.5)*w,z+(g-.5)*h,s,-offset if inside else offset) for f,g in xy]
            b.poly(pts,ma,True,uv=[(mix(a,c,f),mix(d,e,g)) for f,g in xy])
def plugged(deck,x):
    return (16.71<x<20 or 22.50<x<22.6) if deck=='U' else 17.86<x<19.76

def navy(x,z):
    return min(x-(49.48+.38*(z-3)+.048*(z-3)**2),65.72-.11*(z-8.3)-x)
def ink(x,z):return P.blue if navy(x,z)>0 else P.white
def laminate(v,n,f):
    """Split only the faces straddling a livery boundary, so paint lies flush."""
    d=np.minimum(v[:,0]-(49.48+.38*(v[:,2]-3)+.048*(v[:,2]-3)**2),65.72-.11*(v[:,2]-8.3)-v[:,0])
    mask=d>=0
    q=mask[f].sum(1)
    cuts=f[(q!=0)&(q!=3)]
    result=[f[q==0].tolist(),f[q==3].tolist()]
    verts=v.tolist();normals=n.tolist();boundary={}
    for face in cuts:
        for keep in range(2):
            ring=[]
            for j,a in enumerate(face):
                b=face[(j+1)%3]
                if mask[a]==bool(keep):ring.append(a)
                if mask[a]!=mask[b]:
                    key=(min(a,b),max(a,b))
                    if key not in boundary:
                        u=d[a]/(d[a]-d[b]);p=v[a]+u*(v[b]-v[a]);m=n[a]+u*(n[b]-n[a])
                        boundary[key]=len(verts)
                        verts.append(p);normals.append(m/np.linalg.norm(m))
                    ring.append(boundary[key])
            result[keep].extend((ring[0],ring[j],ring[j+1]) for j in range(1,len(ring)-1))
    return verts,normals,result[0]+result[1],[0]*len(result[0])+[1]*len(result[1])

def lpos(x,t,s,depth=0):
    x,y,z=point(x,t,s)
    if depth:
        # Keep the inner window trim aligned in X and Z through the reveal.
        y-=s*depth*min(1.0,cos(t)*1.6)
        z-=depth*.88*max(0.,abs(sin(t))-.7)/.3*(1 if t>0 else -1)
    return x,y,z
def lining(x,t,s):
    # The inward-rising bulk door needs a splayed header. Stretch the upper
    # edge of the liner opening and ease that rebate back into the sidewall.
    if s==1 and 50.25<x<51.93 and t<0:
        z=point(x,t,s)[2]
        dz=z-hatch_height(x)
        if 3.53<dz<4.64:
            f=(1-trans(.57,.84,abs(x-51.09)))*trans(3.53,3.8,dz)*(1-trans(3.87,4.64,dz))
            t=angle(x,z+.147*f)
    return lpos(x,t,s,.182)
def contour3(uv,s,depth=0,scale=1,center=None):
    if scale!=1:
        if center is None:center=np.mean(uv,axis=0)
        uv=center+(uv-center)*scale
    return [lpos(float(x),float(t),s,depth) for x,t in uv]
def orientation(uv):
    arr=np.array(uv)
    return np.sum(arr[:,0]*np.roll(arr[:,1],-1)-np.roll(arr[:,0],-1)*arr[:,1])>0
def skinpatch(b,uv,s,mat,depth=0,scale=1,divisions=5,inside=False,center=None):
    if center is None:center=np.mean(uv,axis=0)
    rows=[contour3(uv,s,depth,k*scale/divisions,center) for k in range(divisions,0,-1)]
    rev=(orientation(uv)==(s>0))^inside
    # row vectors follow the perimeter, second vector is inward.
    if divisions>1:b.grid(rows,mat,True,rev=rev)
    b.poly(rows[-1],mat,True,rev=rev)
def line(b,uv,s,d,m,r=.006,n=7,loop=True):
    b.tube(contour3(uv,s,d),r,m,n,loop)
def rect(b,s,x,z,w,h,m,o=.003,r=None,depth=2):
    if r is None:r=min(w,h)*.15
    p=to_domain(box_contour(x,z,w,h,r,n=4,pitch=.06))
    skinpatch(b,p,s,m,-o,divisions=depth)
    return p
def disc(b,s,x,z,rx,rz,m,o=.005,n=28):
    p=to_domain([(x+rx*c,z+rz*t) for c,t in circle(n)])
    skinpatch(b,p,s,m,-o,divisions=2)
    return p
def fus_mark(name,col,key,func,ma,rev=False):
    data=np.load(ASSET/'formed'/(key+'.npz'))
    vs=[func(float(a),float(b)) for a,b in data['v']]
    return mesh(name,vs,data['f'][:,::-1] if rev else data['f'],col,[ma],True,all_tri=True)
def stamp(col,key,s,x,z,mat,width=1,height=1,offset=.0038):
    return fus_mark(key.upper()+' · '+('L' if s<0 else 'R'),col,key,
        lambda a,b:at_z(x-s*a*width,z+b*height,s,offset),mat)

def joint_skin(name,col,verts,faces,mats,indices,normals,clearance):
    import joints
    a=Batch()
    a.v=verts;a.f=faces;a.s=[True]*len(faces);a.i=indices
    normals=joints.trim(a,lambda x,y,z:joints.roots(x,y,z,clearance),normals)
    f=[];mid=[]
    for t,i in zip(a.f,a.i):
        f.append(t[:3]);mid.append(i)
        if len(t)==4:
            f.append((t[0],t[2],t[3]));mid.append(i)
    return mesh(name,a.v,f,col,mats,True,mid,all_tri=True,normals=normals)

def hull(col,liner,s):
    data=np.load(ASSET/'formed'/('shell%d.npz'%s))
    v=data['verts'];n=data['normals'];f=data['faces']
    verts,normals,faces,i=laminate(v,n,f)
    ob=joint_skin('Port • Cut skin' if s<0 else 'Starboard • Cut skin',col,verts,faces,[P.white,P.blue],i,normals,-.038)
    ob['construction']='Lofted X stations • matched die cuts • split surface livery'
    # Real continuous lining, perforated on the exact same boundary loops.
    inn=np.array([lining(float(x),float(t),s) for x,t in data['domain']])
    # Flight deck has its own trim. Carry the liners as far as the pressure bulkheads.
    mx=inn[f,0].mean(1)
    sel=(mx>5.47)&(mx<56.6)
    if np.any(sel):
        ii=(inn[f[sel],2].mean(1)<4.95).astype(np.int32)
        ids,idx=np.unique(f[sel][:,::-1].ravel(),return_inverse=True)
        joint_skin('One-piece cabin return • '+('LH' if s<0 else 'RH'),liner,inn[ids].tolist(),idx.reshape(-1,3).tolist(),[P.liner,P.wall],ii,(-n[ids]).tolist(),.044)
    # Spherical nose cap, seams match the sampled silhouette.
    b=Batch()
    rows=[[point(.045*(1-j/13)**2,t,s) for t in np.linspace(-pi/2,pi/2,165)] for j in range(13)]
    b.grid(rows,P.white,False,rev=s>0)
    for j in range(164):b.poly([rows[-1][j],rows[-1][j+1],(0,0,4.78442)],P.white,True,rev=s>0)
    b.finish('Radome • apex',col)

def windshield(col,s,ol):
    b=Batch();gl=Batch();hardware=Batch()
    for name,i,uv in ol:
        if name!='wind':continue
        middle=np.mean(uv,axis=0)
        def arr(sc,dep):
            return contour3(uv,s,dep,sc,middle)
        rev=orientation(uv)==(s>0)
        rows=[arr(1.03,-.0009),arr(1,-.002),arr(.964,-.0048),arr(.93,.006),arr(.895,.012),arr(.881,.017),arr(.866,.063)]
        b.grid(rows,lambda j,k:[P.al,P.gasket,P.trim,P.gasket,P.dark,P.gloss][j],True,rev=rev)
        b.grid([rows[-1],arr(.925,.105),arr(1.078,.14)],P.trim,True,rev=rev)
        b.tube(arr(.993,-.003),.007,P.dark,8,True)
        b.tube(arr(.931,.003),.005,P.nickel,8,True)
        b.tube(arr(1.04,.141),.016,P.gasket,9,True)
        skinpatch(gl,uv,s,P.screen,.014,.898,10)
        # Countersunk titanium glazing bolts.
        for j in range(1,len(uv),5):
            loc=arr(.971,-.006)[j]
            hardware.ball(loc,(.0056,.0056,.0056),P.rivet,8,4)
        if i==0:
            # Windscreen wipers run along the lower edge of the windshield.
            rr=[]
            for x,y in [(1.908,.091),(2.015,.296),(2.144,.56),(2.285,.817)]:
                rr.append((x-.016,s*y,surface(x,y)+.019))
            hardware.tube(rr,.012,P.gasket,9)
            base=(2.59,s*1.479,surface(2.59,1.479)+.025)
            hanger=(2.206,s*.648,surface(2.206,.648)+.044)
            hardware.tube([base,(2.405,s*1.1,surface(2.405,1.1)+.059),hanger,(rr[2][0],rr[2][1],rr[2][2]+.005)],.014,P.gloss,8)
            hardware.ball(base,(.058,.048,.045),P.trim)
    b.finish('Windshield • bonded frames & inner reveal',col)
    gl.finish('Windshield • laminated panes',col)
    hardware.finish('Windshield • fasteners and wiper linkage',col)

def passenger_glass(col,liner,s,ol,deck):
    glass=Batch();inner=Batch();outer=Batch();fix=Batch()
    for name,i,uv in ol:
        if name!=deck+' window':continue
        mid=np.mean(uv,axis=0)
        def arr(sc,dep):return contour3(uv,s,dep,sc,mid)
        rev=orientation(uv)==(s>0)
        if plugged(deck,float(mid[0])):
            outer.grid([arr(1.068,-.0006),arr(1,-.002),arr(.95,.004),arr(.908,.006)],lambda j,k:[P.seam,P.trim,P.white2][j],True,rev=rev)
            skinpatch(outer,uv,s,P.white,.005,.914,4)
            skinpatch(inner,uv,s,P.liner,.183,1.05,4,True)
            continue
        outer.grid([arr(1.068,-.0006),arr(1,-.002),arr(.95,.004),arr(.907,.018),arr(.873,.024),arr(.86,.047)],
            lambda j,k:[P.seam,P.nickel,P.gasket,P.gloss,P.dark][j],True,rev=rev)
        outer.tube(arr(.972,-.004),.0033,P.trim,6,True)
        skinpatch(glass,uv,s,P.glass,.02,.913,3)
        inner.grid([arr(.875,.028),arr(.87,.094),arr(.914,.122),arr(.995,.149),arr(1.105,.18),arr(1.195,.191),arr(1.335,.193),arr(1.375,.181)],
            lambda j,k:[P.gasket,P.al,P.sill,P.wall,P.liner,P.liner,P.wall][j],True,rev=rev)
        inner.tube(arr(1.245,.194),.004,P.sill,6,True)
        x,t=mid
        x,y,z=lpos(x,t,s,.199)
        # Shade guide and little overmoulded finger pull.
        p=arr(.9,.147)
        top=sorted(p,key=lambda q:-q[2])[:6]
        tab=np.mean(top,axis=0)
        fix.box(tab,(.102,.035,.021),P.wall,.007,seg=1)
        fix.box((tab[0],tab[1]-s*.013,tab[2]-.009),(.049,.024,.012),P.satin,.005,seg=1)
    for b,n,cl in [(outer,'Polished rims and seals',col),(inner,'Window reveals',liner),(glass,'Pressure panes',col),(fix,'Shade pulls',liner)]:
        ob=b.finish(deck+' • '+n,cl)
        ob['apertures']=len(windows(deck))

def boarding(col,liner,s,name,i,uv):
    deck=name[0]
    x,z,w,h=door(deck,i)
    label=deck+str(i+1)+('L' if s<0 else 'R')
    b=Batch();interior=Batch();jamb=Batch()
    dark=navy(x,z)>0
    contrast=P.white2 if dark else P.seam
    leaf=P.blue if dark else P.white
    arr=lambda sc,d:contour3(uv,s,d,sc)
    rev=orientation(uv)==(s>0)
    # A full-depth door leaf with perimeter recess in the pressure shell.
    jamb.grid([arr(1.01,-.0013),arr(.997,.002),arr(.983,.019),arr(.976,.0015)],lambda j,k:[contrast,P.gasket,contrast][j],True,rev=rev)
    jamb.grid([arr(.982,.01),arr(.986,.20)],P.trim,True,rev=rev)
    jamb.grid([arr(.979,.023),arr(.978,.045),arr(.978,.13),arr(.978,.143)],lambda j,k:[P.al,P.wall,P.trim][j],True,rev=rev)
    b.grid([arr(.964,.0005),arr(.962,.018),arr(.956,.039),arr(.956,.153),arr(.95,.218),arr(.95,.237)],
           lambda j,k:[P.white2,P.trim,P.sill,P.nickel,P.wall][j],True,rev=not rev)
    for k in (.04,.075,.173):b.tube(arr(.954,k),.0056,P.gasket,7,True)
    # Fixed stop plates and rollers recessed into the free edges of the plug.
    for sign in (-1,1):
        for j,dz in enumerate((-.851,-.596,-.391,-.064,.211,.456,.772)):
            xx=x+sign*w*.494;zz=z+dz
            y0=half(xx,zz)
            jamb.box((xx,s*(y0-.104),zz),(.008,.095,.086),P.al,.005)
            jamb.box((xx-.005*sign,s*(y0-.104),zz),(.004,.051,.041),P.trim,.003)
            for e in (-1,1):
                a=(xx,s*(y0-.104),zz+.034*e)
                jamb.cylinder(a,(xx-.008*sign,a[1],a[2]),.006,P.nickel,8)
            xx=x+sign*w*.455
            for d in (-1,1):
                b.box((xx,s*(y0-.112+.028*d),zz),(.022,.012,.072),P.trim,.006)
            b.cylinder((xx,y0*s-.019-.11*s,zz),(xx,y0*s+.019-.11*s,zz),.023,P.nickel,16)
    for j in range(24):
        xx=x+(j-11.5)*.041
        z0=z-h/2+.023
        q=s*(half(xx,z0)-.101)
        jamb.box((xx,q,z0),(.022,.187,.009),P.al,.003)
    # Loft the door around an actual opening, matching perimeter samples
    # to the bore so the line of sight is clear from either side.
    wx=x+.365;wz=z+.268
    outer=arr(.964,.0005)
    directions=[atan2(p[2]-wz,p[0]-wx) for p in outer]
    def bore(r):
        return to_domain([(wx+r*cos(t),wz+.995*r*sin(t)) for t in directions])
    def ring(r,d):return contour3(bore(r),s,d)
    def annulus(buf,scale,r,d,ma,inside=False):
        a=np.array(uv);a=np.mean(a,axis=0)+(a-np.mean(a,axis=0))*scale
        q=bore(r)
        buf.grid([contour3(a*(1-u)+q*u,s,d) for u in np.linspace(0,1,16)],ma,True,rev=rev^inside)
    annulus(b,.964,.174,.0005,leaf)
    b.tube(arr(.966,.002),.0042,P.ink if not dark else P.sill,7,True)
    jamb.tube(arr(1.044,-.002),.010,contrast,8,True)
    b.grid([ring(r,d) for r,d in [(.174,.0005),(.168,-.003),(.16,-.003),(.13,-.002),(.115,.004),(.098,.021),(.093,.048),(.089,.089)]],
           lambda j,k:[contrast,contrast,leaf,P.al,P.gasket,P.dark,P.gloss][j],True,rev=rev)
    skinpatch(b,bore(.098),s,P.glass,.021,1,3)
    for t in np.linspace(0,2*pi,16,endpoint=False):
        q=at_z(wx+.124*cos(t),wz+.124*sin(t),s,.001)
        b.ball(q,(.004,.003,.004),P.nickel,6,3)
    # Flush opening handle, action arrow and instruction decal.
    px=x+.009;pz=z+.061
    rect(b,s,px,pz,.329,.096,P.trim,.0045,.024)
    rect(b,s,px,pz,.304,.075,P.dark,.0078,.021)
    rect(b,s,px+.022,pz,.249,.056,P.nickel,.011,.014)
    rect(b,s,px-.088,pz,.042,.044,P.red,.014,.009)
    stencil(b,'latch',s,px-.334,pz,.222,.187,.007)
    stencil(b,'handle',s,px,pz+.205,.167,.039,.006)
    stencil(jamb,'warning',s,x+w*.5+.177,z+.042,.254,.318,.004)
    b.poly([at_z(px+u,pz+v,s,.01) for u,v in [(-.059,.133),(-.097,.137),(-.076,.164)]],P.red)
    for dx in [-.488,.473]:
        for dz in [-.85,-.54,-.284,.571,.827]:
            b.ball(at_z(x+dx,z+dz,s,.004),(.007,.005,.007),P.al,8,4)
    xyz=[at_z(px+.095*cos(t),pz+.098+.082*sin(t),s,.009) for t in np.linspace(.18,2.4,15)]
    b.tube(xyz,.0056,P.red,7)
    for dx in [-.42,.42]:
        for dz in [-.91,.91]:disc(b,s,x+dx,z+dz,.016,.016,P.rivet,.004,12)
    for dz in [-.73,.71]:
        rect(b,s,x+w*.45,z+dz,.118,.074,contrast,.006,.013)
        rect(b,s,x+w*.452,z+dz,.103,.057,P.al,.009,.011)
    rect(b,s,x,z-h*.5+.067,.925,.035,P.al,.003,.012)
    leaf_ob=b.finish(label+' • plug door, latch & porthole',col)
    leaf_ob['door_id']=label;leaf_ob['leaf_id']=label
    leaf_ob['window']='Pressure glazing'
    # Cabin face, moulded slide bustle, assist grips and interior controls.
    jamb.grid([arr(1.08,.182),arr(1.04,.215),arr(.985,.222),arr(.968,.237)],lambda j,k:[P.wall,P.sill,P.wall][j],True,rev=not rev)
    jamb.finish(label+' • Fixed portal, stops and sill',col)
    annulus(interior,.95,.181,.238,P.liner,True)
    interior.grid([ring(r,d) for r,d in [(.181,.238),(.177,.243),(.169,.248),(.129,.251),(.106,.232),(.094,.185),(.089,.089)]],
        lambda j,k:[P.sill,P.satin,P.wall,P.liner,P.sill,P.trim][j],True,rev=not rev)
    for j in (-1,1):
        for h in [-.41,-.04,.793]:
            p=at_z(x+j*(.537 if w<1.20 else .556),z+h,s,-.235)
            interior.ball(p,(.009,.008,.009),P.al,8,4)
    stencil(interior,'exit',s,x-.01,z+.76,.367,.085,.244,True)
    stencil(interior,label,s,x-.365,z+.564,.147,.055,.244,True)
    stencil(interior,'press',s,x+.146,z+.516,.177,.084,.244,True)
    stencil(interior,'handle',s,x-.147,z+.062,.221,.044,.246,True)
    stencil(interior,'slidearm',s,x+.211,z-.122,.138,.059,.245,True)
    for t,ma in [(-.024,P.red),(.024,P.lamp)]:
        q=at_z(x+.114+t,z+.421,s,-.249)
        interior.ball(q,(.017,.009,.017),P.trim,14,7)
        interior.ball((q[0],q[1]-s*.004,q[2]),(.012,.009,.012),ma,14,8)
    yy=s*(half(x,z-.55)-.268)
    interior.box((x,yy,z-.598),(.897,.151,.647),P.wall,.067,seg=3)
    interior.box((x,yy-s*.072,z-.59),(.84,.018,.58),P.liner,.007)
    a0,d0,c0,e0=_STENCILS['slide']
    interior.poly([(x+s*u,yy-s*.084,z-.541+v) for u,v in [(-.16,-.052),(.16,-.052),(.16,.052),(-.16,.052)]],imgmat('Airframe • Service stencils',ASSET/'markings/placards.png'),uv=[(a0,d0),(c0,d0),(c0,e0),(a0,e0)])
    for dx in [-.452,.454]:
        pts=[at_z(x+dx,z+dz*(.498 if dx>0 else 1)-(.129 if dx>0 else 0),s,-dp) for dz,dp in [(-.227,.23),(-.176,.298),(-.126,.31),(.326,.31),(.382,.294),(.418,.229)]]
        interior.tube(pts,.021,P.satin,10)
    grip=[at_z(x+u,z-.12+v,s,-d) for u,v,d in [(-.30,-.04,.24),(-.27,-.015,.294),(-.17,.09,.31),(-.143,.1,.29)]]
    interior.tube(grip,.028,P.trim,10)
    interior.tube(grip[1:],.029,P.red,10)
    inside=interior.finish(label+' • bustle, grips and reveal',liner)
    inside['leaf_id']=label

def cargo_door(col,s,i,uv):
    x,lo,w,h=CARGO[i];z=lo+h*.5
    b=Batch()
    def arr(sc,d):return contour3(uv,s,d,sc)
    jamb=Batch();rev=orientation(uv)==(s>0)
    jamb.grid([arr(1.002,-.001),arr(.995,.012),arr(.993,.003)],P.gasket,True,rev=rev)
    end=[lining(u,t,s) for u,t in uv] if i==2 else arr(1,.182)
    jamb.grid([arr(.997,.012),arr(.997,.153) if i<2 else [Vector(a).lerp(Vector(d),.82) for a,d in zip(arr(.997,.012),end)],end],lambda j,k:[P.al,P.wall][j],True,rev=rev)
    jamb.tube(arr(1.00,-.0025),.008,P.trim,8,True)
    jamb.tube(arr(.999,.081) if i<2 else [Vector(a).lerp(Vector(d),.48) for a,d in zip(arr(1,.0),end)],.004,P.gasket,7,True)
    jamb.finish('C'+str(i+1)+' • Freight portal and gaskets',col)
    skinpatch(b,uv,s,ink(x,z),.0004,.979,24)
    # Curved sandwich, abrasion strips, periphery bolts and pivot lugs.
    b.grid([arr(.979,.0004),arr(.976,.018),arr(.965,.119),arr(.953,.152)],lambda j,k:[P.trim,P.white2,P.al][j],True,rev=not rev)
    skinpatch(b,uv,s,P.wall,.152,.953,24,True)
    for j in [0,1]:
        b.tube(arr(.955,.036+j*.059),.004,P.gasket,7,True)
    for q in arr(.943,.16)[::3]:
        b.cylinder(q,(q[0],q[1]-.004,q[2]),.008,P.rivet,8)
    if i<2:
        for xx in np.linspace(x-w*.426,x+w*.426,9):
            b.tube([at_z(xx,zz,1,-.158) for zz in np.linspace(lo+.094,lo+h-.094,33)],.009,P.sill,8)
        for dx in [-w*.373,-w*.124,w*.124,w*.373]:
            xx=x+dx;zz=lo+h-.084;yy=half(xx,zz)-.098
            b.box((xx,yy,zz),(.181,.101,.103),P.al,.012)
            b.cylinder((xx-.105,yy,zz+.03),(xx+.105,yy,zz+.03),.029,P.nickel,18)
    for dx in np.linspace(-w*.372,w*.372,4 if i<2 else 2):
        dz=hatch_height(x+dx)-.026 if i==2 else 0
        rect(b,s,x+dx,lo+h-(.027 if i==2 else .057)+dz,.159 if i==2 else .212,.028 if i==2 else .04,P.seam,.006,.009)
    for j in range(2 if i<2 else 1):
        a=x+(-.74+1.48*j if i<2 else .12)
        rect(b,s,a,lo+.31,.211,.085,P.ink,.005,.021)
        rect(b,s,a,lo+.31,.19,.058,P.al,.01,.014)
        disc(b,s,a-.055,lo+.31,.014,.012,P.red,.015,12)
    for j in range(8 if i<2 else 4):
        xx=x+w*(-.39+.78*j/(7 if i<2 else 3))
        rect(b,s,xx,lo+.145+(hatch_height(xx) if i==2 else 0),.068,.039,P.trim,.004,.009)
    if i==2:
        stencil(b,'bulk',s,x-.081,lo+h-.119,.296,.071,.007)
    else:stencil(b,['fwd','aft'][i],s,x,lo+h-.214,.352,.112,.006)
    if i<2:stencil(b,'container',s,x+w*.373,lo+.277,.24,.113,.005)
    ob=b.finish(['C1 • forward freight door','C2 • aft freight door','C3 • bulk access'][i],col)
    ob['leaf_id']='C'+str(i+1);ob['door_id']='C'+str(i+1)

def paint_details(col,s):
    # The crane faces forward on either side. The logotype always reads L-R.
    stamp(col,'titles',s,13.632,7.616,P.blue,.974,.915,.005)
    stamp(col,'type',s,8.601,5.592,P.blue,1.189,1.11,.005)
    fus_mark('Forward crane · '+('L' if s<0 else 'R'),col,'crane',lambda a,b:at_z(3.022+a*.155,5.592+b*.155,s,.007),P.blue,rev=s>0)
    stamp(col,'registration',s,47.26,5.409,P.blue,.957,.961,.006)
    p=Batch()
    for j,ma in enumerate([P.dark,P.red,P.yellow]):
        rect(p,s,47.26-s*1.28,5.52-.112*j,.516,.113,ma,.008,.0015)
    stamp(col,'star',s,4.683,7.05,P.ink,1.24,1.17,.006)
    # Five faceted chevrons in the small Star Alliance rosette.
    for i in range(5):
        a=2*pi*i/5+pi/2
        q=[]
        for r,t in [(.291,a),(.127,a+1.172),(.141,a+.28),(.164,a-.486)]:
            q.append(at_z(4.682-s*r*1.17*cos(t),7.547+1.24*r*sin(t),s,.009))
        p.poly([q[0],q[1],q[2]],P.ink)
        p.poly([q[0],q[2],q[3]],P.al)
    # nose access hatches and avionics ports
    for x,z,w,h in [(4.25,4.15,.42,.26),(5.16,4.65,.21,.092),(6.52,3.8,.50,.29),(9.05,3.28,.6,.35),(54.6,4.4,.48,.21)]:
        if z<section(x)[1]+.3:continue
        shape=box_contour(x,z,w,h,.036,n=4,pitch=.03)
        line(p,to_domain(shape),s,-.004,P.seam,.0042,6)
        for dx in [-w*.39,w*.39]:
            for dz in [-h*.32,h*.32]:disc(p,s,x+dx,z+dz,.011,.011,P.trim,.004,10)
    for x,z in [(2.408,5.097),(3.714,6.132),(3.784,5.347),(3.762,4.901),(8.85,4.86)]:
        disc(p,s,x,z,.084,.085,P.al,.008,24)
        disc(p,s,x,z,.057,.058,P.trim,.012,21)
        disc(p,s,x,z,.017,.018,P.dark,.016,17)
    for x,z in [(3.792,5.345),(3.765,4.905),(3.71,6.133),(2.419,5.097)]:
        v=at_z(x,z,s,.008)
        p.ball(v,(.116,.046,.069),P.nickel,14,9)
        v2=(x-.08,v[1]+s*.155,z-.017)
        v3=(x-.297,v[1]+s*.17,z-.017)
        p.cylinder(v,v2,.036,P.trim,12,.022)
        p.cylinder(v2,v3,.021,P.nickel,14,.014)
        p.cylinder(v3,(v3[0]-.009,v3[1],v3[2]),.012,P.dark,12)
    for x,z in [(3.726,6.13),(3.78,4.9),(2.416,5.08)]:
        stencil(p,'seal',s,x+.006,z-.158,.162,.083,.005)
    for x,z in [(4.25,4.15),(6.52,3.8),(9.05,3.28)]:
        stencil(p,'access',s,x,z,.137,.071,.006)
    # Radome joint and fasteners.
    arc=[lpos(1.27+.087*sin(t),t,s,-.002) for t in np.linspace(-pi*.5,pi*.5,121)]
    p.tube(arc,.0065,P.trim,7)
    for t in np.linspace(-1.43,1.43,19):
        x,y,z=point(1.312+.087*sin(t),t,s)
        p.ball((x,y,z),(.009,.009,.009),P.al,8,4)
    for t in [-.83,-.185,.392,.964]:
        p.tube([lpos(x,t,s,-.0008) for x in np.linspace(.178,1.23+.085*sin(t),42)],.0037,P.subtle,6)
    # Faint production joints around barrel sections and monument bypass covers.
    for x in [5.033,10.15,14.57,17.55,22.17,29.48,33.78,39.12,45.83,50.43,55.55,58.175,63.77,66.1,68.45]:
        for j in range(16):
            p1=-pi/2+pi*j/16;p2=p1+pi/16
            pts=[lpos(x,t,s,-.0017) for t in np.linspace(p1,p2,14)]
            if any(abs(x-d)<.65 for d in MD+UD) and any(5.03<z<10.065 for a,b,z in pts):continue
            if s==1 and any(x0-w*.53<x<x0+w*.53 and pts[0][2]<lo+h for x0,lo,w,h in CARGO):continue
            p.tube(pts,.0019,P.bluelight if ink(x,pts[6][2])==P.blue else P.subtle,5)
    for z in [4.925,7.544,9.578]:
        pairs=([(5,10),(10.2,45.5),(45.62,53)] if z<5 else [(20.9,39.55),(41.1,48.37)] if z<8 else [(13.2,20.2),(21.72,39.45),(41.11,48.37),(50.05,53.42)])
        for xa,xb in pairs:
            xs=np.linspace(xa,xb,ceil((xb-xa)*6)+1)
            if s==1 and z<5:continue
            p.tube([at_z(x,z,s,.0014) for x in xs],.0017,P.subtle,5)
    p.finish('Air data probes • bonding strips • access panels',col)

def build():
    exterior=collection('01   Fuselage')
    inside=collection('02   Cabin liners')
    for s,side in [(-1,'Port'),(1,'Starboard')]:
        col=collection(side+' • Outer shell',exterior)
        liner=collection(side+' • Window wells & exit trim',inside)
        hull(col,liner,s)
        ol=openings(s)
        windshield(col,s,ol)
        for deck in ('M','U'):passenger_glass(col,liner,s,ol,deck)
        doors=collection(side+' • Exits & access',col)
        for nm,i,uv in ol:
            if nm.endswith('exit'):boarding(doors,liner,s,nm,i,uv)
            if nm=='hold':cargo_door(doors,s,i,uv)
        paint_details(col,s)

