"""Fitted sleeping modules. This arrangement coexists with the upright cabin
and the earlier compressed recliner motion. All measurements in metres.
"""
from pathlib import Path
import math
from math import sin,cos,pi,sqrt,exp
from collections import defaultdict
import bpy
import numpy as np
from mathutils import Vector
import seats
from seats import Parts,pad,rose,line,monitor,rounded
from berths import U,FIRST,BUSINESS,RUN,edges,plan
from studio import collection

def material_bank():
    # Keep the original material identities and all their embedded images.
    factory=seats.finish
    def reuse(name,*a,**kw):
        return bpy.data.materials.get('Cabin | '+name) or factory(name,*a,**kw)
    try:
        seats.finish=reuse
        seats.finishes()
    finally:seats.finish=factory
    seats.M.update(
        snow=reuse('Bedding • cotton duvet','faf9f5',.82,0,875),
        pique=reuse('Bedding • silver pique','ceccd0',.83,0,685),
        ticking=reuse('Bedding • ivory piping','e3ded6',.81,0,945),
        oxford=reuse('Bedding • night blue twill','1e2e51',.85,0,825),
        ash=reuse('Bedding • heather reverse','777986',.88,0,922),
        cuff=reuse('Bedding • blanket tape','adadbb',.75,0,835),
        indigo=reuse('Bedding • suede inlay','37425b',.58,0,460),
        silk=reuse('Bedding • jacquard sash','d6bea4',.51,0,481),
        asleep=reuse('Bedding • sleeping display','0d1320',.21,.06),
        amber=reuse('Bed locator • warm white','fdf0c2',.34,light=.8),
    )

def clamp(x):return max(0.,min(1.,x))
def sm(x):
    x=clamp(x);return x*x*(3-2*x)
def mix(a,b,x):return a+(b-a)*x
def samples(a,b,n,extra=()):
    return sorted(set([round(q,8) for q in line(a,b,n)]+[p for p in extra if a<p<b]))

def loft(g,m,spans,outline,bottom,top,r=.012,q=3,end=.004,detail=4):
    # Bevelled variable-width extrusion with rolled end caps.
    x0,x1=spans[0],spans[-1]
    d=min(end,(x1-x0)*.20,r*.82)
    stations=[(x0+d*(1-cos(t)),d*(1-sin(t)))for t in line(0,pi/2,q)]
    stations.extend((x,0.)for x in spans if x0+d+1e-6<x<x1-d-1e-6)
    stations.extend((x1-d*(1-cos(t)),d*(1-sin(t))) for t in reversed(line(0,pi/2,q)))
    old=None
    for x,swell in stations:
        l,h=outline(x)
        a=bottom(x) if callable(bottom) else bottom
        b=top(x) if callable(top) else top
        r0=min(r,(h-l)*.49,(b-a)*.49)
        offset=min(swell,.86*r0)
        ring=[g.point((x,(l+h)*.5+y,(a+b)*.5+z))for y,z in rounded(h-l-2*offset,b-a-2*offset,r0-offset,detail)]
        if old is None:g.face(ring[::-1],m)
        else:g.bridge(old,ring,m)
        old=ring
    g.face(old,m)

def piping(g,m,path,x0,x1,count=56,r=.0012):
    g.tube(m,[path(i) for i in line(x0,x1,count)],r,6)

