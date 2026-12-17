"""High-lift system display. Slat / flap breaks follow Airbus AC 2-3-0.
X,Y,Z metres. Undersides of the five flap canoes traced in elevation.
Folded linkages, drives and local ribs illustrate the hardware families.
"""
from studio import *
from foils import *
# Stations from front and plan drawings. The two inboard canoes have the
# sharper lateral cant of their local airfoil sections.
TRACKS=[
 (9.364,.921,.236,[(31.01,4.099),(31.37,3.717),(32.28,3.299),(33.72,3.121),(34.71,3.116),(35.981,3.162),(36.80,3.229),(37.44,3.30),(38,3.385),(38.588,3.506),(39.117,3.649),(39.37,3.739),(39.397,3.793)]),
 (13.493,.902,.153,[(33.313,5.067),(33.605,4.885),(34.511,4.661),(36.038,4.508),(36.492,4.417),(37.226,4.306),(38.514,4.239),(39.047,4.265),(39.92,4.367),(40.47,4.467),(40.75,4.527),(40.80,4.576)]),
 (17.649,.913,.106,[(35.149,5.637),(35.61,5.436),(36.801,5.182),(38.141,5.02),(40.09,4.956),(40.839,4.946),(41.807,4.968),(42.659,5.039),(43.345,5.157),(43.725,5.252),(43.778,5.305)]),
 (21.868,.927,.081,[(37.42,6.027),(37.83,5.844),(38.824,5.656),(40.083,5.514),(41.18,5.464),(41.749,5.444),(43.673,5.484),(44.371,5.555),(45.22,5.726),(45.299,5.776)]),
 (25.973,.879,.078,[(39.34,6.411),(39.74,6.238),(40.59,6.009),(41.573,5.831),(42.199,5.814),(43.917,5.788),(44.967,5.804),(45.92,5.853),(46.36,5.894),(46.72,5.941),(46.759,5.987)])]

def canoe(col,mechanisms,s,j,track):
    y,width,cant,ordinates=track
    lower=Spline(*list(zip(*ordinates)))
    start=ordinates[0][0];end=ordinates[-1][0];size=end-start
    te=sum(chord(y));label=('L' if s<0 else 'R')+str(j)
    b=Batch()
    def section(x):
        t=(x-start)/size;dx=x-te
        # The cheek bases are wider than the aft tips seen in plan.
        w=.5*width*sqrt(max(.001,1-max(0.,1-t/.445)**2))
        w*=1-.115*trans(.43,.64,t)-.198*trans(.59,.83,t)
        w*=mix(1,.018,clamp((t-.725)/.275)**1.435)
        lo=lower(x)
        top=wing(min(te,x),y)+.063
        top=mix(top,wing(te,y)-.067-max(0,dx)*.087,trans(-.56,.09,dx))
        top=max(lo+.031,top)
        return w,lo,top
    def vertex(x,u,v):
        w,lo,top=section(x)
        r=copysign(abs(v)**.651,v)
        # End face has a small forward rake.
        side=w*u+(1-r)*cant*4*tanh(w*.96)
        return (x-.028*r*trans(end-.189,end,x),s*(y+side),mix(lo,top,r)+side*cant*.31)
    def row(x,scale=1):
        rad=lambda q:copysign(abs(q)**.765,q)
        return [vertex(x,scale*rad(c),.5+.5*rad(d)*scale) for c,d in circle(44)]
    xs=np.linspace(start,end,88)
    b.grid([row(x) for x in xs],lambda i,k:P.white2 if i<49 else P.wing3,True,rev=s<0,cap=True)
    for t in (.129,.372,.561,.729,.921):
        x=start+t*size
        b.tube(row(x,1.005),.006 if t==.561 else .004,P.trim if t==.561 else P.seam,6,True)
        for k,v in enumerate(row(x+.027,1.006)):
            if k%4==0:b.ball(v,(.006,.005,.006),P.al,7,3)
    for i in [19,26,40,43]:
        b.tube([row(x,1.002)[i] for x in xs[3:-3]],.0033,P.seam,6)
    b.finish(label+' • Flap track fairing',col)
    b=Batch()
    # Two structural returns, flanged carriage sides, rotating pivots and
    # retractable operating link. The cover can be removed independently.
    def p(t,u,v):
        x=start+t*size;w,lo,top=section(x)
        return Vector((x,s*(y+w*u+(1-v)*cant*4*tanh(w*.96)),mix(lo,top,v)))
    for d in (-1,1):
        for v in (.289,.77):
            pts=[p(t,d*.415,v) for t in np.linspace(.225,.749,17)]
            for f,g in zip(pts,pts[1:]):b.beam(f,g,.069,.056,P.stringer)
        for t in [.266,.344,.576,.702]:
            b.beam(p(t,d*.415,.28),p(t,d*.415,.766),.062,.087,P.stringer,.007)
        for t,v in ((.33,.68),(.42,.52),(.563,.35),(.649,.63)):
            m=p(t,d*.395,v);a=Vector((0,d*.064,0))
            b.cylinder(m-a,m+a,.075,P.trim,24)
            b.cylinder(m+a,m+a*1.13,.052,P.nickel,24)
            b.cylinder(m+a*1.117,m+a*1.32,.031,P.al,6)
        for t,v,r,h in ((.33,.68,.42,.52),(.42,.52,.563,.35),(.563,.35,.649,.63)):
            b.beam(p(t,d*.391,v),p(r,d*.391,h),.058,.083,P.al,.011)
    f=p(.269,0,.611);a=p(.583,0,.468)
    b.cylinder(f,f.lerp(a,.682),.081,P.trim,28)
    b.cylinder(f.lerp(a,.674),a,.047,P.nickel,24)
    for t in (.075,.133,.572,.688):b.ring(f.lerp(a,t),a-f,.08,.011,P.al,24,8)
    for t,v in [(.272,.65),(.563,.35),(.649,.63)]:
        b.cylinder(p(t,-.454,v),p(t,.454,v),.048,P.satin,16)
    for u in (-.18,.18):
        b.tube([p(t,u,v) for t,v in [(.21,.76),(.231,.735),(.31,.59),(.345,.421),(.37,.352),(.46,.305),(.51,.413)]],.013,P.dark,8)
    b.finish(label+' • Track beam, linkage and carriage',mechanisms)

