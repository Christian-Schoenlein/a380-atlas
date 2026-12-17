"""Visual reconstruction of the cabin services layers over the two ceilings.
Airbus FAST, A380 Special Edition, Nov. 2016, p40 identifies eight main and
seven upper zones. The split points, ducts and wiring here are illustrative.
"""
from studio import *
from section import *
from ceiling import overhead
from decks import FORWARD,WELL_X
from outlines import MD
from types import SimpleNamespace
A=SimpleNamespace()

def prepare():
    A.blanket=mat('Supply • Woven insulation','a9b5b6',.547,.236,noise=(155,.32,.00089,.31))
    A.cuff=mat('Supply • Tape','548081',.337,.218)
    A.tape=mat('Supply • Tape overlap','bdc7be',.468,.213)
    A.primer=mat('Supply • Formed tray','939d83',.42,.373)
    A.plenum=mat('Supply • Diffuser back pan','dedddd',.36,.06)
    A.hose=mat('Supply • Black braid','34393b',.748,.073,noise=(411,.15,.00029))
    A.flex=mat('Supply • Bellows','999c93',.643,.12)
    A.jacket=mat('Supply • Fluoropolymer','e4ddc9',.64,.018)
    A.yellow=mat('Supply • Loom ID','f2bd47',.532,.052)
    A.blue=mat('Supply • Data cable','367488',.569,.041)
    A.red=mat('Supply • High temperature sleeve','af5340',.662,.046)
    A.plates=imgmat('Supply • Zone markers',ASSET/'interior/ducts.png',rough=.514,metal=.023)

