"""Fitted deck boards, true stair openings, seat tracks, cheek panels and lockers."""
from cabinkit import *
from random import Random
# Shaft limits are shared with the stair meshes. Rear stairs rise around a
# circular well, the crew access goes through the main deck into the lower lobe.
WELL_X=55.27
RI=.652
RO=1.676
FORWARD=(7.372,10.946,.726)
CREW=(18.52,19.35,.416)
CABINS={
 M:[(7.7,15.61,1.56,'W'),(19.72,31.851,1.308,'Y'),(33.25,43.621,1.308,'Y'),(46.883,52.722,1.29,'Y')],
 U:[(11.589,16.79,1.302,'F'),(24.017,38.32,.975,'C'),(42.4,48.63,.975,'C'),(49.68,53.01,1.265,'Y')]}
def finish_at(z,x):
    for a,b,y,key in CABINS[z]:
        if a<=x<=b:
            return dict(Y=C.seating,W=C.seating,F=C.lux,C=C.heather)[key]
    if z==U and x<11.589:return C.lux
    return C.work
def deck(z,col):
    name=label(z);upper=z==U
    a,b=(7.372,57.12) if upper else (5.47,57.12)
    start,end,margin=FORWARD if upper else CREW
    zones=[a,b,start,end]+[p for cab in CABINS[z] for p in cab[:2]]
    if upper:zones+= [WELL_X,WELL_X+RI,WELL_X+RO]
    zones=sorted(set(zones))
    B=Batch();T=Batch();R=Batch();D=Batch()
    sides=(-1,1)
    def width(x,z):return half(x,z)-.141
    def board(xs,inner,outer,s,ma):
        # The 17 cm deck includes an upper finish, the sandwich deck and an
        # underside fire barrier. Continuous end caps at each open well.
        bottom=z-.17
        def strip(yf,yb,r1,r2):
            rows=[]
            for x in xs:
                l=min(yf(x,r1),yb(x,r1));h=yb(x,r1)
                k=min(yf(x,r2),yb(x,r2));t=yb(x,r2)
                rows.append([(x,l*s,r1),(x,h*s,r1),(x,t*s,r2),(x,k*s,r2)])
            return rows
        rows=strip(inner,outer,z,z-.046)
        B.grid(rows,lambda i,j:[ma,P.al,P.wall,P.nickel][j],True,s=False,rev=s==1,cap=True)
        def soffit(x,r):
            # Leave space for the starboard loading-door crossheads.
            if upper or s<0:return outer(x,r)
            cut=max(1-trans(1.602,1.821,abs(x-11.73)),1-trans(1.465,1.706,abs(x-48.07)))
            return outer(x,r)-.199*cut
        D.grid(strip(inner,soffit,bottom+.013,bottom),P.wall,True,s=False,rev=s==1,cap=True)
        if inner(xs[0],z)>0:
            D.grid(strip(inner,lambda x,d:inner(x,d)+.012,z-.046,bottom+.013),P.nickel,True,s=False,rev=s==1,cap=True)
    for x1,x2 in zip(zones,zones[1:]):
        xh=(x1+x2)*.5
        ma=finish_at(z,xh)
        xs=samples(x1,x2,.117)
        iswell=upper and WELL_X<xh<WELL_X+RO
        def rad(r,x):return sqrt(max(1.e-9,r*r-(x-WELL_X)**2))
        if iswell:
            xs=sorted(set([x1,x2]+[q for r in (RI,RO) for q in (WELL_X+r*sin(pi*t/192) for t in range(1,96)) if x1<q<x2]))
        for s in sides:
            if iswell:
                board(xs,lambda x,v:rad(RO,x),width,s,ma)
                if xh<WELL_X+RI:
                    board(xs,lambda x,v:0,lambda x,v:rad(RI,x),s,ma)
            else:
                y=margin if start<xh<end else 0
                board(xs,lambda x,v:y,width,s,ma)
        if x1 in [b for cab in CABINS[z] for b in cab[:2]]:
            halfwidth=width(x1,z)-.071
            T.box((x1,0,z+.0017),(.019,2*halfwidth,.0034),C.mid,.0015,seg=1)
    for s in sides:
        for i,(l,r,aisle,k) in enumerate(CABINS[z]):
            # Overhead lighting reflects in the two thin strip inlays.
            for d in (-1,1):
                y=s*(aisle+d*(.204 if k!='C' else .225))
                T.box(((l+r)*.5,y,z+.00098),(r-l,.031,.002),C.dark)
                if k=='F':
                    T.box(((l+r)*.5,y,z+.00208),(r-l,.027,.0009),C.red)
                    for x in samples(l+.021,r-.021,.075):
                        T.box((x,y,z+.00289),(.032,.014,.001),C.olive)
                else:
                    T.box(((l+r)*.5,y,z+.00187),(r-l,.0135,.0012),C.olive)
                    for x in np.arange(l+.01,r,.584):
                        T.box((x,y,z+.0026),(.009,.0138,.0006),C.mid)
            for rail in dict(Y=[.33,.81,1.805,2.4,2.842] if z==M else [.351,.81,1.681,2.343],
                             W=[.38,1.01,1.991,2.671],C=[.22,.55,1.507,2.378],F=[.18,.812,1.844,2.403])[k]:
                x1,x2=l+.042,r-.042
                if k=='W' and rail<1.17:x1=9.842
                if rail>2.8 and r>52:x2=51.816
                if rail>1.3 and z==U and r>52:x2=52.75
                for d in [-.016,.016]:
                    T.box(((x1+x2)/2,s*rail+d,z+.0008),(x2-x1,.004,.0015),C.mid)
                T.box(((x1+x2)/2,s*rail,z+.0012),(x2-x1,.027,.002),C.dark)
                for x in np.arange(x1+.02,x2,.167):
                    T.poly([(x+u*.0086,s*rail+v*.0086,z+.00238) for u,v in circle(8)],C.mid)
                    T.box((x,s*rail,z+.00244),(.009,.0014,.0002),C.dark)
        for x in (UD if upper else MD):
            y=half(x,z)-.21
            T.box((x,(y-.201)*s,z+.005),(1.205,.412,.009),P.al,.004,seg=1)
            for j in range(8):
                T.box((x,(y-.379+j*.046)*s,z+.0095),(1.153,.014,.002),C.mid)
            T.box((x,(y-.43)*s,z+.004),(1.218,.023,.005),C.olive)
            for a in range(10):
                for v in [.072,.368]:
                    T.cylinder((x+(.5-a/9)*1.12,(y-v)*s,z+.009),(x+(.5-a/9)*1.12,(y-v)*s,z+.011),.008,P.trim,8)
    D.finish(name+' • Carved underside fire barrier',col)
    B.finish(name+' • Carved floor plates with integral finish',col)
    T.finish(name+' • Tracks, thresholds & luminous path strips',col)
    # Continuous sill, lining expansion joints and slot diffusers.
    for s in sides:
        B=Batch();J=Batch()
        for d in [(5.54,57.0)] if z==M else [(8.032,56.99)]:
            breaks=[d[0]]+[x for k in (UD if upper else MD) for x in (k-.674,k+.674)]+[d[1]]
            for lo,hi in zip(breaks[::2],breaks[1::2]):
                if hi<lo:continue
                xx=samples(lo,hi,.117)
                def point(x,d,inset):
                    return at_z(x,z+d,s,-inset)
                B.grid([[point(x,h,i) for h,i in [(-.013,.216),(.019,.22),(.049,.218),(.063,.206),(.138,.206),(.152,.195),(.155,.178)]] for x in xx],
                       lambda i,j:[C.mid,P.sill,P.sill,C.corner,P.wall,P.wall][j],s=False,rev=s>0)
                for n in range(5):
                    a=.071+n*.0136
                    B.grid([[point(x,a,.209),point(x,a+.0048,.209)] for x in xx],P.gasket,rev=s>0)
                for x in samples(lo+.018,hi-.018,.286):B.box(point(x,.102,.21),(.015,.006,.078),P.wall)
                B.tube([point(x,1.382,.181) for x in xx],.0065,P.wall,7)
                for x in windows(name):
                    x=x+.3175
                    if lo+.038<x<hi-.02:
                        J.tube([point(x,h,.1817) for h in np.linspace(.148,1.585,14)],.00225,C.grey,5)
                        u=point(x,.194,.1835)
                        J.ball(u,(.007,.003,.007),P.sill,8,4)
        B.finish(name+side(s)+' • Lower air returns & sills',col)
        J.finish(name+side(s)+' • Expansion joints between liners',col)
    if upper:side_lockers(col)
