"""Second, unloaded set of main trucks, folded into lined recesses.

Dimensions in the master aircraft coordinates. Airbus AC 2-7-0 gives the
door stations. The attitudes in the diagram in A. Hebborn's A380 Landing
Gear and Systems (2008) are fitted by eye. This is a fixed display pose.
"""
import bpy
import machinery as m
from machinery import V,Matrix,Parts,X,Y,Z,span,pin,actuator,link,instance
from studio import collection,P
from math import sin,cos,radians,tau,pi,sqrt
from belly import keel

# Lower and upper extent of the wall pockets cut into the underlying structure.
# x fore, x aft, inboard, outboard, roof, truck centre X/Y/Z, bank or pitch.
WING=(31.325,34.80,1.628,3.586,4.075,33.035,2.61,2.982,radians(-78))
BODY=(35.708,40.804,1.33,3.724,3.925,38.247,2.477,2.926,-.048)
# Use the mechanical pivot on the parked undercarriage.
WROOT=V((33.578,6.228,3.805))
PROOT=V((36.854,2.477,2.256))
WPATH=WROOT-V(WING[5:8])
WPATH/=WPATH.y
WEND=6.548

def replace(n):
    return n.startswith(('WLG–','BLG–'))

def matkey(k):
    if k=='Porcelain':return P.white
    if k=='Pearl':return P.white2
    if k[0]=='!':
        mat=bpy.data.materials.get('Main wells • '+k[1:])
        if mat:return mat
        return m.material('Primer')
    return bpy.data.materials.get('A380 • '+k) or m.material(k)

def finish(g,n,c=None,s=1):
    if s<0:
        g.v=[(x,-y,z) for x,y,z in g.v]
        g.f=[tuple(reversed(f)) for f in g.f]
        if g.uv:
            q=[];i=0
            for f in g.f:q+=list(reversed(g.uv[i:i+len(f)]));i+=len(f)
            g.uv=q
    me=bpy.data.meshes.new(n)
    me.from_pydata(g.v,[],g.f)
    for k in g.keys:me.materials.append(matkey(k))
    me.polygons.foreach_set('material_index',g.m)
    me.polygons.foreach_set('use_smooth',g.s)
    if g.uv:
        assert len(me.loops)==len(g.uv)
        me.uv_layers.new(name='Screen print').data.foreach_set('uv',[x for pair in g.uv for x in pair])
    me.update()
    if c is None:return me
    return instance(me,n,c)

def orientation(is_body,s):
    data=BODY if is_body else WING
    origin=(36.854,2.632*s,.6048) if is_body else (33.578,6.228*s,.5913)
    transform=Matrix.Rotation(data[8]*(1 if is_body else s),4,'Y' if is_body else 'X')
    return Matrix.Translation((data[5],s*data[6],data[7]))@transform@Matrix.Translation(-V(origin))

def trucks(source,parent,treads,s,is_body,prefix):
    assembly=collection(prefix+' • Bogie and wheel sets',parent)
    key=('BLG' if is_body else 'WLG')+('–R ' if s>0 else '–L ')
    matrix=orientation(is_body,s)
    groups={}
    for n,ob in sorted(source.items()):
        if not n.startswith(key):continue
        part=n[len(key):]
        if part.startswith(' Bogie beam'):
            c=assembly
            title='Axle beam, torque pins and brakes'
        elif len(part)>5 and part[0]=='0' and part[3] in 'LR':
            slot=part[:4]
            if slot not in groups:groups[slot]=collection(prefix+' • Wheel '+slot,assembly)
            c=groups[slot];title=part
        else:continue
        tyre='Tyre • loaded' in n
        data=treads[0] if tyre else treads[1] if 'Moulded legends' in n else ob.data
        obj=instance(data,prefix+' • '+title.replace('Tyre • loaded','Tyre • unloaded'),c)
        obj.matrix_world=matrix@ob.matrix_world
        if tyre:
            obj['Tyre station']=slot
            obj['Unloaded diameter']=1.4
        obj['Truck']=prefix