def stamp(b,x,y,z,n,scale):
    L=.057*scale;W=.0285*scale
    left=(n%4+.005)/4;right=left+.2475
    top=1-(n//4+.005)/4;bottom=top-.2475
    b.poly([(x-L,y-W,z),(x+L,y-W,z),(x+L,y+W,z),(x-L,y+W,z)],A.plates,uv=[(left,bottom),(right,bottom),(right,top),(left,top)])

def run(b,x0,x1,y,z,w,h,coat):
    # Smooth, shallow obround ducts with a taped insulation lap.
    def ring(x,d=0):
        return [(x,y+(w+d)*copysign(abs(q)**.721,q),z+(h+d)*copysign(abs(t)**.721,t)) for q,t in circle(28)]
    count=max(1,round((x1-x0)/1.243))
    seams=np.linspace(x0,x1,count+1)
    for k,(a,c) in enumerate(zip(seams,seams[1:])):
        b.grid([ring(a+.001,-.003),ring(a+.018),ring(c-.018),ring(c-.001,-.003)],coat,True,cap=True)
        for x in [a+.058,c-.058]:
            b.grid([ring(x-.013,.0035),ring(x+.013,.0035)],A.cuff if k%3==0 else A.tape,True)
            b.grid([ring(x-.005,.005),ring(x+.005,.005)],P.al,True)
            b.box((x,y+.043,z+h+.001),(.028,.026,.008),P.trim,.002,seg=1)
            b.cylinder((x,y+.043,z+h+.003),(x,y+.043,z+h+.009),.004,P.rivet,6)
    for x in seams[1:-1]:
        b.grid([ring(x-.036,.002),ring(x+.036,.002)],P.trim,True)
        b.grid([ring(x-.025,.003),ring(x+.025,.003)],A.hose,True)
    return count

def branch(b,g,x,s,y,z,yout,zfloor,upper,compact):
    h=.027 if upper else .022
    # Short pleated branches between the main trunk and the diffuser pans.
    def pos(t):
        return Vector((x,s*mix(y,yout-.045,t),mix(z,zfloor+.049,t)+.008*sin(pi*t)))
    b.tube([pos(t) for t in np.linspace(.0,1.,9)],h,A.flex,14)
    for t in np.linspace(.037,.968,max(5,round((yout-y)/.038))):
        b.ring(pos(t),pos(t+.01)-pos(t),h+.0005,.0029,A.tape,12,5)
    for t in (.05,.896):
        p,q=pos(t),pos(t+.029 if not upper else t+.065)
        b.cylinder(p,q,h+.004,P.trim,16)
    a=.337 if not compact else .232
    q=yout*s
    b.box((x,q,zfloor+.034),(a,.128,.046),A.plenum,.012,seg=2)
    b.box((x,q,zfloor+.054),(.133,.102,.017),A.tape,.008,seg=1)
    b.box((x,q,zfloor+.038),(.096,.144,.048),A.cuff,.013)
    # Downward-facing slots, recessed vanes and tiny flush screws.
    floor=7.90 if upper else 5.15
    def surface_pt(dx,dy,dh):
        return x+dx,q+dy,overhead(x+dx,q+dy,floor)+dh
    g.grid([[surface_pt(dx,dy,-.004) for dy in np.linspace(-.036,.036,7)] for dx in [-a*.465,a*.465]],P.sill,s=False)
    for y0 in [-.017,.017]:
        g.grid([[surface_pt(dx,y0+dy,-.0056) for dy in [-.0115,.0115]] for dx in [-a*.437,a*.437]],P.dark,s=False)
        for i in range(-3,4):
            c=a*i*.115
            g.grid([[surface_pt(c+dx,y0+dy,-.0067) for dy in (-.0118,.0118)] for dx in [-.0021,.0021]],P.sill,s=False)
    for d in (-1,1):
        p=Vector(surface_pt(a*.45*d,0.,-.003));g.cylinder(p,p-Vector((0,0,.0027)),.0025,P.al,6)

def looms(col,alias,x0,x1,offset,height,s):
    b=Batch()
    y=offset*s;z=height
    tag=alias+('L' if s<0 else 'R')
    for u in (-1,1):
        b.box(((x0+x1)/2,y+u*.077,z-.009),(x1-x0,.006,.034),A.primer)
        b.box(((x0+x1)/2,y+u*.072,z-.026),(x1-x0,.015,.006),A.primer)
    for i,c in enumerate([A.jacket,A.jacket,A.blue,A.hose,A.blue,A.red,A.jacket]):
        h=.0069 if i!=3 else .0091
        yy=y+(i-3)*.019
        b.tube([(x,yy+.0014*sin((x-x0)*4+i),z+.0016*cos((x-x0)*7+i*2)) for x in np.linspace(x0,x1,361)],h,c,8)
    for i,x in enumerate(np.arange(x0+.053,x1-.031,.397)):
        b.box((x,y,z-.018),(.021,.147,.008),A.primer)
        b.box((x,y,z+.012),(.011,.141,.005),A.hose if i%7 else A.yellow)
        for u in [-1,1]:
            b.box((x,y+.066*u,z),(.011,.005,.021),A.hose)
            b.cylinder((x,y+.067*u,z+.011),(x,y+.067*u,z+.017),.0035,P.al,6)
    for i,x in enumerate(np.arange(x0+.37,x1-.08,2.95)):
        b.box((x,y,z+.024),(.124,.118,.026),P.seam,.006,seg=1)
        b.box((x,y,z+.038),(.103,.094,.003),P.trim)
        for dy in (-.053,.053):
            b.cylinder((x+.05,y+dy,z+.032),(x+.05,y+dy,z+.039),.004,P.al,8)
        stamp(b,x,y,z+.04,15,.71)
    b.finish(tag+' • Harness, loom clips and distribution boxes',col)

def build():
    prepare()
    top=collection('Cabin ventilation and wiring')
    for upper,cuts in [(False,[7.906,13.50,19.719,25.89,31.764,37.704,43.74,49.17,54.529]),
                       (True,[11.846,17.114,23.93,31.101,38.409,42.57,48.503,53.025])]:
        z=7.90 if upper else 5.15
        name='Upper' if upper else 'Main';alias='U' if upper else 'M'
        parent=collection(name+' • Air distribution',top)
        harness=collection(name+' • Harnesses',top)
        slots=collection(name+' • Slot diffusers',top)
        for s in [-1,1]:
            key=alias+('L' if s<0 else 'R')
            looms(harness,alias,11.599 if not upper else 11.988,cuts[-1]-.041,.111 if upper else .223,10.421 if upper else 7.654,s)
            for i,(l,r) in enumerate(zip(cuts,cuts[1:])):
                b=Batch();g=Batch()
                u=i+8 if upper else i
                y=.415 if upper else 1.005
                w=.153 if upper else .144
                h=.074 if upper else .046
                height=10.399 if upper else 7.660
                a,bx=l+.018,r-.018
                n=run(b,a,bx,y*s,height,w,h,A.blanket)
                for x in np.linspace(a+.222,bx-.296,n):
                    stamp(b,x,y*s,height+h+.001,u,1.05)
                    # Sensor bezel, zone tag and a retaining saddle.
                    p=Vector((x+.115,y*s,height+h))
                    b.cylinder(p-Vector((0,0,.003)),p+Vector((0,0,.009)),.018,P.al,14)
                    b.cylinder(p+Vector((0,0,.009)),p+Vector((0,0,.014)),.011,A.cuff,12)
                    b.box((x-.125,y*s,height+h+.005),(.023,w*1.72,.009),A.primer,.002)
                    for d in (-1,1):
                        b.beam((x-.125,y*s+d*w*.84,height+h),(x-.125,y*s+d*w*.986,height),.023,.008,A.primer)
                m=round((r-l)/.718)
                for j,x in enumerate(np.linspace(l+.344,r-.344,m)):
                    # Seat each grille between joins and clear the exit lights.
                    breaks=[7.459 if upper else 6.642,11.46 if upper else FORWARD[1],WELL_X+.04]
                    seams=[q for lo,hi in zip(breaks,breaks[1:]) for q in np.linspace(lo+.008,hi-.011,max(2,round((hi-lo)/1.269)+1))]
                    if not upper:seams.extend(MD)
                    def open_bay(k):
                        return min(abs(k-z0) for z0 in seams)>(.148 if i==0 else .205)
                    x=next((x+d for d in [0]+[f*l0 for l0 in np.arange(.01,.39,.01) for f in (1,-1)] if open_bay(x+d) and l+.104<x+d<r-.104),x)
                    q=.872 if upper else 1.984
                    hf=overhead(x,q,z)
                    branch(b,g,x,s,y+w-.012,height-.006,q,hf,upper,i==0)
                o=b.finish(key+' • Zone '+str(i+1)+' • Ducts and takeoffs',parent)
                o['zone']=alias+str(i+1);o['Air outlets']=m
                g.finish(key+' • Zone '+str(i+1)+' • Cabin outlets',slots)