def layers(g,b):
    # The underside is built as four adjacent cushions on sliding tracks and
    # a permanently supported ottoman. The continuous topper spans the joins.
    first=b.first;L=b.run;level=.528 if first else .442
    def inner(x,offset):
        a,c=b.outline(x)
        return a+offset,c-offset
    stops=(0.,.438,.823,1.359,L) if first else (0.,.420,.826,1.346,L)
    for k,(a,c) in enumerate(zip(stops,stops[1:])):
        st=samples(a+.003,c-.003,16)
        loft(g,'cocoa' if first else 'dark',st,lambda x:inner(x,.021),.063,level-.143,.018)
        loft(g,'pewter',st,lambda x:inner(x,.014),level-.155,level-.129,.007)
        loft(g,'F' if first else 'C',st,lambda x:inner(x,.003),level-.135,level-.034,.035)
        for side in (-1,1):
            def bearer(x):
                l,h=b.outline(x);y=(l+.054 if side<0 else h-.054)
                return y-.021,y+.021
            loft(g,'pewter',st,bearer,.009,.071,.008,2,.002,2)
            for x in (a+.06,c-.06):
                y=sum(bearer(x))*.5
                # Pads land on carpet or on the shallow extrusion and leave
                # room for the countersunk screws in each measured rail.
                rails=(.18,.812,1.844,2.403) if first else (.22,.55,1.507,2.378)
                offset=abs(b.y+b.side*y)
                z0=.0027 if min(abs(offset-v) for v in rails)<.046 else .0001
                g.box('black',(x,y,(.026+z0)/2),(.069,.052,.026-z0),.008,.003,n=2,s=1)
                g.tube('pewter',[(x,y,.025),(x,y,.033)],.014,12)
                g.tube('chrome',[(x,y,.033),(x,y,.038)],.009,6)
    if first:
        for i in (-1,1):
            g.box('cocoa',(.24,i*.39,.251),(.41,.026,.267),.021,.008,1,n=6)
            g.box('gold',(.268,i*.404,.296),(.181,.009,.027),.009,.003,1)
            g.box('cocoa',(.268,i*.409,.293),(.14,.004,.013),.004,.001,1)
    # Exact foot and head locations are retained on the centreline.
    st=samples(0.,L,76)
    loft(g,'linen' if first else 'pique',st,b.outline,level-.054,level,.014,4,.012)
    for sign in (-1,1):
        def seam(x):
            l,h=b.outline(x)
            return x,l if sign<0 else h,level-.019
        piping(g,'thread',seam,.012,L-.012,86,.0016)
    return level

def textile(g,mat,fn,nu,nv,depth,edge,welt=None):
    """Quilted volume bounded by two continuous sampled faces and turned hems."""
    grids=[]
    for j in range(2):
        grid=g.surface(mat if not j else edge,
            lambda u,v:fn(u,2*v-1,depth*j),nu,nv,flip=bool(j))
        if j:grid=[q[::-1]for q in grid]
        grids.append(grid)
    def outline(a):
        return a[0][:-1]+[row[-1] for row in a[:-1]]+a[-1][:0:-1]+[row[0] for row in a[:0:-1]]
    top,back=(outline(q)for q in grids)
    old=top
    for t in (.26,.68):
        loop=[]
        for i in top:
            u,v=g.uv[i]
            loop.append(g.point(fn(u,2*v-1,t*depth)))
        g.bridge(loop,old,edge);old=loop
    g.bridge(back,old,edge)
    if welt:
        g.tube(welt,[fn(g.uv[i][0],g.uv[i][1]*2-1,.37*depth)for i in top],.00145,7,closed=True)