def ferrule(g,a,d,r,k='Steel'):
    d=V(d).normalized();a=V(a)
    for i,(l,h,material) in enumerate([(-1,1.27,'Steel'),(-.58,1.5,k),(.76,1.27,'Titanium')]):
        g.rod(a+d*(l*r),a+d*r*(l+.41 if i!=1 else l+1.33),h*r,material,6 if i==1 else 12,edge=.0013)

def leg(g,p,q,axis,body):
    d=q-p;n=d.normalized()
    # Chamfered lower forging, hard chrome ram, wipers, barrel and trunnion.
    for a,b,r,t,k in [(0,.143,.173,.162,'Casting'),(.119,.436,.142,.142,'Chrome'),
                       (.346,.387,.184,.18,'Steel'),(.384,.45,.185,.193,'Casting'),
                       (.446,.942,.184,.194,'Casting'),(.91,1,.21,.162,'Casting')]:
        g.rod(p+d*a,p+d*b,r,k,44,t,.007)
    for t,r,w in [(.082,.18,.018),(.325,.16,.012),(.361,.192,.019),(.448,.204,.025),(.644,.205,.032),(.793,.211,.024),(.91,.219,.021)]:
        g.rod(p+t*d-n*w,p+t*d+n*w,r,'Titanium' if t<.4 else 'Casting',40,edge=.006)
    u=axis;v=n.cross(u).normalized()
    for a in m.circle(18):
        bolt=p+d*.448+(u*cos(a)+v*sin(a))*.187
        g.bolt(bolt-n*.024,-n,.009,'Zinc')
    width=.336 if body else .388
    pin(g,q,u,width,.149)
    for f in (-1,1):
        a=q+u*(width-.06)*f
        g.rod(a-u*.043,a+u*.043,.182,'Steel',32,edge=.008)
        g.rod(a-u*.024,a+u*.024,.189,'Casting',32,edge=.005)
        g.bolt(q+u*(width+.02)*f,u*f,.039,'Bronze')
    if body:
        foot=p-Z*.016
        knee=p+d*.455-Z*.365
        upper=p+d*.704-Z*.161
        actuator(g,q+Z*.13,p+d*.29+Z*.216,.065)
    else:
        foot=p+X*.161
        knee=p+.18*d+X*.351
        upper=p+.418*d+X*.139
        actuator(g,p+d*.35-X*.19,q-X*.211,.047)
    # Paired torque folds and cotter pins on the underside of each oleo.
    pivot=Y if body else (n.cross(X)).normalized()
    for a in (foot,knee,upper):pin(g,a,pivot,.123,.052)
    for e in (-1,1):
        t=pivot*(.092*e)
        for a,b in [(foot,knee),(knee,upper)]:
            link(g,a+t,b+t,.019,.045,pivot)
            g.bolt(a+t*1.35,pivot*e,.012,'Zinc')

def brace(g,p,q):
    # The centre truck pitches aft. The two folded stays lie in the aisle
    # between tyre banks, in front of the brake packs.
    d=q-p
    for e in (-1,1):
        shift=Y*(e*.238)
        a=p+d*.593+shift
        b=q-X*.492+shift+Z*.697
        c=q-X*.114+shift+Z*1.28
        for t in (a,b,c):pin(g,t,Y,.061,.055)
        link(g,a,b,.032,.064,Y)
        link(g,b,c,.039,.059,Y)
        link(g,a,p+d*.625+shift*.46,.034,.044,X)
        actuator(g,c,p+d*.36+shift+Z*.163,.046)
        g.box(c+Z*.118,(.208,.125,.318),'Casting',edge=.014)
        for j in (-1,1):g.bolt(c+Z*.159+Y*.067*e+X*.071*j,Y*e,.016)
    a=p+d*.351+Z*.126;b=q+Z*1.339
    actuator(g,b,a,.084);pin(g,b,Y,.145,.082)
    g.box(q+Z*1.518,(.58,.65,.133),'!Grey primer',edge=.025)
    # Rear bogie steer actuator and knuckle, free trailing wheel pair.
    for f in (-1,1):
        u=p+X*.52+Z*.093+Y*.187*f;v=p+X*1.56+Z*.202+Y*.265*f
        actuator(g,u,v,.061);pin(g,v,Y,.067,.067)
        link(g,v,p+X*1.704+Z*.074+Y*.227*f,.025,.052,Y)
        g.hose([v+Z*.05,v-X*.117+Z*.125,u+Z*.144,u-X*.166+Z*.1],.012,'!Flex sleeve')
    pin(g,p+X*1.708+Z*.094,Z,.195,.112)

