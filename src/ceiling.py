"""Scalloped ceiling panels, overhead storage and passenger service strips."""
from cabinkit import *
from decks import CABINS,WELL_X,RI,RO,FORWARD
from seats import layout
from itertools import groupby
# Side and centre cabinet limits follow the offset seat banks. The ceiling
# return heights and bin proportions are scaled from AC 2-5-0 pages 2 and 3.
SHELLS={
    M:{'side':[(7.794,15.439,6),(19.811,31.671,10),(33.411,43.431,8),(47.042,52.664,5)],
       'centre':[(11.13,14.467,3),(20.661,30.863,8),(34.351,43.608,8),(46.989,52.4,5)]},
    U:{'side':[(24.25,38.69,11),(42.443,48.501,5),(49.74,52.902,3)],
       'centre':[(24.057,38.154,11),(42.849,49.05,5),(49.641,53.42,3)]}}
def overhead(x,y,z):
    y=abs(y)
    if z==M:
        h=2.393+.053*exp(-((y-1.34)/.655)**2)-.122*trans(2.367,3.126,y)
        return min(z+h, z+2.408+.04*trans(.49,1.337,y))
    h=2.363+.048*exp(-((y-1.13)/.59)**2)-.15*trans(1.841,2.281,y)
    return min(z+h,surface(x,y)-.211,surface(x,y+.211)-.007)