def dressing(g,b,z):
    first=b.first;phase=b.variant*1.173;L=b.run
    # Compressed feather pillows, pinched corners, an Oxford border and
    # grouped stress lines around the stitch-down.
    ph=L-(.268 if first else .195);pw=.627 if first else .303
    def over(u,v,t):
        x=ph+(.235 if first else .160)*u-.009*v+.008*sin(3*v+phase)*(1-u*u)
        a,c=b.outline(x)
        y=(0 if first else .5*(a+c))+.5*pw*v
        support=(1.-u**4)*(1.-v**4)
        pinch=.006*cos(u*18+v*5+phase)*(abs(v)**6)+.006*sin(v*23-4*u)*abs(u)**5
        seam=.006*exp(-((max(abs(u),abs(v))-.87)*50)**2)
        top=z+.026+(.116 if first else .086)*support**.7+pinch-seam+.006*sin(4*u+phase)*cos(v*pi/2)
        bottom=z+.002+.008*abs(u*v)**4
        return x,y,mix(top,bottom,t/.07)
    pad(g,'snow' if first else 'cuff',over,.47 if first else .32,pw,.029,.07,45,38,'thread')
    for axis in (0,1):
        for s in (-1,1):
            def casing(u):
                return over(u,s*.863,-.00075)if not axis else over(s*.863,u,-.00075)
            piping(g,'thread',casing,-.858,.858,44,.00068)
    z0=z+.005
    def width(x,margin):
        l,h=b.outline(x)
        return l+margin,h-margin
    reach=(1.469 if first else 1.22)+.04*sin(phase)
    foot=.021 if first else .048
    thickness=.066 if first else .039
    def make(u,v,t):
        # The sheet is tucked in at both long edges. The doubled-over top
        # edge is oblique and varies separately at every second place.
        flap=reach+.057*v+.016*sin(3*v+phase)+.013*v*v
        x=mix(foot+.015*v**2,flap,u)
        l,h=width(x,.007)
        a=.5*(v+1)
        y=mix(l,h,a)+.0023*sin(24*u+phase)*v**5
        rim=abs(v)**9
        compression=.52*rim+.42*(1-u)**10
        lift=thickness*(1.-compression)
        ripple=(.0023*sin(17*v+9*u+phase)+.0021*sin(27*v-3*u)+.0017*cos(28*u+3*v))
        diagonal=(.010*exp(-((u+.055*v-.34)*16)**2)+.012*exp(-((u-.085*v-.71)*21)**2))
        edge=.005*(cos(38*u-3*v+phase)+.6*sin(69*u))*abs(v)**4
        grid=(.0045 if first else .002)*((.5+.5*cos(pi*14*u))**9+(.5+.5*cos(pi*5*v))**10)
        # Loose gathers travel diagonally across the cover from the folded
        # edge and side seams. Short creases pucker along the stitched rows.
        scallop=.53+.47*cos(6*v+phase)
        relief=(.0085 if first else .0052)*(
             .81*sin(37*u+6*v+3*sin(7*u+v)+phase)*(.24+.76*scallop)
            +.56*sin(47*u-8*v+phase+5*sin(2.4*v+phase))*abs(v)**2
            +.53*sin(16*v-14*u+1.6*sin(8*v+u*5)+phase)*(.24+.76*u**2)
            +.24*cos(32*v+28*u+2.6*cos(18*u+phase)))
        # Pinched corners and a diagonal, turned-under hem.
        dart=((u-.72+.16*v)*25)
        knee=.020*exp(-dart*dart)*abs(v)**2
        cord=cos(4.5*v+phase+5.4*u)
        drape=.006*cord*abs(v)**6+.0085*(1.-abs(v)**2)*sin(9*u+phase)
        h0=max(z+.008,z0+.018+lift+ripple+diagonal+edge-grid+relief+knee+drape)
        return x,y,mix(h0,z+.0015+.002*rim,t/thickness)
    textile(g,'snow' if first else 'oxford',make,132 if first else 102,60 if first else 48,thickness,'ticking' if first else 'ash','thread' if first else 'cuff')
    for v in (-.966,.966):
        piping(g,'ticking' if first else 'cuff',lambda u:make(u,v,-.0009),.012,.98,76,.00087)
    if first:
        for v in (-.6,-.2,.2,.6):
            piping(g,'ticking',lambda u:make(u,v,-.0004),.011,.86,75,.00048)
    # A contrasting reverse resolves the rolled boundary in grazing light.
    def fold(u,v,t):
        tau=.867+.131*u-.007*v
        x,y,h=make(tau,v*.986,0)
        return x-.007*(1.-u),y,h+.006+.008*sin(pi*u)+.006*exp(-((u-.81)*9)**2)-t
    textile(g,'linen' if first else 'ash',fold,25,40,.006,'ticking' if first else 'pillow','thread')
    piping(g,'ticking' if first else 'cuff',lambda v:fold(.14,v,-.0017),-.97,.97,44,.001)
    # Fastening webbing rests on the modelled blanket contour.
    center=.68+.024*cos(phase)
    def strap(u,v,t):
        a=center+.018*(2*u-1)+.018*v
        x,y,h=make(a,v*.990,0.)
        return x,y,h+.004-t
    textile(g,'belt',strap,5,45,.0028,'belt')
    for a in (.061,.939):
        piping(g,'stitch',lambda v:strap(a,v,-.0005),-.97,.97,42,.00043)
    x,y,h=strap(.50,.07,0.)
    g.box('chrome',(x,y,h+.006),(.055,.078,.013),.006,.002,n=5)
    g.box('pewter',(x,y+.004,h+.014),(.050,.069,.005),.006,.001,n=5)
    g.box('chrome',(x,y+.014,h+.017),(.036,.044,.002),.004,.0007,n=5)
    if first:
        g.box('taupe',(x,y+.006,h+.0185),(.018,.016,.0018),.0025,.0006)
    g.box('navy',(.449,b.outline(.449)[1]-.016,z+.014),(.031,.024,.004),.003,.001)
    g.box('ochre',(.441,b.outline(.449)[1]-.014,z+.017),(.004,.016,.002),.001,.0004)