def side_lockers(col):
    # The upper deck tapers above shoulder level. Individual baggage lockers
    # occupy the wedge under the low oval windows.
    for s in (-1,1):
        B=Batch();cap=Batch()
        for x0,x1,sub in [(12.346,16.679,5),(24.362,38.692,18),(42.44,48.507,8),(49.813,52.928,5)]:
            inner=2.664 if x0<49 else 2.647
            h=.693;z=U+h
            def limit(x,level):return half(x,level)-.188
            def span(x):return limit(x,z)
            B.grid([[(x,s*y,Z) for y,Z in [(inner+.006,U+.001),(inner+.006,U+.087),(inner,U+.104),(inner,z-.064),
                    (inner+.004,z-.041),(inner+.02,z-.029),(span(x),z-.029),(limit(x,U+.109),U+.109),(limit(x,U),U)]]
                    for x in samples(x0,x1,.119)],lambda i,j:[P.sill,P.wall,C.pearl if x0<18 else P.liner,P.liner,C.dark,C.dark,P.liner,P.liner,P.liner][j],True,rev=s<0,s=False,cap=True)
            edges=np.linspace(x0,x1,sub+1)
            for j,(a,b) in enumerate(zip(edges,edges[1:])):
                m=C.pearl if x0<18 else P.liner
                def shape(x):
                    return [(x,s*y,h0) for y,h0 in [(inner,z-.03),(inner,z-.014),(inner+.004,z-.004),(inner+.02,z),(span(x)-.02,z),(span(x)-.009,z-.009),(span(x)-.009,z-.025)]]
                cap.grid([shape(x) for x in samples(a+.002,b-.002,.24)],m,True,s=False,rev=s<0,cap=True)
                yc=s*(inner+.071)
                cap.box(((a+b)*.5,yc,z+.0008),(.096,.045,.003),P.sill,.0014,seg=1)
                cap.box(((a+b)*.5,yc,z+.0032),(.08,.034,.004),C.dark,.0019,seg=1)
                cap.box(((a+b)*.5,yc-s*.006,z+.0036),(.076,.021,.005),C.steel,.0023,seg=1)
                for x in [a+.107,b-.107]:
                    cap.cylinder((x-.04,s*(span(x)-.034),z),(x+.04,s*(span(x)-.034),z),.006,P.al,8)
                if x0<18:
                    cap.box(((a+b)*.5,s*(inner+.013),U+.336),(b-a-.045,.035,.496),C.wood,.012)
        B.finish('U'+side(s)+' • Side stowage cabinets',col)
        cap.finish('U'+side(s)+' • Hinged lids, pulls & inlays',col)
def build():
    fit()
    for z in [M,U]:
        col=collection(('Main' if z==M else 'Upper')+' • Cabin floor & side panels')
        deck(z,col)

