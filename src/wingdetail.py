"""Structures ahead and aft of the wet box, with fourteen primary actuators
per wing. Geometry is schematic, fitted to the local airfoil. Circuit split
and EBHA/EHA locations follow D. Van Den Bossche, A380 Flight Controls p21.
"""
from studio import *
from foils import *
from ribs import section_line, spars, limit
from highlift import SLATS, SPOILERS, TRAILING, TRACKS
from wings import leading, trailing, spoiler
from types import SimpleNamespace
A=SimpleNamespace()

def finish():
    A.web=mat('Wing • Rib web','82967b',.386,.364)
    A.edge=mat('Wing • Return flange','afbea0',.38,.33)
    A.coat=mat('Wing • Chromate casing','d6d3ad',.32,.42)
    A.black=mat('Wing • Neoprene sleeve','263238',.48,.13)
    A.bronze=mat('Wing • Iridescent bronze','a4875b',.28,.70)
    A.red=mat('Wing • Witness stripe','9d3e2d',.394,.13)
    A.blue=mat('Wing • Plated connector','337099',.28,.64)
    A.loom=mat('Wing • Woven shield','484b45',.52,.38,noise=(913,.166,.00025))
    A.green=mat('Wing • Green ident','208362',.36,.27)
    A.yellow=mat('Wing • Yellow ident','e4c444',.36,.27)

def web(b,s,y,chord_lims,structure='fixed',n=1):
    # A scalloped lightening hole goes all the way through each bay.
    # Spanwise offsets are recomputed on the local airfoil through every bend.
    def p(t,f,dy):
        yy=y+dy
        x=mix(*chord_lims(yy),t)
        if structure=='fixed':lo,hi=limit(x,yy)
        else:lo,hi=wing(x,yy)+.022,wing(x,yy,True)-.023
        return Vector((x,s*yy,mix(lo,hi,f)))
    w0,w1=chord_lims(y)
    if w1-w0<.069:return False
    th=.0046 if y>13 else .0074
    for i in range(n):
        u=(i+.5)/n;z=(p(u,1,0)-p(u,0,0))[2]
        dx=min(.305/n,.31*z/(w1-w0));dz=min(.286,.39*(w1-w0)/n/z)
        def contour(rad,dy):
            pts=[]
            for a,c in circle(20):
                f=.5/max(abs(a),abs(c))
                pts.append(p(u+a*(dx*rad if rad else f/n),.5+c*(dz*rad if rad else f),dy))
            return pts
        for sign in (-1,1):
            b.grid([contour(0,sign*th),contour(1,sign*th)],A.web,True,s=False,rev=sign==s)
            b.grid([contour(1.13,sign*(th+.00045)),contour(1.054,sign*(th+.0031)),
                    contour(1,sign*(th+.013))],A.edge,True,rev=sign==s)
        b.grid([contour(1,th+.013),contour(1,-th-.013)],P.al,True,rev=s>0)
    for k in (0,1):
        for d in (-1,1):
            rows=[]
            for h in np.linspace(.035,.965,13) if k else np.linspace(.02,.98,13):
                if k:
                    r=[p(h,.983 if d>0 else .017,dy) for dy in [-.025,.025]]
                    rows.append(r+[v-Vector((0,0,.009*d)) for v in reversed(r)])
                else:
                    t=.987 if d>0 else .013
                    r=[p(t,h,dy) for dy in [-.022,.022]]
                    rows.append(r+[v-Vector((.008*d,0,0)) for v in reversed(r)])
            b.grid(rows,A.edge,True,cap=True,s=False,rev=(d==s)==bool(k))
    for f in (.138,.864):
        for t in (.055,.945):
            a=p(t,f,th);b.cylinder(a,p(t,f,th+.006),.008,P.rivet,6)
    return True

