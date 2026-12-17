"""A380 nose installation in flight. All positions are in the master's frame.
Fixed inspection pose, not a kinematic model. Airbus AC 2-7-0 and 2-9-0,
A. Hebborn, A380 Landing Gear and Systems (June 2008) pp.12 and 16.
"""
from math import sin, cos, radians, tau, sqrt
import bpy, bmesh
from mathutils import Vector as V, Matrix
from studio import collection, P
from section import surface, trans
import machinery as m
from machinery import X,Y,Z,Parts,span,instance,pin,actuator

PIVOT=V((5.229,0,2.991))
FORWARD=V((3.779,0,3.136))
PITCH=Matrix.Rotation(radians(100.28),3,'Y')
STROKE=.099
WHEEL=V((4.972,0,.572-STROKE))
SIDES=((-1,'LH'),(1,'RH'))

def replace(name):
    return name.startswith('NLG ') or name in ('EQ LH • conformal longitudinal channels',
                                              'EQ RH • conformal longitudinal channels')

def folded(p):
    return PIVOT+PITCH@(V(p)-PIVOT)

def emit(g,label,col,local=False):
    """Match the master paint and packed decals even in a linked library."""
    name='NU • '+label
    me=bpy.data.meshes.new(name)
    me.from_pydata(g.v,[],g.f)
    for k in g.keys:
        mat=P.white if k=='Porcelain' else bpy.data.materials.get('A380 • '+k)
        me.materials.append(mat or m.material(k))
    me.polygons.foreach_set('material_index',g.m)
    me.polygons.foreach_set('use_smooth',g.s)
    if g.uv:
        assert len(g.uv)==len(me.loops)
        me.uv_layers.new(name='Screen print').data.foreach_set('uv',[x for pair in g.uv for x in pair])
    me.update()
    if col is None:return me
    return instance(me,name,col,folded(m.O),PITCH) if local else instance(me,name,col)

def wheels(source,col):
    # Re-evaluate the exact master profiles beyond the contact patch.
    tyre,letters=m.tyre(True,1.)
    casing=emit(tyre,'Nose wheel • 1270×455 R22',None)
    mould=emit(letters,'Moulded rubber lettering',None)
    for s,side in SIDES:
        key='NLG 01 '+side[0]+'  '
        rim=next(o for n,o in source.items() if n.startswith(key+'Split rim'))
        loc=folded(WHEEL)+s*.525*Y
        for data,desc,rot in [(casing,'Radial tyre',Matrix.Rotation(radians(180 if s<0 else 0),3,'Z')),
                              (mould,'Sidewall legends',Matrix.Rotation(radians(180 if s<0 else 0),3,'Z')),
                              (rim.data,'Split rim and filler',rim.matrix_world.to_3x3())]:
            instance(data,'NU • '+side+' '+desc,col,loc,PITCH@rot)

def copy_lower_leg(ob,col):
    # The source mesh includes the extended stay and cylinder. Disassemble at
    # whole machined components, preserving the axle, tow fork, steering block,
    # jacking point, oleo housing, bearings, scissor links and every fastener.
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    dead=[]
    for seed in bm.verts:
        if seed.tag:continue
        island=[seed]
        seed.tag=True
        for pt in island:
            for e in pt.link_edges:
                q=e.other_vert(pt)
                if not q.tag:
                    q.tag=True
                    island.append(q)
        hi=max(v.co.z for v in island)
        left=min(v.co.x for v in island)
        right=max(v.co.x for v in island)
        if hi>2.401 or (hi>2.1 and (left<4.786 or right>5.132)):
            dead.extend(island)
            continue
        for v in island:
            p=v.co
            # Open out the lower torque link while the piston extends.
            f=1-trans(.82,1.486,p.z)
            if p.x>5.124 and p.z<1.53:
                p.x-=.081*trans(5.124,5.345,p.x)*trans(.76,1.02,p.z)*(1-trans(1.184,1.53,p.z))
            p.z-=f*STROKE
    bmesh.ops.delete(bm,geom=dead,context='VERTS')
    name='NU • Oleo, axle, scissors and steering block'
    me=bpy.data.meshes.new(name)
    for ma in ob.data.materials:me.materials.append(ma)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()
    instance(me,name,col,folded(m.O),PITCH)