def display(g,x,y,z,width,first=False):
    # Recessed monitor, standby indicator and a slim literature ledge.
    back=width+.101
    g.box('taupe' if first else 'shell',(x-.057,y,z),(.089,back,.412 if first else .358),.035,.013,0,n=7,s=3)
    g.box('cocoa' if first else 'pewter',(x-.034,y,z),(.054,back-.032,.385 if first else .312),.022,.008,0,n=5)
    monitor(g,x,y,z,width,'F' if first else 'C',-.043)
    g.box('chrome',(x-.023,y,z-(.205 if first else .184)),(.058,back-.052,.017),.008,.003)
    g.placard('warning',x+.0065,y,z-(.205 if first else .184),.135,.018)
    g.tube('amber',[(x+.006,y+.111,z-.182),(x+.009,y+.111,z-.182)],.0019,8)

def suite(g,b,z):
    # The rose and adjustable reading lamp retain the aircraft's locations.
    L=b.run
    # Overhead-hung monitor and the four-layer front wall.
    g.box('taupe',(-.036,.061,.649),(.034,.952,1.255),.063,.012,0,n=7,s=3)
    g.box('pearl',(-.017,.061,.837),(.018,.904,.768),.061,.007,0,n=7,s=3)
    g.box('cocoa',(.005,0,.952),(.036,.747,.503),.038,.011,0,n=6,s=3)
    display(g,.101,0,.959,.563,True)
    g.box('taupe',(L+.004,.059,.648),(.011,.941,1.26),.072,.004,0,n=6)
    g.box('cocoa',(L-.004,.007,.906),(.012,.791,.686),.061,.005,0,n=7)
    for y in (-.365,.378):
        piping(g,'silk',lambda t:(L-.012,y,t),.616,1.193,32,.001)
    # Maple, leather and fine brass seams along the uninterrupted side ledge.
    g.box('cocoa',(1.02,.480,.038),(2.05,.138,.074),.018,.006,n=5)
    g.box('wood',(1.016,.481,.346),(2.033,.148,.589),.036,.008,1,n=7)
    for m,ht,w,h in [('gold',.639,.152,.014),('cocoa',.658,.147,.024),('pearl',.681,.156,.037)]:
        g.box(m,(1.02,.481,ht),(2.049,w,h),.017,.005,n=5)
    for j,(a,c) in enumerate(((.027,.466),(.471,.814),(.819,1.323),(1.328,1.738),(1.743,2.025))):
        x=.5*(a+c)
        g.box('gold',(x,.481,.701),(c-a,.148,.006),.008,.002,n=4)
        g.box('wood' if j<2 or j==4 else 'cocoa',(x,.481,.707),(c-a-.007,.141,.010),.006,.002,n=5)
    g.box('black',(1.212,.481,.716),(.164,.113,.013),.014,.004,n=5)
    g.box('cocoa',(1.216,.481,.724),(.148,.105,.006),.012,.002,n=5)
    for j in range(3):
        g.tube('gold',[(1.109,.451+j*.028,.711),(1.109,.451+j*.028,.716)],.0052,12)
        g.tube('pewter',[(1.109,.451+j*.028,.716),(1.109,.451+j*.028,.718)],.0036,12)
    # Folding privacy curtain with rolled, stitched top edge.
    g.box('taupe',(1.225,-.416,.354),(1.61,.024,.653),.052,.008,1,n=6)
    g.box('trim',(1.219,-.415,.509),(1.579,.032,.034),.014,.004,n=5)
    def veil(t):
        return .865+.38*sm((t-.35)/.97)+.039*sm((t-1.11)/.34)
    span=samples(.186,2.048,44)
    loft(g,'taupe',span,lambda x:(-.426,-.410),.57,veil,.006,2,.002,2)
    loft(g,'gold',span,lambda x:(-.428,-.408),lambda x:veil(x)-.024,lambda x:veil(x)-.015,.003,2,.001,2)
    loft(g,'cocoa',span,lambda x:(-.428,-.408),lambda x:veil(x)-.012,lambda x:veil(x)+.006,.004,2,.001,2)
    for height in (.034,.04):
        piping(g,'silk',lambda x:(x,-.409,veil(x)-height),.244,1.997,62,.00058)
    # The divider between the centre pair is shared. The individual head
    # cove also carries a chamfered light strip and a flexible reading spot.
    if b.station[-1] in 'DG':
        g.box('taupe',(1.027,.563,.835),(2.057,.017,.879),.066,.005,1,n=7)
        g.box('pearl',(1.024,.562,1.278),(2.036,.019,.016),.007,.003)
    else:
        g.box('taupe',(1.689,.563,.853),(.739,.018,.792),.071,.006,1,n=7)
    g.box('cocoa',(1.686,.526,.995),(.728,.034,.436),.034,.009,1,n=6)
    g.box('gold',(1.687,.504,1.174),(.561,.010,.014),.005,.002)
    g.box('amber',(1.687,.498,1.172),(.542,.005,.006),.002,.001)
    x=(13.93 if b.station[0]=='1' else 16.01)-b.x
    rose(g,x-1.151,.478,.714)
    g.box('gold',(x+.171,.487,.943),(.179,.042,.087),.019,.005,1,n=5)
    g.box('black',(x+.171,.461,.943),(.163,.013,.072),.016,.003,1,n=5)
    for j in range(4):
        xx=x+.114+.038*j
        g.box('trim',(xx,.452,.943),(.031,.006,.046),.004,.002,1,n=4)
        g.box('cocoa',(xx,.448,.943),(.025,.003,.039),.004,.001,1,n=4)
        g.tube('amber',[(xx,.445,.951),(xx,.447,.951)],.0019,8)