def deck_liners(z,c):
    deck=label(z);upper=z==U
    a=7.459 if upper else 5.432
    b=WELL_X+.04
    sep=11.46 if upper else FORWARD[1]
    B=Batch();T=Batch();Q=Batch()
    outer=2.176 if upper else 3.25
    def yend(x):
        return min(outer,half(x,z+(1.417 if upper else 2.084))-.165)
    def p(x,y,offset=0):
        return (x,y,overhead(x,y,z)+offset)
    for s in (-1,1):
        for start,end,margin in [(a,sep,.725),(sep,b,0)]:
            if z==M and a==start:
                ranges=[(a,6.642,.504),(6.642,sep,margin)]
            else:ranges=[(start,end,margin)]
            for lo,hi,left in ranges:
                X=samples(lo,hi,.146)
                B.grid([[p(x,s*y) for y in np.linspace(left,yend(x),30)] for x in X],C.plain,rev=s<0)
                for x in np.linspace(lo+.008,hi-.011,max(2,round((hi-lo)/1.269)+1)):
                    T.tube([p(x,s*y,-.0017) for y in np.linspace(left,yend(x),33)],.00255,C.grey,5)
                for line in ([.469,1.372,1.761] if upper else [.612,1.625,2.331]):
                    if line<left:continue
                    T.tube([p(x,s*line,-.0009) for x in X],.0024,C.grey,5)
                T.tube([p(x,s*left,-.0017) for x in X],.0032,P.wall,6)
                if margin>0:
                    # Closing strip around the forward well.
                    if upper:
                        B.grid([[p(x,s*left,.014),(x,s*left,max(U-.021,overhead(x,left,z)-.178))] for x in X],P.liner,rev=s>0)
                    else:
                        B.grid([[p(x,s*left,-.01),(x,s*left,7.764)] for x in X],P.liner,rev=s>0)
        # Window header strips and side soffits between bins and windows.
        for start,end,_ in SHELLS[z]['side']+([(12.37,16.722,1)] if upper else []):
            X=samples(start,end,.129)
            def soffit(x):
                def lim(d):return half(x,z+d)-.17
                hz=1.479 if upper else 1.512
                yp=lim(hz)
                y0=min(yp-.032,1.89 if upper else 2.587)
                profile=[(y0,hz+.385),(y0+.059,hz+.294),(y0+.1,hz+.18),(yp-.292,hz+.117),(yp-.213,hz+.073),
                    (yp-.183,hz+.046),(yp-.123,hz+.043),(yp-.08,hz+.051),(yp-.013,hz+.069),(yp+.041,hz+.09)]
                return [(x,s*min(y,lim(h)),z+h) for y,h in profile]
            B.grid([soffit(x) for x in X],lambda i,j:[C.plain,C.shell,C.shell,P.wall,P.wall,C.kick,P.liner,C.shell,P.liner][j],rev=s<0)
            for x in np.linspace(start+.01,end-.01,1+max(2,round((end-start)/1.27))):
                T.tube(soffit(x),.0025,C.grey,5)
        # The valance folds back on itself, with the diffuser facing the aisle.
        for st,en,aisle,k in CABINS[z]:
            for inner in [True,False]:
                start,end=st,en
                if start==42.4:start=42.706 if inner else 42.47
                if start==11.589:start=12.345 if not inner else 12.489
                if k=='F':
                    pos=.328 if inner else 1.517
                elif upper:
                    pos=.386 if inner else 1.342
                else:
                    pos=.393 if inner else 2.397
                sign=s*(1 if inner else -1)
                if inner:
                    if k=='W':start=max(start,11.02)
                    if z==M and k=='Y' and start<25:start=max(20.64,start)
                xx=samples(start,end,.149)
                def point(x,u,v):
                    y=s*pos+sign*u
                    h=overhead(x,y,z)
                    # Standard bin head and first-class lighting spline.
                    if upper and not inner and k!='F':v*=.39
                    return (x,y,h-v)
                prof=[(-.143,-.019),(-.118,.031),(-.112,.074),(-.101,.129),(-.082,.157),
                      (-.045,.172),(.003,.172),(.021,.158),(.027,.12),(.04,.109),(.116,.08),(.127,.055),(.107,.036),(.077,.024)]
                B.grid([[point(x,u,v) for u,v in prof] for x in xx],
                        lambda i,j:[P.liner,P.liner,P.wall,C.shell,C.shell,P.liner,P.liner,C.mid,P.wall,C.valance,C.valance,C.shell,P.liner][j],s=True,rev=sign<0)
                for x in np.linspace(start,end,1+max(2,round((end-start)/1.275))):
                    T.tube([point(x,u,v+.001) for u,v in prof[1:]],.0022,C.grey,5)
        # Junction covers and flush lights over vestibules and galleys.
        for x in (UD if upper else MD):
            y=(1.133 if upper else 1.434)*s
            for xx in (x-.367,x+.367):
                h=overhead(xx,y,z)-.014
                Q.ring((xx,y,h),(0,0,1),.064,.009,P.satin,26,6)
                Q.cylinder((xx,y,h+.018),(xx,y,h-.003),.059,P.lamp,22)
            yy=(1.55 if upper else 1.88)*s
            h=overhead(x,yy,z)-.017
            Q.box((x,yy,h-.058),(.051,.399,.148),C.shell,.018)
            for sign in (-1,1):decal(Q,'exit',(x+sign*.026,yy,h-.064),(sign,0,0),.357,.084,ma=C.luminous)
            y=1.225 if upper else 1.502
            h=overhead(x,y,z)-.018
            Q.box((x,s*y,h),(.342,.365,.059),C.shell,.019)
            decal(Q,'sign',(x,s*y,h-.03),(0,0,-1),.289,.078,up=(-1,0,0),ma=C.luminous)
    # Aft partition encloses both decks on either side of the helical stairs.
    for s in [-1,1]:
        x=WELL_X+(.136 if s<0 and upper else .034)
        rows=[]
        for h in np.linspace(-.045,2.394,34):
            yy=max(0,half(x,z+h)-.159)
            rows.append([(x0,s*y,z+h) for x0,y in [(x,RO-.007),(x,yy),(x+.035,yy),(x+.035,RO-.007)]])
        B.grid(rows,C.shell,True,rev=s>0,cap=True)
        for u in [0,.5,1.72]:
            w=half(x,z+u)-.21
            if w<=RO:continue
            T.box((x-.004,s*(w+RO)/2,z+u+.059),(.013,w-RO,.077 if u==0 else .004),C.mid if u==0 else C.grey)
    if upper:
        # Ceiling return following the rolled tail. It bridges the top of
        # the spiral enclosure even behind the end of the pressure liner.
        def cap(t,r):
            x=WELL_X+r*cos(t);y=r*sin(t)
            return x,y,min(10.285,surface(x,y)-.217)
        B.grid([[cap(t,r) for r in np.linspace(.001,RO+.102,31)] for t in np.linspace(-pi/2,pi/2,91)],C.plain,rev=True)
        for t in [-.73,0,.73]:T.tube([cap(t,r) for r in np.linspace(.001,RO+.034,30)],.0032,C.grey,5)
    B.finish(deck+' • Ceiling & curved outboard panels',c)
    T.finish(deck+' • Ceiling mouldings',c)
    Q.finish(deck+' • Cross-aisle lamps and signs',c)