def strut(source,col):
    def part(prefix):return next(o for n,o in source.items() if n.startswith('NLG  '+prefix))
    copy_lower_leg(part('Axle,'),col)
    instance(part('Takeoff').data,'NU • Takeoff and turnoff lamps',col,folded(m.O),PITCH)
    # The original tow markings share a mesh with doors. Re-bound them
    # to the lower block, so nobody sees a second set of parked door markings.
    tags=Parts()
    g=Parts()
    for s,side in SIDES:
        tags.patch('tow',lambda u,v:(4.795-s*(u-.5)*.136,.313*s,1.848+(v-.5)*.029),2,2)
        for j in range(3):
            y=(.127+.025*j)*s
            g.hose([(5.096,y,.521),(5.213,y,.635),(5.311,y,.935),(5.322,y,1.14),
                    (5.189,y,1.461),(5.175,y,1.652),(5.209,y,1.77),(5.146,y,2.019),
                    (5.07,y,2.13),(5.066,y,2.228)],.009 if j else .012,'Braid' if j==1 else 'Hose',9)
            g.hose([(4.69,y+.031*s,1.687),(4.644,y+.12*s,1.75+j*.018),
                    (4.675,y+.134*s,1.896+j*.018),(4.802,y+.092*s,2.077),
                    (4.847,y,2.428),(4.897,y+.135*s,2.63),(5.142,y+.287*s,2.879),
                    (5.225,y+.292*s,2.99)],.008,'Hose' if j else 'Steel',9)
        for z,dx in [(.885,.341),(1.428,.235),(1.871,.211)]:
            p=V((4.972+dx,.151*s,z))
            g.box(p,(.031,.079,.023),'Titanium')
            g.bolt(p+.013*X,X,.006,'Zinc')
        g.hose([(4.72,.321*s,1.76),(4.797,.362*s,1.713),(5.008,.347*s,1.713),
                (5.047,.273*s,1.84),(5.089,.17*s,1.985)],.013,'Hose',10)
        g.hose([(4.772,.331*s,1.81),(4.795,.399*s,1.85),(4.889,.346*s,1.959),
                (4.926,.177*s,2.14)],.011,'Hose')
        g.box((5.022,.146*s,2.215),(.138,.108,.073),'Casting',edge=.009)
        for a,b in [((5.089,.17*s,1.976),(5.045,.097*s,1.976)),((4.926,.177*s,2.14),(4.926,.093*s,2.14))]:
            g.rod(a,b,.021,'Zinc',8)
            g.rod(V(a)-s*.016*Y,V(a)+s*.014*Y,.017,'Steel',8)
        g.rod((5.087,.17*s,1.966),(5.113,.17*s,1.966),.022,'Zinc',8)
        for t in (2.286,2.579,2.778):
            f=(t-2.286)/.492
            a=V((4.855+f*f*.179,(.157+.188*f)*s,t))
            b=V((5.004+f*.115,(.136+.188*f)*s,t))
            g.rod(a,b,.013,'Steel',12)
            g.box(a,(.024,.09,.019),'Primer',edge=.003)
            g.bolt(a-.011*X,-X,.007,'Zinc')
    emit(g,'Steering looms, light feeds and saddles',col,True)
    emit(tags,'Steering disconnect placards',col,True)