def auxiliary_ribs(col,s,side,drives):
    nose=Batch();mid=Batch();aft=Batch();flap=Batch()
    tracks=[mix(a,b,u) for k,a,b in SLATS if k.startswith(('Slat','Droop')) for u in (.193,.793)]
    nacelles=[t[0] for t in TRACKS]
    # Avoid panel breaks and slat tracks. These webs are fitted inside the
    # individual panels, leaving the space between the two hinge ears.
    def lead(y):
        a,c=chord(y)
        return a+c*leading(y)
    def back(y):
        a,c=chord(y)
        return a+c*trailing(y)
    def lip(y):
        a,c=chord(y)
        return a+max(.041,c*.006),lead(y)-.158
    def fixed(y):return lead(y)+.147,spars(y)[0]-.086
    def rear(y):return spars(y)[2]+.187,back(y)-.056
    def control(y):
        a,c=chord(y)
        return back(y)+.055,a+c*.941
    counts=[0]*4
    for name,l,r in SLATS:
        l=max(4.21,l)
        for y in np.linspace(l+.117,r-.117,max(2,round((r-l)/.557)+1)):
            if any(abs(y-u)<.182 for u in tracks):continue
            counts[0]+=int(web(nose,s,y,lip,'nose',n=2 if y<15 else 1))
    for i in range(1,49):
        _,yf,_,ya=section_line(i)
        if yf>4.33 and min(abs(yf-t) for t in tracks)>.137:
            counts[1]+=int(web(mid,s,yf,fixed,n=2 if yf<8.98 else 1))
        if i>=5 and 5.85<ya<37.73:
            for d in [0]:
                ys=ya+d
                for delta in [0.,-.16,.16,-.266,.266]:
                    ys=ya+delta
                    if min(abs(ys-t) for t in drives)>.265 and min(abs(ys-t) for t in nacelles)>.336:break
                else:continue
                counts[2]+=int(web(aft,s,ys,rear,n=2 if ys<30 else 1))
    for nm,l,r in TRAILING[1:]:
        l=max(5.04,l)
        for y in np.linspace(l+.12,r-.12,max(3,round((r-l)/.563)+1)):
            if min(abs(y-t) for t in nacelles)<.251:continue
            counts[3]+=int(web(flap,s,y,control,'flap',n=2 if y<16 else 1))
    for i,(b,word) in enumerate([(nose,'Leading edge shells'),(mid,'Forward shear webs'),(aft,'Trailing edge webs'),(flap,'Flap and aileron skeletons')]):
        ob=b.finish(side+' • '+word,col)
        ob['Auxiliary ribs']=counts[i]
    # Anti-ice piccolo tube and couplings within the outboard slats. Scale
    # adapts to both sweep and the increasingly thin tip sections.
    b=Batch()
    for name,l,r in SLATS:
        if 'Slat' not in name:continue
        def duct(y,offset=0):
            a,c=chord(y);x=a+max(.041,c*.006)+.5*(lead(y)-.158-a-max(.041,c*.006))+offset
            fall=max(1-trans(.073,.178,abs(y-st)) for st in tracks)
            return Vector((x,s*y,mix(wing(x,y),wing(x,y,True),.5-.218*fall)))
        xx=np.linspace(l+.078,r-.078,max(3,ceil((r-l)/.036)))
        radius=clamp(.0043*chord(r)[1],.017,.043)
        b.tube([duct(y) for y in xx],radius,P.al,14)
        for y in xx[::10]:
            b.cylinder(duct(y-.009),duct(y+.009),radius+.006,A.bronze,12)
        for y in xx[::5]:
            for d in (-1,1):
                q=duct(y)-Vector((.918*radius,0,.4*d*radius))
                b.cylinder(q-Vector((.003,0,0)),q+Vector((.004,0,0)),.004,A.black,8)
    b.finish(side+' • Slat piccolo tubes and unions',col)