def business(g,b,z):
    L=b.run
    # Splayed beds above a central seat beam. A quarter-metre toe slot
    # extends beside the adjacent head position instead of stopping at it.
    def outer(x,off,thick):
        y=edges(x)[1]+off
        return y,y+thick
    def inner(x,off,thick):
        y=edges(x)[0]-off
        return y-thick,y
    # The monitor is on the outside of the next head cove. Its housing and
    # the pocket below sit behind the end of the bed in front, above the toe
    # tunnel. A free-standing cabinet substitutes for the cove at the two
    # breaks in the cabin. The front entrance is kept open below the ledge.
    front=int(b.station[:-1]) in (10,21)
    back=(.328 if front else L-b.pitch+.020)
    cy=.378
    x=back+.138
    if front:
        # Keep the inside wall of the cubby lined up with the flexible pad.
        sp=samples(.022,.392,22)
        loft(g,'shell',sp,lambda a:inner(a,.001,.008),.006,.842,.004,3,.0025,3)
        loft(g,'shell',sp,lambda a:outer(a,.002,.013),.006,.844,.005,3,.003,3)
        g.box('shell',(.017,.119,.413),(.027,.238,.816),.024,.007,0,n=4)
        g.box('belt',(.032,.118,.612),(.009,.186,.265),.023,.003,0,n=4)
        g.box('shell',(.174,.392,1.010),(.312,.495,.548),.068,.022,0,n=7,s=4)
        g.box('trim',(.187,.392,.749),(.335,.48,.01),.007,.004)
        g.box('shell',(.185,.22,.756),(.345,.339,.082),.028,.012)
        for t in range(8):
            g.box('dark',(.065+t*.028,.642,.896),(.015,.006,.094),.006,.002,1)
    g.box('shell',(back+.031,cy,1.031),(.061,.524,.479),.056,.017,0,n=7,s=4)
    g.box('pewter',(back+.05,cy,1.075),(.036,.498,.378),.045,.012,0,n=6,s=4)
    display(g,x,cy,1.079,.382)
    # Literature recess, shelf lip and trim below the display.
    g.box('black',(back+.068,cy,.833),(.029,.448,.095),.017,.006,0,n=5)
    g.box('navy',(back+.085,cy+.014,.831),(.009,.293,.074),.006,.002,0)
    g.placard('card',back+.091,cy-.025,.836,.198,.090)
    g.box('shell',(back+.102,cy,.798),(.035,.489,.079),.014,.005,0,n=6)
    g.box('trim',(back+.119,cy,.836),(.008,.467,.009),.004,.003,0,n=6)
    # Heel-bay downlight and a raised suede lining around the foot aperture.
    g.box('dark',(back+.068,cy,.769),(.063,.353,.013),.005,.003)
    g.box('amber',(back+.069,cy-.069,.762),(.026,.106,.005),.007,.002)
    for sign in (-1,1):
        def bound(a):
            k=edges(a)[1 if sign>0 else 0]+sign*.004
            return k-.004,k+.004
        span=samples(.029 if not front else .393,back+.134,16)
        loft(g,'indigo',span,bound,.086,.626,.003,2,.002,3)
        piping(g,'ash',lambda a:(a,sum(bound(a))/2,.625),span[0],span[-1],26,.0037)
    # The forward face is upholstered over the electronics shroud.
    g.box('shell',(L+.005,.493,.702),(.025,.344,1.191),.047,.008,0,n=6,s=3)
    g.box('shell',(L+.006,.231,1.027),(.022,.212,.527),.044,.007,0,n=6,s=3)
    g.box('saddle',(L-.013,.493,.935),(.018,.331,.673),.044,.006,0,n=7)
    g.box('trim',(L+.004,.493,1.293),(.022,.318,.017),.007,.003)
    g.box('saddle',(L-.010,.228,1.016),(.018,.204,.502),.039,.006,0,n=7)
    for a in range(2):
        piping(g,'stitch',lambda t:(L-.0222,.355+a*.0028,t),.667,1.205,30,.00074)
    g.box('dark',(L-.024,.528,.975),(.022,.172,.037),.013,.005,0,n=5)
    g.box('chrome',(L-.033,.528,.975),(.012,.153,.028),.012,.003,0,n=6)
    g.box('amber',(L-.04,.528,.970),(.009,.071,.011),.005,.002,0,n=6)
    for sign,edge in ((1,outer),(-1,inner)):
        def hi(x):return .689+.577*sm((x-1.531)/.352 if sign<0 else (x-1.286)/.498)
        start=1.317 if sign<0 else 1.292
        span=samples(start,L,30)
        boundary=lambda x:edge(x,.001,.012)
        loft(g,'shell',span,boundary,.078,hi,.004,2,.002,2)
        loft(g,'pewter',span,lambda x:edge(x,0.,.014),
            lambda x:hi(x)-.018,lambda x:hi(x)-.007,.003,2,.0018,2)
        padedge=lambda x:edge(x,-.008,.010)
        loft(g,'saddle' if sign<0 else 'indigo',span,padedge,.622,lambda x:hi(x)-.039,.004,2,.001,2)
        piping(g,'stitch',lambda x:(x,sum(padedge(x))*.5-sign*.0051,hi(x)-.055),start+.035,L-.035,40,.00058)
    # Long sculpted console fitted to the cabin side of the mattress.
    a,c=.578,1.291
    def edge0(x):
        lo,hi=edges(x)
        return hi+.004,hi+.057
    spans=samples(a,c,32)
    loft(g,'shell',spans,edge0,.051,.618,.018)
    loft(g,'trim',spans,lambda x:outer(x,.002,.058),.610,.656,.009)
    loft(g,'dark',spans,lambda x:outer(x,.005,.052),.652,.684,.014)
    for j in (-1,1):
        piping(g,'stitch',lambda x:(x,edges(x)[1]+.030+j*.014,.6843),a+.027,c-.032,38,.00057)
    for x in (.834,.904,.974):
        for m,r,h in [('trim',.014,.005),('black',.011,.008),('amber' if x==.834 else 'pewter',.002,.009)]:
            y=edges(x)[1]+.030
            g.tube(m,[(x,y,.684),(x,y,.684+h)],r,14)
    # Inner arm stows at mattress height beside the open aisle entry.
    st=samples(1.034,1.299,23)
    loft(g,'shell',st,lambda x:inner(x,.003,.024),.023,.375,.010)
    loft(g,'dark',st,lambda x:inner(x,.002,.029),.362,.416,.011)
    for x in (1.078,1.163):
        lo=edges(x)[0]
        g.box('pewter',(x,lo-.021,.096),(.065,.015,.059),.006,.003,1)
    # Water bottle recess and socket under the console.
    for x in (.672,.699):
        y=edges(x)[1]+.062
        g.tube('dark',[(x,y,.502),(x,y+.003,.502)],.009,14)
        g.tube('trim',[(x,y+.003,.502),(x,y+.004,.502)],.006,14)