# Cross sections in bin coordinates, from the rear pan to the front latch.
# The opening extends all the way to the shelf, including the showcased bags.
PAN=[(.001,2.216),(.001,2.045),(.006,1.987),(.019,1.949),(.117,1.82),(.136,1.8),(.158,1.792),
    (.217,1.79),(.414,1.81),(.576,1.834),(.622,1.844),(.655,1.856),(.678,1.872),(.689,1.889),
    (.687,1.916),(.663,1.924),(.608,1.91),(.491,1.894),(.332,1.877),(.224,1.863),
    (.166,1.867),(.135,1.89),(.074,1.965),(.055,2.012),(.053,2.203),(.43,2.203),(.477,2.221),
    (.49,2.247),(.47,2.259),(.224,2.261),(.061,2.25),(.018,2.241)]
LID=[(.44,2.228),(.463,2.249),(.509,2.248),(.561,2.235),(.638,2.194),(.706,2.131),
     (.75,2.071),(.763,2.027),(.767,1.99),(.755,1.953),(.731,1.92),(.697,1.895),(.674,1.898),
     (.667,1.92),(.703,1.966),(.708,2.01),(.701,2.049),(.667,2.104),(.612,2.154),(.541,2.188),(.481,2.202)]
RIB=PAN[:14]+list(reversed(LID[:12]))+PAN[27:]
def approx_y(u,side,z):
    if not side:return .052+(.972 if z==M else .954)*u
    if z==M:return 2.816-u
    return 2.10-.79*u
def atbin(x,u,h,side,z,s):
    y=approx_y(u,side,z)
    if side and z==U:
        h-=.086+.162*max(0.,(.42-u))/.42+.082*trans(49.68,53.,x)*trans(1.86,2.13,h)
    if side:
        bound=half(round(x,4),round(z+h,4))-.229
        if y>bound-.055:y=min(y,bound-.012-.012*max(0.,(.48-u)))
    return (x,s*y,z+h)

def showcase(b,x,y,z,s):
    shell=mat('Bins • Saffron carry-on','c38434',.32,.27,coat=.36)
    shell2=mat('Bins • Moss carry-on','516467',.36,.32,coat=.17)
    for j in [0,1]:
        a=x+(j-.5)*.546
        b.box((a,y,z),(.515,.329,.231),shell if j==0 else shell2,.048,seg=3)
        for k in range(8):
            b.box((a-.193+.055*k,y-s*.141,z+.01),(.032,.054,.157),shell if j==0 else shell2,.014)
        for dz in [-.013,.003]:
            b.tube([(u,v,z+dz) for u,v in box_contour(a,y,.52,.333,.053,n=4,pitch=.103)],.0049,C.dark,6,True)
        b.tube([(a+u,y-s*v,z+.051) for u,v in [(-.081,.161),(-.073,.197),(-.062,.204),(.063,.204),(.073,.197),(.081,.161)]],.0096,C.dark,8)
        for t in [-1,1]:
            for d in [-1,1]:
                b.box((a+t*.245,y+d*.122,z-.062),(.043,.047,.049),C.grip,.013,seg=1)
        if j==0:
            b.box((a+.07,y-s*.207,z-.003),(.067,.009,.087),P.liner,.003)
            for t in range(10):
                b.box((a+.046+.005*t,y-s*.212,z-.019),(.0018+.001*(t%3),.002,.024),P.ink)