def flange(g,a,b,width,height,k='Casting'):
    """Tapered webs with proud flanges and a recessed centre strip."""
    a,b=V(a),V(b)
    d=b-a
    u=d.normalized().cross(Y).normalized()
    v=u.cross(d.normalized())
    rows=[]
    for t,r in [(0,1.14),(.12,1),(.26,.84),(.62,.77),(.85,.96),(1,1.09)]:
        row=[]
        for i,j in [(1,.82),(.8,1),(-.8,1),(-1,.82),(-1,.56),(-.56,.54),(-.56,-.54),
                    (-1,-.56),(-1,-.82),(-.8,-1),(.8,-1),(1,-.82),(1,-.56),(.56,-.54),(.56,.54),(1,.56)]:
            row.append(a+t*d+v*width*i*r+u*height*j*r)
        rows.append(row)
    g.rows(rows,k,s=False,cap=True)
    for s in (-1,1):
        for j in (-1,1):
            g.hose([row[{(1,1):1,(-1,1):2,(-1,-1):9,(1,-1):10}[s,j]] for row in rows],.0042,k,7,0)

def journal(g,p,half,r):
    p=V(p)
    g.rod(p-Y*half,p+Y*half,r,'Casting',36,edge=.005)
    for s in (-1,1):
        d=s*Y
        q=p+d*half
        for t,dr,k in ((0,.91,'Steel'),(.007,.82,'Zinc'),(.012,.69,'Silver')):
            g.rod(q+t*d,q+(t+.008)*d,r*dr,k,28,edge=.002)
        g.bolt(q+.019*d,d,r*.43,'Steel',False)
        for a in m.circle(6):
            g.bolt(q+.014*d+(cos(a)*X+sin(a)*Z)*(.77*r),d,.065*r,'Chrome',False)

def spring(g,a,b,rad,loops):
    a=V(a);d=V(b)-a
    u,v=m.basis(d)
    g.hose([a+d*f+rad*(cos(tau*loops*f)*u+sin(tau*loops*f)*v) for f in span(0,1,loops*12)],
           .004,'Steel',7,0)
    for t,s in ((0,1),(1,-1)):
        p=a+t*d
        g.hose([p+.032*d.normalized()*s+u*rad,p+u*rad,p-.01*d.normalized()*s,
                p-.028*d.normalized()*s,p-.041*d.normalized()*s-u*.009],.004,'Zinc',7)

def mount(col):
    g=Parts()
    journal(g,PIVOT,.554,.108)
    # Two main cheeks open around the push ram, angled forward to the
    # top of the original oleo barrel. Journals are coaxial with both pairs
    # of bearing pads on the existing chamfered well liner.
    for s,side in SIDES:
        for pivot in [PIVOT,FORWARD]:
            q=pivot+s*.612*Y
            g.rod(q-s*.086*Y,q,.049,'Chrome',24,edge=.003)
            g.rod(q-s*.011*Y,q,.081,'Titanium',28,edge=.003)
        a=folded((4.972,.061*s,2.178))
        b=PIVOT+.431*s*Y
        flange(g,a,b,.073,.098)
        for f in (.227,.715):
            g.bolt(a.lerp(b,f)+.049*s*Y,s*Y,.012,'Zinc')
    journal(g,(4.586,0,3.345),.214,.073)
    emit(g,'Main fitting and aft trunnion',col)
    g=Parts()
    journal(g,FORWARD,.554,.078)
    knee=V((4.608,0,2.949))
    journal(g,knee,.154,.069)
    for s,side in SIDES:
        a=FORWARD+Y*(.457*s)
        b=knee+Y*(.101*s)
        mid=a.lerp(b,.685)+Y*(.056*s)+Z*.011
        flange(g,a,mid,.052,.071)
        flange(g,mid,b,.049,.067)
        g.rod(mid-.046*Y,mid+.046*Y,.06,'Casting',16,edge=.004)
        flange(g,knee+.067*s*Y,(4.586,.124*s,3.345),.032,.061)
    # Over-centre stay in the folded position, small unlock cylinder and
    # return coils on either side of the lock links.
    k=V((4.891,0,3.136))
    end=PIVOT-.145*X+.006*Z
    journal(g,k,.153,.045)
    journal(g,end,.119,.052)
    for s,side in SIDES:
        flange(g,knee+.092*s*Y,k+.084*s*Y,.022,.041)
        flange(g,k+.052*s*Y,end+.067*s*Y,.022,.044)
        spring(g,knee+.174*s*Y+.034*X,k+.174*s*Y-.037*X,.0165,20)
        g.rod(k+.119*s*Y,k+.202*s*Y,.013,'Steel',12)
    actuator(g,k+.041*X,(4.649,0,3.281),.026)
    emit(g,'Folded dragstay, lock links and return springs',col)
    g=Parts()
    # A single offset push-to-retract ram. Keep its piston between the
    # lamp cluster and the starboard bay wall.
    a=V((3.724,.53,3.852))
    b=V((5.01,.428,3.124))
    actuator(g,a,b,.069)
    for pt in (a,b):pin(g,pt,Y,.077,.068)
    flange(g,b,(5.224,.418,3.026),.043,.061)
    g.rod(a+.06*Y,a+.24*Y,.051,'Titanium',24)
    g.box(a+.222*Y,(.18,.038,.171),'Casting',edge=.013)
    for j in (-1,1):
        p=a.lerp(b,.156 if j<0 else .544)
        g.rod(p+.04*Y,p+.115*Y,.018,'Zinc',8)
        g.hose([p+.10*Y,p+.151*Y,a+V((.129+.03*j,.171,.035)),
                a+V((.036+.035*j,.16,.031)),a+V((.031*j,.166,-.007))],.009,'Hose',9)
    emit(g,'Push ram and hydraulic union',col)