def actuator(col,side,s,y,label,system,electric,is_aileron):
    b=Batch()
    a,c=chord(y)
    r=spars(y)[-1];te=a+c*trailing(y);gap=te-r
    outboard=trans(14,32,y)
    # The short link at the end of the polished rod works a two-ear hinge.
    # Position this along the neutral surface, in the recess behind the spar.
    x0=r+.226
    x1=te-.132 if is_aileron else r+gap*.738
    def h(x,y,t):
        lo,hi=limit(x,y)
        return mix(lo,hi,t)
    p0=Vector((x0,s*y,h(x0,y,.404 if is_aileron else .513)))
    p1=Vector((x1,s*(y-.037),h(x1,y-.037,.484 if is_aileron else .716)))
    axis=(p1-p0).normalized()
    cross=Vector((0,s,0))
    up=axis.cross(cross).normalized()*s
    cross=up.cross(axis).normalized()*s
    orient=Matrix([axis,cross*s,up]).transposed()
    long=(p1-p0).length
    m=min(1.,.52+long*.57,(limit(x1,y)[1]-limit(x1,y)[0])/.264)
    # Fittings taper outboard, maintaining the same part count.
    def p(t,v=0,z=0):return p0.lerp(p1,t)+cross*(v*m)+up*(z*m)
    def box(t,v,z,l,w,d,ma,bev=0):b.box(p(t,v,z),(l*long,w*m,d*m),ma,bev*m,orient,seg=2)
    def turn(t,end,rad,ma,v=0,z=0,n=20,r2=None):
        b.cylinder(p(t,v,z),p(end,v,z),rad*m,ma,n,None if r2 is None else r2*m)
    def ring(t,radius,thick,ma):
        b.ring(p(t),axis,radius*m,thick*m,ma,24,7)
    ident=A.green if system=='G' else A.yellow
    for t0,t1,rad,material in [
            (.012,.143,.047,P.trim),(.087,.137,.071,P.al),(.135,.659,.068,A.coat),
            (.148,.175,.076,P.trim),(.609,.668,.075,P.trim),(.660,.705,.051,P.al),
            (.684,.735,.042,A.black),(.731,.935,.032,P.nickel),(.878,.946,.044,P.trim),(.935,.998,.032,P.al)]:
        turn(t0,t1,rad,material)
    for t in (.181,.579):ring(t,.069,.0044,P.al)
    for t in (.221,.244):turn(t,t+.012,.069,ident)
    for cs,sn in circle(6):
        q,r0=cs*.061,sn*.061
        turn(.091,.118,.0074,P.rivet,q,r0,6)
        turn(.658,.675,.0074,P.rivet,q,r0,6)
    for j in [0,1]:
        t=float(j)
        # Trunnions, rod eye, separate clevis cheeks and castellated nuts.
        b.cylinder(p(t,-.028),p(t,.028),.048*m,P.al,24)
        for d in (-1,1):
            b.cylinder(p(t,d*.028),p(t,d*.061),.056*m,A.web,18)
            b.cylinder(p(t,d*.061),p(t,d*.07),.033*m,P.nickel,20)
            b.cylinder(p(t,d*.07),p(t,d*.088),.024*m,P.trim,6)
            b.cylinder(p(t,d*.088),p(t,d*.091),.012*m,P.al,14)
            end0=p(t,d*.047)
            if j:
                if is_aileron:
                    end1=p(1.047,d*.047,-.009)
                else:
                    end1=p(.944,d*.047,.019)
                    end1.z=limit(end1.x,abs(end1.y))[1]-.02
            else:
                end1=Vector((r+.187,end0.y,h(r+.187,abs(end0.y),.155)))
            b.beam(end0,end1,.024*m,.049*m,A.edge,.004)
    # Trimmed selector valve chest, earthing tab and colour-coded hydraulic leads.
    box(.358,-.083,0,.457,.065,.114,P.trim,.012)
    box(.348,-.102,.045,.399,.086,.041,A.coat,.009)
    box(.385,-.107,.067,.227,.061,.002,A.black)
    for j in range(5):box(.32+j*.021,-.11,.0686,.008,.038,.001,P.rivet)
    for t in (.196,.52):
        for v in (-.126,-.08):
            b.cylinder(p(t,v,.06),p(t,v,.072),.008*m,P.rivet,6)
    for j in range(2):
        t=.247+j*.203;h0=-.097-j*.042
        turn(t-.051,t+.057,.028,P.al,-.147,.002,16)
        b.cylinder(p(t,-.157),p(t,-.184),.022*m,A.bronze,6)
        b.cylinder(p(t,-.184),p(t,-.194),.017*m,ident,12)
        q=p(t,-.193)
        a0=Vector((r+.134,q.y,h(r+.134,abs(q.y),.32+.18*j)))
        b.tube([q,q-cross*.018*m,q-cross*.027*m-axis*.027,q-cross*.021*m-axis*long*.091,
                a0+Vector((.135,.018*s,.024)),a0+Vector((.067,0,.017)),a0],.0096*m,A.loom,8)
        b.cylinder(a0,a0+Vector((.046,0,.012)),.0148*m,P.al,8)
    if electric:
        # Motor / pump, terminal bell, ribbed electronics cooler and signal loom.
        turn(.178,.553,.063,P.al,.092,.008,22)
        turn(.116,.188,.053,P.trim,.092,.008,20)
        turn(.134,.159,.054,A.blue,.092,.008,15)
        turn(.518,.592,.073,A.coat,.092,.008,20)
        for t in (.231,.37,.474):turn(t,t+.018,.065,P.trim,.092,.008,18)
        box(.39,.163,.016,.495,.061,.151,A.black,.006)
        for t in np.linspace(.167,.611,19):
            box(t,.198,.016,.009,.032,.144,P.trim,.0014)
        for j in range(3):
            z=-.043+.055*j
            turn(.601,.66,.017,P.al,.156,z,14)
            turn(.655,.677,.019,A.blue,.156,z,12)
            b.tube([p(.676,.156,z),p(.718,.166,z),p(.734,.198,z),p(.705,.221,z),
                    p(.477,.228,z),p(.179,.222,z),p(.099,.166,z)],.008*m,A.black,8)
    obj=b.finish(side+' • '+label+' • '+('EHA' if is_aileron else 'EBHA')+' '+electric if electric else side+' • '+label+' • hydraulic '+system,col)
    obj['Actuator']=label
    obj['Circuit']=system+' / '+electric if electric and not is_aileron else electric or system
    obj['Kind']=('EHA' if is_aileron else 'EBHA') if electric else 'Hydraulic'

def build(parent,s):
    finish()
    side='L' if s<0 else 'R'
    where='Port' if s<0 else 'Starboard'
    drive=collection(where+' • Flight control mechanisms',parent)
    webs=collection(where+' • Edge structure',parent)
    selected=[]
    for i,(l,r) in enumerate(SPOILERS,1):
        y=mix(l,r,[.625,.478,.553,.329,.451,.48,.611,.261][i-1])
        actuator(drive,side,s,y,'Spoiler '+str(i),'Y' if i%2 else 'G',{5:'E2',6:'E1'}.get(i),False)
        selected.append(y)
    for i,(name,l,r) in enumerate(TRAILING[4:7]):
        for j in range(2):
            y=mix(l,r,[.294,.763][j])
            if i==0 and j==0:y=26.392
            system,electric=[[('G',None),('', 'E2')],[('Y',None),('', 'E1')],[('G',None),('Y',None)]][i][j]
            actuator(drive,side,s,y,name+' '+('A','B')[j],system,electric,True)
            selected.append(y)
    auxiliary_ribs(webs,s,side,selected)