def bank(z,c,d,addr,fixtures,s,outer):
    key=label(z)+side(s)+('O' if outer else 'C')
    sign=-s if outer else s
    title='side' if outer else 'centre'
    upper=z==U
    for j,(a,b,k) in enumerate(SHELLS[z][title]):
        B=Batch();T=Batch();A=Batch()
        def point(x,u,v):return atbin(float(x),u,v,outer,z,s)
        # One stock pan under each lid, separated by the arched ribs.
        edges=np.linspace(a,b,k+1)
        for i,(l,r) in enumerate(zip(edges,edges[1:])):
            xx=samples(l+.003,r-.003,.192)
            B.grid([[point(x,u,v) for u,v in PAN] for x in xx],
                  lambda k,o:P.sill if o in (12,13,14,24) else C.shell if o>=15 else P.liner,True,rev=sign<0,cap=True)
            B.tube([point(x,.652,1.862) for x in xx],.006,P.sill,7)
            B.tube([point(x,.686,1.899) for x in xx],.0096,C.mid,8)
            # One raised door in the boarding configuration. Alternate option
            # is stored in the source via the SHOWCASE flag.
            opened=s==-1 and z==M and outer and j==1 and i==7 and os.getenv('SHOWCASE','1')=='1'
            travel=1.008 if not outer else .884 if upper else .903
            phi=travel if opened else 0
            center=(l+r)*.5
            def flap(x,u,v):
                w=u-.466;t=v-2.236
                return point(x,.466+w*cos(phi)-t*sin(phi),2.236+w*sin(phi)+t*cos(phi))
            D=Batch()
            D.grid([[flap(x,u,v) for u,v in LID] for x in samples(l+.014,r-.014,.156)],C.shell,True,rev=sign>0,cap=True)
            # Smooth grip recess and a separate satin latch tongue.
            p=flap(center,.748,1.948)
            D.ball(p,(.113,.016,.034),P.sill,n=18,ny=7,rot=(s*phi,0,0))
            D.box(flap(center,.755,1.945),(.143,.024,.036),C.mid,.009,rot=(sign*phi,0,0))
            D.box(flap(center,.765,1.95),(.132,.017,.024),P.satin,.008,rot=(sign*phi,0,0))
            if opened:
                for x in [l+.027,r-.027]:
                    A.cylinder(point(x,.439,2.218),flap(x,.534,2.142),.011,P.trim,10)
                    A.cylinder(point(x,.244,2.03),flap(x,.601,2.142),.009,P.al,10)
                showcase(A,center,s*2.445,z+2.015,s)
            # Actual lid origins are on the hinge line, running along X.
            origin=Vector(point(center,.466,2.236))
            D.v=[tuple(Vector(v)-origin) for v in D.v]
            ob=D.finish('%s • Lid %02d.%02d'%(key,j+1,i+1)+(' • open' if opened else ''),d,origin)
            ob['hinge_axis']='X';ob['pose_delta']=round(sign*(-1 if opened else 1)*travel,4)
        for x in edges:
            xx=[max(a,x-.01),min(b,x+.01)]
            B.grid([[point(t,u,v) for u,v in RIB] for t in xx],C.flax if a<x<b else P.liner,True,rev=sign<0,cap=True)
            B.tube([point(x,u,v) for u,v in LID[1:12]],.0033,C.grey,5)
            if x in (a,b):
                # Full end caps and the grey protective bottom moulding.
                B.tube([point(x,u,v) for u,v in PAN[2:14]],.0078,C.trim,7)
        for x,row,n in addr:
            if x<a-.03 or x>b+.03:continue
            u0=point(x,.679,1.88)
            y=u0[1]+sign*.012;z0=u0[2]
            T.box((x,y,z0),(.171,.019,.046),P.wall,.007,seg=1)
            decal(T,'row%d%s'%(row,side(s)),(x,y+.01*sign,z0),(0,sign,0),.165,.038)
            if outer and upper:
                y=1.804;h=1.646
            else:
                y=approx_y(.333,outer,z);h=1.776 if not outer else 1.779
            pos=(x,y*s,z+h)
            if n not in fixtures:
                PSU=psu(n)
                template=PSU.finish('%s • Services %02d'%(key,row),c,pos)
                fixtures[n]=template
                template.rotation_euler.z=pi if s<0 else 0
            else:
                copy(fixtures[n],'%s • Services %02d'%(key,row),c,pos,(0,0,pi if s<0 else 0))
        B.finish(key+' • Scalloped bins %02d'%(j+1),c);T.finish(key+' • Row markers %02d'%(j+1),c)
        A.finish(key+' • Stay arms & carry-ons',c)