def uplock(col):
    g=Parts()
    # Keeper between the tyres. A pair of forked jaws carries the roller
    # immediately forward of the jacking pad. The fixed hook wraps below it.
    axle=folded(WHEEL)
    c=axle+V((-.22,0,.187))
    for s,side in SIDES:
        flange(g,axle+V((-.137,.077*s,.044)),c+Y*.077*s,.022,.035)
        flange(g,axle+V((-.043,.077*s,.128)),c+Y*.077*s,.018,.026)
    journal(g,c,.105,.034)
    g.rod(c-.048*Y,c+.048*Y,.043,'Chrome',36,edge=.005)
    for s,side in SIDES:
        g.rod(c+.039*s*Y,c+.053*s*Y,.054,'Steel',32,edge=.004)
    # Hook and ratchet cheeks. Use an open throat so the roller remains
    # visible in an underside inspection.
    root=c+V((-.104,0,.091))
    g.hose([c+V((.042,0,-.017)),c+V((.016,0,-.062)),c+V((-.033,0,-.059)),
            c+V((-.069,0,-.019)),root,root+V((.048,0,.079))],.023,'Steel',16)
    journal(g,root,.097,.045)
    latch=root+V((.139,0,.148))
    g.rod(root+V((.048,0,.079)),latch,.024,'Steel',18)
    journal(g,latch,.091,.032)
    for s in (-1,1):
        a,b=root+.065*s*Y,latch+.065*s*Y
        flange(g,a,b,.018,.039)
        flange(g,a,(a.x-.097,a.y,4.354),.019,.044)
        flange(g,b,(b.x+.093,b.y,4.354),.019,.038)
        g.box((c.x,.101*s,4.379),(.472,.064,.105),'Casting',edge=.017)
        for dx in (-.185,.151):
            p=V((c.x+dx,.139*s,4.436))
            g.box(p,(.099,.135,.044),'Primer',edge=.006)
            g.bolt(p-.021*Z,-Z,.011,'Zinc')
    g.box((c.x+.105,0,4.269),(.14,.157,.121),'Joint',edge=.021)
    g.rod((c.x+.111,0,4.272),(c.x+.273,0,4.272),.051,'Steel',24,edge=.006)
    for j in (-1,1):
        g.rod((c.x+.248,.023*j,4.271),(c.x+.301,.023*j,4.271),.015,'Zinc',8)
        g.hose([(c.x+.291,.023*j,4.271),(c.x+.343,.031*j,4.278),
                (c.x+.384,.057*j,4.376),(3.031,.076*j,4.414),
                (3.275,.076*j,4.348),(3.47,.128*j,4.287)],.009,'Hose',9)
    g.box((3.47,0,4.285),(.095,.297,.049),'Primer',edge=.009)
    for s in (-1,1):
        p=V((3.47,.128*s,4.278))
        g.rod(p-.036*X,p+.039*X,.016,'Zinc',8)
        g.rod(p,p+.028*Z,.014,'Joint',12)
    spring(g,root+V((.025,-.111,.036)),latch+V((.117,-.111,-.051)),.012,14)
    emit(g,'Uplock • roller, hook and twin sensor leads',col)