def mesh(b):
    g=Parts()
    level=layers(g,b)
    dressing(g,b,level)
    if b.first:suite(g,b,level)
    else:business(g,b,level)
    # Mirror the furniture on the opposite side of the cabin. The printed
    # graphics are counter-mirrored so that all notices still read correctly.
    if b.side<0:
        g.v=[(x,-y,z)for x,y,z in g.v]
        g.f=[tuple(reversed(f))for f in g.f]
        g.uv={i:(1.-u,v)for i,(u,v)in g.uv.items()}
    desc=('F' if b.first else 'C')+' • '+str(b.side)+' / '+str(b.variant)
    return g.mesh('Sleep • '+desc)

def name(o):
    return o.get('Overnight source',o.name)

def fitted(s,alternate=None):
    material_bank()
    all_beds=list(plan())
    beds={}
    shared={}
    c=collection('46   First Class • eight suites',s.collection)
    d=collection('46   Business Class • thirteen rows',s.collection)
    for b in all_beds:
        key=(b.pair,b.side,abs(b.y),b.pitch,b.variant,b.station[0] if b.first else int(b.station[:-1]) in (10,21))
        if key not in shared:shared[key]=mesh(b)
        o=bpy.data.objects.new('Bed • '+b.station,shared[key])
        (c if b.first else d).objects.link(o)
        o.location=(b.x,b.y,U)
        o['seat_id']=b.station;o['travel_class']='First' if b.first else 'Business'
        o['Bed axis, metres']=b.length;o['Pair']=b.pair
        a,h=b.spine();o['Foot']=list(a);o['Head']=list(h)
        beds[b.station]=o
    return beds,[c,d]