def psu(n):
    # A recessed unit with reading lenses, air buttons, call key, no-smoking
    # and buckle indicators, acoustic perforations and twin release catches.
    B=Batch()
    B.box((0,0,.033),(.583,.242,.081),P.sill,.018,seg=2)
    B.box((0,0,.018),(.575,.236,.065),C.shell,.018,seg=2)
    B.box((.205,0,-.013),(.139,.201,.01),P.wall,.004,seg=1)
    B.box((.204,0,-.021),(.121,.189,.011),P.liner,.005,seg=1)
    decal(B,'sign',(.211,-.014,-.027),(0,0,-1),.167,.049,up=(1,0,0),ma=C.luminous)
    for j in range(n):
        x=-.04+(j-(n-1)*.5)*.123
        for air,y in enumerate([.052,-.049]):
            B.cylinder((x,y,-.012),(x,y,-.021),.0425,C.trim if air else P.sill,16)
            B.ring((x,y,-.021),(0,0,1),.038,.004,P.sill if air else C.buckle,16,5)
            if air:
                B.ball((x,y,-.02),(.032,.032,.021),C.shell,14,6)
                B.cylinder((x,y,-.035),(x,y,-.042),.018,C.mid,13,.017)
                B.cylinder((x,y,-.042),(x,y,-.043),.011,P.gasket,12)
            else:
                B.cylinder((x,y,-.019),(x,y,-.028),.03,C.dark,16,.028)
                B.cylinder((x,y,-.028),(x,y,-.03),.023,C.steel,16,.017)
                B.ball((x,y,-.029),(.015,.015,.006),C.valance if n==1 else P.gloss,12,5)
                B.cylinder((x,y,-.031),(x,y,-.0361),.006,P.liner,10)
            B.cylinder((x-.05,y,-.014),(x-.05,y,-.018),.009,P.ink,10)
    for j in range(3):
        B.cylinder((.086,.034*j-.047,-.014),(.086,.034*j-.047,-.022),.013,P.sill,12)
        B.cylinder((.086,.034*j-.047,-.022),(.086,.034*j-.047,-.024),.01,(P.wall,C.accent,P.wall)[j],10)
    for u,v in circle(12):B.cylinder((-.24+u*.026,v*.026,-.014),(-.24+u*.026,v*.026,-.015),.003,C.dark,6)
    for i in [1,-1]:B.box((-.25,i*.079,-.014),(.033,.016,.005),C.mid,.002,seg=1)
    return B

def first(z,B,c):
    for s in (-1,1):
        for y in [.334,1.838]:
            x0,x1=12.409,16.705
            top=2.197 if y<1. else 1.683
            w=.54 if y<1. else .446
            B.box(((x0+x1)*.5,s*y,z+top+.076),(x1-x0,w,.173),C.shell,.073,seg=3)
            for x in np.linspace(x0+.012,x1-.012,5):
                B.box((x,s*y,z+top-.01),(.005,w-.099,.004),C.corner,.001,seg=1)
            for x in [13.66,15.747]:
                B.ring((x,s*y,z+top-.011),(0,0,1),.068,.009,C.steel,22,6)
                B.cylinder((x,s*y,z+top-.006),(x,s*y,z+top-.018),.057,C.dark,24)
                B.cylinder((x,s*y,z+top-.018),(x,s*y,z+top-.021),.039,C.gilt,22)
                B.ball((x,s*y,z+top-.021),(.031,.031,.011),P.lamp,22,8)
                for j in [-1,1]:
                    B.cylinder((x+.145,s*y+j*.042,z+top-.006),(x+.145,s*y+j*.042,z+top-.019),.032,P.sill,18)
                    B.cylinder((x+.145,s*y+j*.042,z+top-.019),(x+.145,s*y+j*.042,z+top-.024),.021,C.steel,16,.014)
                decal(B,'sign',(x-.263,s*y,z+top-.011),(0,0,-1),.176,.05,up=(1,0,0),ma=C.luminous)
    B.finish('F • Sculpted pelmets, call keys & reading lamps',c)
def build():
    fit()
    rows={}
    for id,k,(x,y,z),yaw,t,edge,v in layout():
        key=z,1 if y>0 else -1,abs(y)>1.3,int(id[:-1])
        rows.setdefault(key,[]).append(x)
    for z in [M,U]:
        c=collection(('Main' if z==M else 'Upper')+' • Headliners & overhead storage')
        body=collection('Ceilings • '+label(z),c)
        lids=collection('Bin lids • '+label(z),c)
        fixtures={}
        deck_liners(z,body)
        if z==U:first(z,Batch(),body)
        for outer in (False,True):
            for s in (-1,1):
                addr=[(sum(x)/len(x),id,len(x)) for (zz,sign,bank0,id),x in rows.items() if z==zz and sign==s and bank0==outer]
                bank(z,body,lids,addr,fixtures,s,outer)