def skin(x,y,z=0):
    return V((x,y,surface(x,y,False)+z))

def rim_width(x):
    return min(.779,.26+.883*max(0,x-1.407))-.059*trans(3.88,4.16,x)

def door_point(s,fwd,u,v,dz=0):
    x=1.419+2.736*u if fwd else 4.165+1.709*u
    return skin(x,s*(.004+v*(rim_width(x)-.004)),dz)

def doors(parent):
    col=collection('NU • Doors and retracting links',parent)
    steel=Parts()
    for s,side in SIDES:
        labels=Parts()
        for fwd in (True,False):
            g=Parts()
            name='Door '+side+(' • forward' if fwd else ' • aft')
            cols=86 if fwd else 54
            us=span(0,1,cols)
            vs=span(0,1,26)
            def q(u,v,t=0):return door_point(s,fwd,u,v,t)
            def liner(u,v,d=0):
                # The last 0.44 m of the aft leaf already has an inner
                # return, frames and stringers on the original airframe.
                return q(u if fwd else u*.735,v,d)
            # A separate outer laminate over the opening and a thin
            # contoured back face. The wheel pocket is shallowest at the
            # forward outside shoulders and deepens again under the stay.
            def depth(u,v):
                return .017+(.017*(1-trans(.095,.33,u)*trans(.692,.525,u)*trans(.36,.58,v)) if fwd else .024)
            # The exterior lip and inner flange overlap the local rebate.
            outer=-.0052
            g.rows([[q(u,v,outer) for v in vs] for u in us],'Porcelain',False,rev=s<0)
            g.rows([[liner(u,v,depth(u,v)) for v in vs] for u in us],'Primer',False,rev=s>0)
            for axis in (0,1):
                for val in (0,1):
                    edge=[(u,val) if axis==0 else (val,u) for u in (us if axis==0 else vs)]
                    rev=(s<0)^(axis==1)^(val==1)
                    g.rows([[liner(u,v,depth(u,v) if back else .0045) for u,v in edge]
                            for back in (False,True)],'Seal',False,rev=rev)
                    g.hose([q(u,v,outer-.0012) for u,v in edge],.0023,'Joint',8,0)
                    g.hose([liner(u,v,depth(u,v)) for u,v in edge],.0037,'Seal',8,0)
            for u in span(.022,.978,22 if fwd else 14):
                for v in (.04,.963):
                    p=q(u,v,outer)
                    g.rod(p-.0012*Z,p+.0003*Z,.0046,'Titanium',10)
                    g.rod(p-.0016*Z,p-.0011*Z,.0019,'Joint',6)
            # Pressed ribs and two light longitudinal stiffeners on the
            # inner face, set back around the wheel pocket.
            for u in ((.046,.164,.261,.662,.775,.917) if fwd else (.071,.242,.459,.694,.911)):
                g.rows([[liner(u+a,v,depth(u+a,v)+h) for a,h in
                         [(-.014,-.002),(-.014,.004),(-.007,.006),(-.007,.017),(-.012,.019),
                          (-.012,.026),(.012,.026),(.012,.019),(.007,.017),(.007,.006),
                          (.014,.004),(.014,-.002)]] for v in span(.035,.956,20)],
                       'Casting',s=False,cap=True,rev=s<0)
                for v in (.099,.91):
                    g.bolt(liner(u,v,depth(u,v)+.026),Z,.0068,'Steel')
            for v in (.091,.941):
                for a,b in ([(.03,.256),(.667,.961)] if fwd and v>.5 else [(.03,.961)]):
                    g.hose([liner(u,v,depth(u,v)+.009) for u in span(a,b,24)],.013,'Casting',8,0)
            if not fwd:
                labels.patch('MK',lambda u,v:q(.194-s*(u-.5)*.248,.52+(v-.5)*.396,outer-.0014),14,11)
                g.rows([[q(u,v,outer-.0016) for v in span(.02,.426,11)] for u in span(.591,.994,21)],
                       'Red',False,rev=s<0)
            emit(g,name+' leaf and compression seal',col)
            # The hinge post and shoulder bolts lie just inboard of the well
            # liner. Door actuators occupy the empty end bays beside the tyres.
            for u in ((.212,.736,.91) if fwd else (.111,.436,.674)):
                a=q(u,.874,.039)
                b=q(u,.922,.113)
                steel.rod(a,b,.026,'Casting',14,.035)
                pin(steel,b,X,.055,.026)
                for t in (-1,1):
                    p=b+.037*t*X
                    steel.rod(p,p+.049*s*Y+.047*Z,.018,'Steel',12)
                    steel.bolt(p+.048*s*Y+.04*Z,-s*Y,.009)
            if fwd:
                a=q(.805,.691,.068)
                b=V((3.521,s*.705,3.664))
            else:
                a=q(.649,.6,.078)
                b=V((5.428,s*.512,2.973))
            pin(steel,a,X,.053,.024)
            steel.rod(a-.044*Z,a,.039,'Casting',16,.029)
            actuator(steel,b,a,.032 if fwd else .022)
            pin(steel,b,X,.041,.027)
            if fwd:steel.rod(b,b+Y*.069*s,.031,'Steel',16)
            else:steel.rod(b,PIVOT+Y*.474*s,.024,'Steel',16)
        emit(labels,'Door '+side+' • MK registration',col)
    emit(steel,'Door hinges and closing mechanisms',col)