def wing_brace(g,p,q):
    # Folding sidestay, central hub fairing and two bearing webs at the rear spar.
    for f in (-1,1):
        u=q+X*.317*f
        g.box(u+Z*.093,(.113,.354,.449),'!Grey primer',edge=.021)
        g.box(u+Z*.299,(.153,.376,.052),'Casting',edge=.011)
        for a in (-1,1):
            for b in (-1,1):
                g.bolt(u+Y*.124*a+Z*(.078+.158*b)+X*.058*f,X*f,.015)
    a=p+(q-p)*.51+X*.122
    b=p+(q-p)*.82+Z*.206+X*.187
    c=q+X*.225-Z*.097
    link(g,a,b,.029,.047,X);link(g,b,c,.028,.052,X)
    for t in (a,b,c):pin(g,t,X,.067,.038)
    actuator(g,q+Z*.241,p+(q-p)*.595+Z*.166,.046)

def hydraulics(g,p,q,body):
    d=q-p
    n=d.normalized();u=Y if body else n.cross(X).normalized()
    v=n.cross(u).normalized()
    key=['!Green circuit','!Anodized collar','!Bound loom','!Yellow circuit']
    for e in (-1,1):
        for j in range(4):
            offset=v*((j-1.5)*.032)+u*e*.213
            a=p+d*.355+offset
            b=p+d*.881+offset
            g.rod(a,b,.011,'Steel',10)
            for t in (a,b,a+(b-a)*.64):ferrule(g,t,d,.011,key[j])
            g.hose([a,a-d*.061,p+d*.228+offset*1.13,p+d*.19+offset*1.15,
                    p+d*.118+offset*.963,p+d*.066+offset*.749],.011,'Hose',8)
            g.hose([b,q-n*.115+offset*.97,q+u*(e*(.31 if body else .238))+v*((j-1.5)*.036)],.009,'Braid')
        for t in (.402,.607,.771):
            a=p+d*t+u*e*.191
            g.rod(a-v*.077,a+v*.077,.017,'Casting',10)
            g.rod(a-n*.014,a+n*.014,.032,'Titanium',8)
            g.bolt(a+u*e*.032,u*e,.009)
        # Axle hoses follow the beam twist rather than the airframe axes.
        R=Matrix.Rotation(BODY[8] if body else WING[8],3,'Y' if body else 'X')
        for dx in ((-1.7,0) if body else (-.85,.85)):
            for j in range(2):
                oy=e*(.217+.035*j)
                def point(x,y,z):return p+R@V((x,y,z))
                tx=-.119 if not dx else dx
                pts=[point(0,oy,.17),point(tx*.32,oy,.197+.038*j),
                     point(tx*.799,oy,.208+.045*j),point(tx+.129,oy,.207),
                     point(dx+.174,oy*1.21,.161),point(dx+.142,oy*1.53,.094)]
                g.hose(pts,.012,'Hose' if not j else 'Braid',8)
                for r in (-1,-2):ferrule(g,pts[r],pts[r]-pts[r-1],.012,'!Anodized collar')