SLATS=[('Fixed inboard nose',2.50,7.23),('Droop 1',7.23,10.48),('Droop 2',10.48,13.835),
       ('Inboard glove',13.835,14.975),('Slat 2',14.975,17.26),('Slat 3',17.26,20.915),
       ('Slat 4',20.915,24.975),('Outboard glove',24.975,25.94),('Slat 5',25.94,30.41),
       ('Slat 6',30.41,35.28),('Slat 7',35.28,38.34)]
TRAILING=[('Flap root',2.5,4.29),('Inner flap',4.29,12.41),('Mid flap',12.41,18.992),
          ('Outer flap',18.992,25.59),('Aileron 1',25.59,27.807),('Aileron 2',27.807,31.19),
          ('Aileron 3',31.19,35.281),('Tip trailing edge',35.281,38.34)]
SPOILERS=[(4.09,8.874),(8.914,12.026),(12.748,15.596),(15.636,19.582),(19.622,23.104),(23.144,26.219),(26.259,28.983),(29.023,32.135)]

def leading_mechanisms(col,s,leading):
    name=('L' if s<0 else 'R')
    b=Batch()
    # On a stripped wing, the torque tube follows the front spar break.
    def q(y,t=.43,u=.085):
        a,c=chord(y);x=a+leading(y)*c+u
        return Vector((x,y*s,mix(wing(x,y),wing(x,y,True),t)))
    b.tube([q(y) for y in np.linspace(7.21,38.20,154)],.028,P.al,10)
    for y in np.arange(7.36,38.18,.617):
        b.cylinder(q(y-.039),q(y+.039),.049,P.stringer,14)
    b.finish(name+' • Slat torque tube, supports & couplings',col)
    for nm,ya,yb in SLATS:
        if not nm.startswith(('Slat','Droop')):continue
        b=Batch()
        for y in [mix(ya,yb,.193),mix(ya,yb,.793)]:
            a,c=chord(y);r=leading(y)*c
            size=clamp((foil(leading(y),y,True)-foil(leading(y),y,False))/.91,.4,1.16)
            def p(t,v,o):
                x=a+r*t
                return Vector((x,s*(y+o*size),mix(wing(x,y),wing(x,y,True),v)))
            for d in [-1,1]:
                path=[p(t,.43+.174*sin(pi*(t-.244)/.856),d*.054) for t in np.linspace(.244,1.074,17)]
                for l,f in zip(path,path[1:]):
                    b.beam(l,f,.022*size,.084*size,P.al)
                for t in [.25,.775,1.04]:
                    z=p(t,.43+.174*sin(pi*(t-.244)/.856),d*.076)
                    b.cylinder(z,z+Vector((0,d*.018,0)),.038*size,P.nickel,10)
            r0=p(.961,.421,-.105);r1=p(.961,.421,.105)
            b.cylinder(r0,r1,.128*size,P.stringer,20)
            b.cylinder(r0+(r1-r0)*.05,r0+(r1-r0)*.23,.131*size,P.trim,20)
            for j in range(14):
                b.beam(p(.401+j*.038,.512,.061),p(.401+j*.038,.512,-.061),.018*size,.025*size,P.trim)
        b.finish(name+' · '+nm+'   /   Tracks and drives',col)

def build_hardware(col,s,leading):
    side='Port' if s<0 else 'Starboard'
    controls=collection(side+' • High-lift mechanisms',col)
    leading_mechanisms(controls,s,leading)
    covers=collection(side+' • Track covers',col)
    for j,tr in enumerate(TRACKS,2):canoe(covers,controls,s,j,tr)