def sills(source,parent):
    col=collection('NU • Wheel well sills',parent)
    for s,side in SIDES:
        # The source mesh connects two discontinuous runs of the lowest
        # channel by a 1.84 m chord through the recess. Terminate those
        # webs on either side of the wheel and cap both channel ends.
        obj=source['EQ '+side+' • conformal longitudinal channels']
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        crossing=[f for f in bm.faces if max(v.co.x for v in f.verts)-min(v.co.x for v in f.verts)>1.]
        if crossing:
            edges=[e for e in bm.edges if e.calc_length()>1.]
            bmesh.ops.delete(bm,geom=edges,context='EDGES')
            bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=8)
        name='NU • Sill '+side+' • returned longitudinal channels'
        me=bpy.data.meshes.new(name)
        for ma in obj.data.materials:me.materials.append(ma)
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()
        me.update()
        instance(me,name,col)["Source object"]=obj.name
        g=Parts()
        def strip(x,d,z):
            y=(min(.745,.243+.878*(x-1.397))+d)*s
            return skin(x,y,z)
        stations=sorted([*span(1.663,3.456,51),1.96877])
        g.rows([[strip(x,d,h) for d,h in [(.033,.039),(.061,.039),(.061,.054),(.047,.054),
                                           (.047,.076),(.035,.076)]] for x in stations],
               'Primer',s=False,cap=True,rev=s<0)
        for x in span(1.692,3.425,15):
            p=strip(x,.035,.062)
            g.bolt(p,-s*Y,.006,'Zinc')
        emit(g,'Sill '+side+' • wheel recess angle',col)

def build(source,parent):
    col=collection('NU • Nose wheels and lower leg',parent)
    wheels(source,col)
    strut(source,col)
    col=collection('NU • Retraction and supports',parent)
    mount(col)
    uplock(col)
    doors(parent)
    sills(source,parent)