def label(plates,q,u,v,w,i,s):
    corners=((-1,-1),(1,-1),(1,1),(-1,1))
    row=plates.row([q+u*x*w*.5+v*y*w*.25 for x,y in corners])
    plates.face(row,'!ATA 32 tags',False)
    plates.uv+=[((i%3+.5+.492*x*s)/3,1-(i//3+.5-.492*y)/3) for x,y in corners]

def landing(g,plates,b,body,s):
    x0,x1,y0,y1,h=b[:5]
    mid=(x0+x1)*.5
    skin='!Sealed sandwich';web='!Grey primer';rib='!Chromate'
    # Low-profile laminated header and removable cross channels.
    g.box((mid,(y0+y1)/2,h-.006),(x1-x0,y1-y0,.012),skin)
    XS=span(x0+.032,x1-.032,12 if body else 9)
    for i,x in enumerate(XS):
        for j,y in enumerate((y0+.049,y1-.049)):
            g.box((x,y,h-.024),(.065,.098,.032),web,edge=.004)
            g.bolt(V((x,y,h-.041)),-Z,.01)
        g.box((x,(y0+y1)/2,h-.023),(.041,y1-y0-.092,.023),rib,edge=.004)
        g.box((x,(y0+y1)/2,h-.035),(.064,y1-y0-.098,.005),web)
        for y in span(y0+.139,y1-.139,9):g.bolt(V((x,y,h-.038)),-Z,.006,'Zinc')
    # The outer WLG wall has a sloping opening for the horizontal main leg.
    for j,y in enumerate((y0+.014,y1-.014)):
        e=1 if not j else -1
        roof=h-.021
        ranges=[(x0,x1,0,roof)]
        if not body and j:
            px,_,pz=V(WING[5:8])+WPATH*(y-WING[6])
            ranges=[(x0,px-.405,0,roof),(px+.408,x1,0,roof),
                    (px-.405,px+.408,0,pz-.282),(px-.405,px+.408,pz+.282,roof)]
        for a,b,lo,hi in ranges:
            xx=span(a,b,max(3,round(10*(b-a))))
            for t in (y-.01,y+.01):
                g.rows([[(x,t,z) for z in ((lo or (keel(x,t)+.025)),hi)] for x in xx],
                       skin,False,False,rev=t<y)
            g.rod((a,y,hi),(b,y,hi),.014,'!Sealing compound',9)
        for i,x in enumerate(XS):
            z=keel(x,y)+.04
            if not body and j and abs(x-px)<.444:continue
            g.box((x,y+e*.023,(roof+z)/2),(.057,.025,roof-z),web,edge=.006)
            g.box((x,y+e*.035,(roof+z)/2),(.027,.011,roof-z),rib)
            for az in span(z+.046,roof-.066,8):
                g.bolt((x,y+.042*e,az),Y*e,.006,'Steel')
            g.rod((x-.04,y+.017*e,z),(x+.04,y+.017*e,z),.017,'Titanium',12)
        # Manifold at the forward sill, sleeves and strips of identification paint.
        for u in range(3):
            z=h-.09-u*.054
            a=V((x0+.118,y+e*.049,z));v=V((x1-.121,y+e*.049,z))
            g.rod(a,v,.013,'Steel',10)
            for t in (.1,.488,.87):
                q=a+(v-a)*t
                ferrule(g,q,X,.014,'!Green circuit' if not u else '!Yellow circuit' if u==1 else 'Titanium')
                g.rod(q+X*.043,q+X*.072,.014,'!Green circuit' if u==0 else '!Yellow circuit' if u==1 else 'Hose',10)
            for q in (a,v):
                g.hose([q,q-X*.047*(1 if q==a else -1),q-Y*e*.042-X*.082*(1 if q==a else -1)],.014,'Hose',8)
        for k,x in enumerate((x0+.25,x1-.265)):
            p=V((x,y+e*.039,h-.363))
            g.box(p,(.257,.05,.228),web,edge=.012)
            label(plates,p+Y*e*.026,-X*e,Z,.204,(k+2*j+int(body)*4)%9,s)
            for a in (-1,1):
                for f in (-1,1):g.bolt(p+X*.109*a+Z*.092*f+Y*.026*e,Y*e,.006)
            for u in range(3):
                q=p+X*(u-1)*.065
                g.rod(q+Z*.109,q+Z*.172,.012,'Titanium',10)
                ferrule(g,q+Z*.143,Z,.012,'!Green circuit' if u==0 else 'Zinc')
    # Front and rear wheel screens follow the keel around the door corner.
    for j,x in enumerate((x0+.015,x1-.015)):
        e=1 if not j else -1
        for t in (x-.012,x+.012):
            g.rows([[(t,y,z) for z in (keel(t,y)+.026,h-.012)] for y in span(y0+.012,y1-.012,22)],skin,False,False,rev=t>x)
        for k,y in enumerate(span(y0+.057,y1-.057,7)):
            z=keel(x,y)+.052
            g.box((x+e*.019,y,(h+z)*.5),(.036,.073,h-z-.024),rib,edge=.006)
            g.box((x+e*.042,y,(h+z)*.5),(.014,.028,h-z-.039),web,edge=.004)
            for v in span(z+.072,h-.126,6):g.bolt((x+e*.047,y,v),X*e,.007)

def tunnel(g):
    # Removable panels wrap the drag-stay channel while keeping the rear spar leg visible from below.
    start=V(WING[5:8])
    def at(y,dx,dz):return start+WPATH*(y-start.y)+X*dx+Z*dz
    ys=span(WING[3]-.018,6.024,10)
    path=[(-.411,-.245),(-.411,.234),(-.381,.313),(.381,.313),(.411,.232),(.411,-.245)]
    g.rows([[at(y,x,z) for x,z in path] for y in ys],'!Sealed sandwich',False,False)
    for j,y in enumerate(ys):
        for x in (-.401,.401):
            g.rod(at(y,x,-.222),at(y,x,.248),.012,'!Grey primer',9)
            g.rod(at(y,x,-.222),at(y,x,-.253),.021,'Steel',12)
            g.bolt(at(y,x,-.254),-Z,.013,'Zinc')
        g.rod(at(y,-.391,.279),at(y,.391,.279),.014,'!Grey primer',10)
    for i in range(3):
        q=at(ys[0],-.392,.12-i*.066)
        r=at(ys[-1],-.392,.12-i*.066)
        g.rod(q,r,.01,'Steel',10)
        for t in (.11,.53,.73):ferrule(g,q+(r-q)*t,r-q,.011,'!Anodized collar')
    for f in (-1,1):
        for t in (0,-.076):g.rod(at(ys[0],f*.413,-.111+t),at(ys[-1],f*.413,-.111+t),.007,'!Bound loom',8)

def closed(doors,inside,body):
    xa,xb,ya,yb,split=(35.67,40.84,.93,3.911,2.25) if body else (30.91,34.86,1.71,3.928,None)
    # Each leaf overlaps the recessed edge of a matching aperture. The
    # backs and the stiffeners remain separate for inspection.
    def point(x,y,h):return V((x,y,keel(x,y)+h))
    for j,(a,b) in enumerate([(ya,split),(split,yb)] if split else [(ya,yb)]):
        xx=span(xa+.004,xb-.004,60);yy=span(a+.004,b-.004,45)
        for h,g,k in [(-.006,doors,'Pearl'),(.021,inside,'!Sealed sandwich')]:
            g.rows([[point(x,y,h) for y in yy] for x in xx],k,False,True,rev=h>0)
        for i,y in enumerate((a+.004,b-.004)):
            doors.rows([[point(x,y,z) for z in (-.006,.021)] for x in xx],'Seal',False,True,rev=i==1)
        for i,x in enumerate((xx[0],xx[-1])):
            doors.rows([[point(x,y,z) for z in (-.006,.021)] for y in yy],'Seal',False,True,rev=i==0)
        for y in (a,b):
            doors.hose([point(x,y,-.009) for x in xx],.006,'Joint',8,0)
            inside.hose([point(x,y,.031) for x in xx],.015,'!Sealing compound',9,0)
        for x in (xa,xb):
            doors.hose([point(x,y,-.009) for y in yy],.006,'Joint',8,0)
        for y in (a+.044,b-.045):
            for x in span(xa+.075,xb-.075,45 if body else 36):
                n=(point(x,y-.01,0)-point(x,y+.01,0)).cross(X).normalized()
                doors.rod(point(x,y,-.008)-.001*n,point(x,y,-.008)-.004*n,.0065,'Titanium',10)
        for i,x in enumerate(span(xa+.065,xb-.065,16 if body else 13)):
            for y in (a+.042,b-.046):
                inside.rod(point(x-.053,y,.046),point(x+.053,y,.046),.022,'Steel',14,edge=.004)
            u=span(a+.049,b-.054,21)
            for d in (-1,1):
                inside.hose([point(x+.029*d,y,.031) for y in u],.011,'!Chromate',8,0)
            inside.rows([[point(x+dx,y,h) for dx,h in [(-.033,.026),(-.02,.049),(-.015,.057),(.015,.057),(.02,.049),(.033,.026)]] for y in u],'!Grey primer',False,False)
            for y in u[2:-1:4]:inside.bolt(point(x,y,.056),Z,.006)
        for i,x in enumerate(span(xa+.17,xb-.17,5)):
            y=a+.146 if not j else b-.15
            p=point(x,y,-.009)
            doors.rod(p+Z*.003,p-Z*.004,.032,'Joint',24)
            doors.rod(p-Z*.003,p-Z*.005,.026,'Porcelain',24)
            doors.box(p-Z*.006,(.032,.006,.003),'Titanium')
            for d in (-1,1):doors.rod(p+Y*.076*d,p+Y*.076*d-Z*.005,.008,'Steel',10)
        for t in (.135,.73):
            x=xa+(xb-xa)*t
            a0=point(x,a+.067,.06);a1=point(x+.45,a+.099,.11)
            actuator(inside,a0,a1,.028)
            pin(inside,a0,Y,.039,.033);pin(inside,a1,Y,.039,.029)

def build(source,parent):
    treads=[finish(g,n) for g,n in zip(m.tyre(False,1.),('1400 mm • Radial casing','1400 mm • Sidewall stamps'))]
    for s,side in [(-1,'L'),(1,'R')]:
        for body,b in [(False,WING),(True,BODY)]:
            prefix=('BU–' if body else 'WU–')+side
            name='Body' if body else 'Wing'
            top=collection(f'{prefix} • {name} gear stowed',parent)
            trucks(source,top,treads,s,body,prefix)
            p=V(b[5:8]);q=PROOT if body else WROOT
            def emit(g,n):return finish(g,prefix+' • '+n,top,s)
            g=Parts();leg(g,p,q,Y if body else X,body);emit(g,'Ram, seals, lower journal and torque fold')
            g=Parts()
            if body:brace(g,p,q)
            else:wing_brace(g,p,q)
            emit(g,'Folded stay and jack attachments')
            g=Parts();hydraulics(g,p,q,body);emit(g,'Brake flexibles, fittings and retraction lines')
            g=Parts();plates=Parts();landing(g,plates,b,body,s)
            if not body:tunnel(g)
            emit(g,'Pocket • Liners, saddles, ribs and manifolds')
            emit(plates,'Pocket • Inspection plates')
            doors=Parts();inside=Parts();closed(doors,inside,body)
            emit(doors,'Door • Contoured faces, locks and sealant')
            emit(inside,'Door • Inner reinforcing and hinge links')