def changes(base):
    # The aft Business bulkhead uses a shallow forward-facing locker in
    # place of the deep coat unit fitted to the earlier upright study.
    for o in base.objects:
        if o.name=='U • Closets, end walls & relief insignia':
            n=o.copy();n.data=o.data.copy();n.name='Night layout • Compact upper closets'
            assert np.allclose(np.array(o.matrix_world),np.eye(4))
            v=np.empty((len(n.data.vertices),3),'f')
            n.data.vertices.foreach_get('co',v.ravel())
            u=(v[:,0]>41.35)&(v[:,0]<42.405)&(np.abs(v[:,1])>1.3)
            assert u.sum()>200
            v[u,0]=41.452+(v[u,0]-41.452)*.216
            n.data.vertices.foreach_set('co',v.ravel());n.data.update()
            yield o.name,n
        if o.name=='U • Gathered cabin dividers':
            n=o.copy();n.data=o.data.copy();n.name='Night layout • Vestibule drapes'
            assert np.allclose(np.array(o.matrix_world),np.eye(4))
            v=np.empty((len(n.data.vertices),3),'f')
            n.data.vertices.foreach_get('co',v.ravel())
            u=(v[:,0]>42)&(v[:,0]<42.7)
            assert u.sum()>150
            v[u,0]-=.702
            n.data.vertices.foreach_set('co',v.ravel());n.data.update()
            yield o.name,n

def remove(o,ids,parts):
    ident=name(o)
    if ident in parts:return True
    if o.get('seat_id') in ids or ident in ids:return True
    if ident.startswith('Locator • ') and ident.split(' • ')[1] in ids:return True
    if ident.startswith('Upper • Forward screen'):return True
    return False

def standalone(base):
    s=bpy.data.scenes.new('46   Turndown • Upper deck')
    s.use_fake_user=True
    s.world=base.world
    bpy.context.window.scene=s
    beds,cols=fitted(s)
    parts=dict(changes(base))
    assert len(parts)==2,parts
    mod=collection('46   Upper deck • Wardrobes',s.collection)
    for o in parts.values():mod.objects.link(o)
    cols.append(mod)
    return s,beds,cols,parts
