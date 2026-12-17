"""Trent 970 visual study for D-AIMK, local metres from the intake lip datum.

The three-spool architecture, fan diameter and count, stage counts and
direction of rotation follow the public product poster and EASA.E.012.
Profiles and internal detail here are artistic, not manufacturing geometry.
Each split ring has an axial cut plane and an individually addressed other
half. The engine attaches to the same X axis as the installed fan.
"""
from pathlib import Path
from math import *
from dataclasses import dataclass
from collections import defaultdict, Counter
import math
import bpy
import numpy as np
from mathutils import Vector as V, Matrix
from machinery import Parts,circular as P,X,Y,Z,O,PALETTE,material,fan_parts,basis
from studio import collection

# Anodised edges and cut satin faces distinguish the concentric tubes.
PALETTE.update({
    'Section • ferric oxide':('a35b46',.34,.40),
    'Severed alloy':('cdaf91',.30,.58),
    'LP • Blue steel':('496f87',.32,.81),
    'IP • Brass':('b89158',.315,.78),
    'HP • Copper nickel':('b47156',.315,.83),
    'Front cone':('a3b6bb',.33,.81),
    'Bearing cavity':('292d30',.45,.64),
    'Cage':('c19b57',.296,.86),
    'Bores':('12151c',.55,.16),
    'White titanium':('bdc6ca',.245,.84),
    'Hydroformed titanium':('80878a',.315,.92),
    'Stellite':('ac9989',.27,.77),
    'Coated rotor':('93897c',.39,.76),
    'Ceramic coating':('c9b9a2',.46,.56),
    'Ceramic tile':('9f9080',.41,.63),
    'Heat bloom':('635d69',.37,.85),
    'Steel blue':('545e6d',.29,.85),
    'Inspection marker':('bf4f2c',.443,.31),
    'Clocking band':('b1a089',.22,.84),
    'Casing':('879397',.437,.68),
    'Flame tube':('7d685b',.385,.78),
    'Oil line':('b98758',.33,.72),
    'Wire braid':('939798',.418,.72),
    'Black ceramic':('23262d',.36,.26),
    'Lacquer':('354750',.406,.46),
    'Fire sleeve':('ba4a22',.52,.25),
    'Fire seal':('78372b',.53,.39),
    'Insulation':('d7c6a9',.60,.11),
    'Index':('efdbab',.37,.43),
    'Guide':('626e72',.362,.82)
})
LP,IP,HP='Low pressure','Intermediate pressure','High pressure'
STATIC='Stationary'
SHADE={LP:'LP • Blue steel',IP:'IP • Brass',HP:'HP • Copper nickel',STATIC:'Steel'}
SHORT={LP:'LP',IP:'IP',HP:'HP',STATIC:'Fixed'}
CUT='Section • ferric oxide'
FACE='Severed alloy'
START,END=.642,6.1195
ORIGIN=np.eye(4)
CUT_A,CUT_B=-pi/2,pi/2

def across(a):return P(0,1,a)
def tangent(a):return P(0,1,a+pi/2)
def R(a):return Matrix.Rotation(a,3,'X')
def angles(n,phase=0.):
    assert not n%2
    return (CUT_A+tau*(i+.5+phase)/n for i in range(n//2))
def pairs(a):return list(zip(a,a[1:]+a[:1]))
def mix(a,b,t):return (1-t)*a+b*t

class Half(Parts):
    """Right-hand half of an engine part, including its visible section faces."""
    def lathe(self,profile,k,cap=FACE,n=80,arc=None,smooth=True):
        # Clockwise meridian gives an outward normal on increasing-x edges.
        p=list(profile)
        if p[-1]==p[0]:p.pop()
        assert len(p)>=3 and min(r for x,r in p)>0 and all(a!=b for a,b in pairs(p)),p
        if sum(x*v-u*y for (x,y),(u,v) in pairs(p))>0:p.reverse()
        a,b=arc or (CUT_A,CUT_B)
        sweep=[a+(b-a)*j/n for j in range(n+1)]
        rows=[self.row(P(x,r,t) for t in sweep) for x,r in p]
        for j,(u,v) in enumerate(pairs(rows)):
            x,r=p[j];x2,r2=p[(j+1)%len(p)]
            m=k if isinstance(k,str) else k(x,r,x2,r2)
            self.join(u,v,m,closed=False,s=smooth and abs(x-x2)>1e-6)
        self.face([r[0] for r in rows],cap,False)
        self.face([r[-1] for r in rows][::-1],cap,False)
    def drum(self,x0,x1,inside,outside,k,edge=.001,cap=FACE,n=80):
        assert x1>x0 and outside>inside>0
        e=min(edge,.42*(x1-x0),.42*(outside-inside))
        if e<1e-6:p=[(x0,inside),(x0,outside),(x1,outside),(x1,inside)]
        else:
            p=[(x0,inside+e),(x0,outside-e),(x0+e,outside),(x1-e,outside),
               (x1,outside-e),(x1,inside+e),(x1-e,inside),(x0+e,inside)]
        self.lathe(p,k,cap,n)
    def hoop(self,x,r,t,k,n=80,j=10):
        self.lathe([(x+t*cos(q*tau/j),r+t*sin(q*tau/j)) for q in range(j)],k,k,n)
    def collar(self,x,r,width,height,k,nbolts=0,bearing=1.,cap=CUT):
        self.drum(x-width/2,x+width/2,r,r+height,k,.0012,cap)
        if nbolts:
            for a in angles(nbolts):
                v=P(x+width/2*bearing,r+height*.56,a)
                self.fastener(v,X*bearing,min(height*.225,.0068),'Silver')
    def fastener(self,p,d,r,k='Silver',washer=True):
        u=V(d).normalized()
        if washer:
            self.rod(p-u*r*.14,p+u*r*.32,r*1.35,'Steel',10)
            p+=u*r*.32
        self.rod(p,p+u*r*.72,r,k,6)
        self.rod(p+u*r*.72,p+u*r*.81,r*.813,k,6,.68*r)
        self.rod(p+u*r*.81,p+u*r*.83,.341*r,'Bearing cavity',6)
    def bead(self,x,r,w,h,k='Steel'):
        self.lathe([(x-w*.5,r),(x-w*.31,r+h*.89),(x+.25*w,r+h),(x+w*.5,r)],k,k,72)
    def bearing(self,x,r,outer,n,roller):
        # Conventional location or radial bearing with two races and a pocket cage.
        gap=outer-r
        mid=(r+outer)*.5
        width=gap*(.57 if roller else .45)
        for a,b in [(r,r+gap*.169),(outer-gap*.169,outer)]:
            self.drum(x-width,x+width,a,b,'Steel',edge=.0018,cap=CUT,n=60)
            for s in (-1,1):
                q=x+width*s
                self.drum(q-.0014,q+.0014,a-.0002,b+.0003,'Bearing cavity',edge=.00055,n=48)
        for side in (-1,1):
            q=x+width*.91*side
            self.drum(q-gap*.055,q+gap*.055,mid-gap*.199,mid+gap*.199,'Cage',.0008,n=64)
        radius=gap*.318
        for a in angles(n):
            pos=P(x,mid,a)
            if roller:
                length=width*.778
                self.rod(pos-X*length,pos+X*length,radius,'Chrome',14,edge=gap*.046)
            else:
                q=[-pi*.497+j*(pi*.994)/12 for j in range(13)]
                self.rows(([pos+P(radius*sin(t),radius*cos(t),i*tau/16) for i in range(16)] for t in q),'Chrome',cap=True)
            v=P(x,mid,a+pi/n)
            self.rod(v-X*width*.99,v+X*width*.99,radius*.183,'Cage',7)

@dataclass
class Piece:
    name:str
    group:str
    mesh:object
    spool:str=STATIC
    layer:str='Mechanism'
    half:bool=True
    count:int=0
    side:str='both'

class Set:
    def __init__(self):self.parts=[]
    def add(self,g,n,group,spool=STATIC,layer='Mechanism',half=True,count=0,side='both'):
        me=g.mesh('970 • '+n)
        if me.validate(verbose=False):raise ValueError(n+' invalid topology')
        self.parts.append(Piece(n,group,me,spool,layer,half,count,side))
        return me

# Rim and bore radii at the beginning and end of each blade stage.
# The seven turbine stages have stators first, compressors rotors first.
@dataclass(frozen=True)
class Module:
    title:str
    section:str
    spool:str
    hot:bool
    x:tuple
    inner:tuple
    outer:tuple
    counts:tuple
    guides:tuple
    bore:tuple
    @property
    def N(self):return len(self.counts)
    def radii(self,i,t):
        return mix(self.inner[i],self.inner[i+1],t),mix(self.outer[i],self.outer[i+1],t)
    def xat(self,i,t):return mix(self.x[i],self.x[i+1],t)

mods=[
 Module('Intermediate compressor','02   Intermediate compressor',IP,False,
    (2.326,2.489,2.625,2.755,2.866,2.967,3.057,3.139,3.212),
    (.299,.316,.329,.338,.343,.347,.35,.353,.356),
    (.602,.554,.528,.502,.49,.478,.468,.458,.45),
    (30,34,40,44,48,54,60,66),(40,44,48,54,60,64,70,78),
    (.158,.173,.181,.177,.174,.159,.156,.198)),
 Module('High compressor','04   High compressor',HP,False,
    (3.399,3.517,3.622,3.716,3.796,3.871,3.941),
    (.301,.312,.317,.321,.324,.326,.328),
    (.423,.402,.391,.381,.373,.368,.364),
    (40,48,54,62,70,76),(52,56,62,68,76,84),
    (.158,.168,.182,.199,.208,.212)),
 Module('High turbine','06   High turbine',HP,True,
    (4.568,4.76),(.287,.267),(.404,.452),(72,),(48,),(.149,)),
 Module('Intermediate turbine','07   Intermediate turbine',IP,True,
    (4.779,4.978),(.268,.269),(.466,.535),(58,),(44,),(.119,)),
 Module('Low turbine','08   Low turbine',LP,True,
    (5.005,5.156,5.326,5.504,5.713,5.939),
    (.269,.277,.286,.303,.326,.368),
    (.557,.617,.683,.739,.778,.794),
    (72,70,72,78,84),(66,66,74,78,78),
    (.161,.182,.203,.213,.162))
]
assert [m.N for m in mods]==[8,6,1,1,5]


def blade(g,x,r0,r1,chord,a,step,hand,hot,k,sweep=0.,n=8,m=8,edge=None):
    """Twisted, swept double-sided aerofoil. Chord and tangent lean are local."""
    around=[(.5-.5*cos(tau*i/(2*n)),1 if i<=n else -1) for i in range(2*n)]
    # The taper is evaluated along each raked span from annulus to tip.
    rings=[]
    for j in range(m+1):
        v=.5-.5*cos(pi*j/m)
        row=[]
        for u,side in around:
            cut=mix(1.,.839 if hot else .727,v)+.048*sin(pi*v)
            t=(u-.5)*cut+sweep*(v*v-.32)+.03*sin(pi*v)
            xx=x+t*chord
            base=r0(t) if callable(r0) else r0
            tip=r1(t) if callable(r1) else r1
            r=mix(base,tip,v)
            blade_slope=.335+.275*v if not hot else .46-.112*v
            bow=(.31 if hot else .132)*(1-.28*v)
            off=hand*((u-.5)*blade_slope+bow*sin(pi*u)+(.06 if hot else -.049)*sin(2*pi*v))
            thick=min(chord*.089,step*r*(.056 if not hot else .073))*(1-.50*v)
            tskin=2.597*sqrt(u)*(1-u)*side*thick
            angle=a+step*off+tskin/r
            xx-=tskin*hand*.44
            row.append(P(xx,r,angle))
        rings.append(g.row(row))
    if not edge:
        for i,j in zip(rings,rings[1:]):g.join(i,j,k)
    else:
        for u,v in zip(rings,rings[1:]):
            for i in range(len(u)):
                j=(i+1)%len(u)
                g.face([u[i],u[j],v[j],v[i]],edge if i in (0,len(u)-1) else k)
    g.face(rings[0][::-1],k,False);g.face(rings[-1],k,False)
    return rings

def rootslot(g,x,r,a,w,dx,h,k):
    outline=[(-.68,.7),(.68,.7),(.53,.36),(1.,-.43),(.91,-.76),(.54,-1.),(-.54,-1.),(-.91,-.76),(-1.,-.43),(-.53,.36)]
    # Local tangent crossed with the radius points towards the engine nose.
    g.rows([[P(xx,r+h*y,a+w*z/r) for z,y in outline] for xx in (x-dx/2,x+dx/2)],k,s=False,cap=True)
def stage_name(m,i):
    return {LP:'LP',IP:'IP',HP:'HP'}[m.spool]+('T' if m.hot else 'C')+f' {i+1:02}'

def disk(m,i,g):
    d=m.x[i+1]-m.x[i]
    hu,hv=m.inner[i:i+2]
    h=lambda t:mix(hu,hv,t)
    x=lambda t:m.xat(i,t)
    point=.721 if m.hot else .253
    mid=x(point)
    bore=m.bore[i]
    neck=h(point)-(.041 if m.hot else .035)
    span=neck-bore
    mat='Heat bloom' if m.hot else 'Titanium'
    # Disc and thickened bore are one turned section, not overlapping tubes.
    f=lambda t:mid+t*d
    g.lathe([(f(-.18),bore+.006),(f(-.18),bore+.021),(f(-.14),bore+.028),
      (f(-.077),bore+span*.405),(f(-.055),bore+span*.65),(f(-.074),neck-.026),
      (f(-.104),neck-.013),(f(-.239),neck),(f(-.246),h(point-.246)-.014),
      (f(.244),h(point+.244)-.014),(f(.231),neck),(f(.096),neck-.012),
      (f(.063),neck-.021),(f(.047),bore+span*.62),(f(.067),bore+span*.38),
      (f(.139),bore+.03),(f(.168),bore+.021),(f(.168),bore+.004),
      (f(.146),bore),(f(-.152),bore)],mat,CUT)
    x0=0 if i else .022;x1=1 if i<m.N-1 else .982
    # Pressed rotor drum, thin stepped rim and rubbing lands.
    g.lathe([(x(x0),h(x0)-.022),(x(x0),h(x0)-.013),(x(x1),h(x1)-.013),
        (x(x1),h(x1)-.022)],'Titanium' if not m.hot else 'Hot section')
    for t in ((.05,.133,.226) if m.hot else (.593,.736,.914)):
        g.lathe([(x(t-.022),h(t-.022)-.0135),(x(t-.017),h(t-.017)-.0058),
                 (x(t+.004),h(t+.004)-.0055),(x(t+.022),h(t+.022)-.0134)],'Clocking band',CUT,60)
    # Individual annulus platforms with a key below each blade.
    N=m.counts[i]
    for a in angles(N):
        step=tau/N
        ta,tb=point-.222,point+.223
        profile=[(x(ta),h(ta)-.0134),(x(ta),h(ta)-.002),(x(ta+.012),h(ta+.012)),
                 (x(tb-.012),h(tb-.012)),(x(tb),h(tb)-.002),(x(tb),h(tb)-.0135)]
        g.lathe(profile,'Coated rotor' if m.hot else 'Steel blue','Black ceramic',4,
                arc=(a-step*.494,a+step*.494))
        rootslot(g,mid,h(point)-.019,a,step*h(point)*.198,d*.461,.011,'Stellite' if m.hot else 'Silver')
    # Colour annulus retained on each disc so the trains can be followed at a glance.
    g.drum(f(-.193),f(-.1801),bore+.008,bore+.017,SHADE[m.spool],.00032,n=54)
    if i in (0,m.N-1):
        for a in angles(24):
            g.fastener(P(f(-.182),bore+.012,a),-X,.00325,'Inconel')
    if m.hot:
        for a in angles(max(20,m.counts[i]//2//2*2)):
            at=P(f(.243),h(point+.243)-.018,a)
            g.rod(at,at+.0009*X,.0038,'Bores',8)

def stage(m,i,out):
    d=m.x[i+1]-m.x[i];p=stage_name(m,i)
    plate=Half()
    disk(m,i,plate)
    out.add(plate,p+' • Disc, dovetails and seal lands',m.section,m.spool,'Disc')
    for moving in (True,False):
        spool=m.spool if moving else STATIC
        count=(m.counts if moving else m.guides)[i]
        a0=(.721 if moving else .229) if m.hot else (.253 if moving else .756)
        chord=(.397 if moving else .349)*d
        g=Half()
        hand=(-1 if m.spool==HP else 1)*(1 if moving else -1)
        if m.hot:surface='Stellite' if moving else 'Ceramic coating'
        else:surface='White titanium' if moving else 'Guide'
        x=m.xat(i,a0);r,R=m.radii(i,a0)
        def low(t):return m.radii(i,a0+t*chord/d)[0]+(-.0021 if moving else .0033)
        def high(t):return m.radii(i,a0+t*chord/d)[1]+(-.0027 if moving else .0015)
        for a in angles(count):
            blade(g,x,low,high,chord,a,tau/count,hand,m.hot,surface,.049 if m.hot else .078,
                  n=9 if m.hot else 8,m=9 if m.hot or i<4 else 6,
                  edge=('Ceramic coating' if m.hot else 'Wear') if moving else None)
        if not moving:
            a,b=a0-.187,a0+.18
            u,v=m.xat(i,a),m.xat(i,b)
            ri,rj=m.radii(i,a)[0],m.radii(i,b)[0]
            g.lathe([(u,ri-.0035),(u,ri+.002),(u+.002,ri+.005),(v-.002,rj+.005),
                     (v,rj+.002),(v,rj-.0035)],'Heat bloom' if m.hot else 'Steel',CUT)
        if m.hot and moving:
            # Segmented tip pads and circumferential knife edges.
            start,end=a0-.201,a0+.193
            x0,x1=m.xat(i,start),m.xat(i,end)
            ra,rb=m.radii(i,start)[1],m.radii(i,end)[1]
            for a in angles(count):
                g.lathe([(x0,ra-.008),(x0,ra-.003),(x1,rb-.003),(x1,rb-.008)],
                     'Coated rotor','Bearing cavity',4,(a-.493*tau/count,a+.493*tau/count))
        out.add(g,p+' • '+('Rotor blades' if moving else 'Guide vanes'),m.section,spool,'Blades' if moving else 'Vanes',count=count)

def barrel(m,out):
    g=Half()
    for i in range(m.N):
        r0,r1=m.outer[i:i+2];u,v=m.x[i:i+2];d=v-u
        p=lambda t:mix(r0,r1,t)
        x=lambda t:mix(u,v,t)
        guide=.229 if m.hot else .756
        def k(x,r,a,s):
            if r<=p((x-u)/d)+.003 and s<=p((a-u)/d)+.003:return 'Black ceramic' if m.hot else 'Steel blue'
            return ('Hot section' if i%2 else 'Coated rotor') if m.hot else ('Casing' if i%2 else 'Front cone')
        g.lathe([(u,r0),(u,r0+.019),(x(.046),p(.046)+.022),(x(.18),p(.18)+.017),
                (x(.845),p(.845)+.015),(x(.956),p(.956)+.019),(v,r1+.018),(v,r1)],
                k,CUT,n=88)
        g.lathe([(x(guide-.14),p(guide-.14)+.015),(x(guide-.115),p(guide-.115)+.024),
            (x(guide+.108),p(guide+.108)+.024),(x(guide+.141),p(guide+.141)+.014)],'Jet' if m.hot else 'Steel',CUT)
        if i and i not in (2,m.N-1):
            g.collar(u,r0+.017,.013,.012,'Bronze' if m.hot else 'Silver')
    for t in (0,-1):
        r=m.outer[t]
        g.collar(m.x[t]+(.008 if t==0 else -.008),r+.016,.016,.034,'Inconel' if m.hot else 'Steel',40,-1 if t==0 else 1)
    if m.N>=5:
        g.collar(m.x[m.N//2],m.outer[m.N//2]+.021,.021,.021,'Titanium',48)
    # Horizontal split lines, an external flange alongside the section plane.
    for sign in (-1,1):
        a=sign*(pi/2-.055)
        for i in range(m.N):
            x0,x1=m.x[i:i+2];r0,r1=m.outer[i:i+2]
            length=hypot(x1-x0,r1-r0)
            p=P((x0+x1)*.5,.034+(r0+r1)*.5,a)
            rotation=R(a)@Matrix.Rotation(atan2(r1-r0,x1-x0),3,'Z')
            g.box(p,(length*.984,.034,.013),'Titanium',rotation,.0025)
            for t in (.20,.68):
                q=P(m.xat(i,t),m.radii(i,t)[1]+.039,a)
                g.fastener(q+tangent(a)*.006*sign,tangent(a)*sign,.0041,'Inconel')
    out.add(g,SHORT[m.spool]+(' turbine' if m.hot else ' compressor')+' • Double wall and split flanges',m.section,STATIC,'Case')


def shafts(out):
    floor='03   Transmission and supports'
    # Shells, not solid coaxial rods. Each one follows its own hub.
    for name,q,s,e,ri,ro in [
            ('Long shaft',LP,1.395,6.057,.059,.074),
            ('Intermediate quill',IP,2.139,4.935,.091,.107),
            ('Outer quill',HP,3.271,4.737,.121,.137)]:
        g=Half()
        g.drum(s,e,ri,ro,SHADE[q],.0024,CUT)
        for x in (s+.015,e-.016):
            g.drum(x-.013,x+.013,ro,ro+.0045,'Stellite',.0012,n=64)
            for a in angles(24):
                g.box(P(x,ro+.0045,a),(.016,.004,.0064),'Steel',R(a))
        # Circumferential identification stripes on lands clear of the bearing races.
        for x in (s+.072,e-.071):
            g.drum(x-.005,x+.005,ro,ro+.0013,'Clocking band',.00045,n=64)
        out.add(g,SHORT[q]+' • '+name,floor,q,'Shaft')
    # The bearing bells join the arms to the discs at different stations.
    for q,groups in [
      (LP,[(1.541,1.611,.074,.401),(5.317,5.09,.074,.165),
           (5.557,5.436,.074,.205),(5.682,5.866,.074,.165)]),
      (IP,[(2.307,2.367,.107,.166),(3.035,3.155,.107,.205),
           (4.883,4.923,.107,.132)]),
      (HP,[(3.346,3.429,.137,.174),(4.014,3.89,.137,.218),
           (4.642,4.705,.137,.163)])]:
        g=Half()
        for u,v,r,R1 in groups:
            dx=.013 if v>=u else -.013
            g.lathe([(u-1.6*dx,r),(u-1.35*dx,r+.014),(u,r+.018),
                (mix(u,v,.67)-dx*.4,mix(r,R1,.61)),(v-dx,R1-.011),(v-dx,R1),
                (v+dx,R1),(v+dx,R1-.011),(mix(u,v,.57)+dx*.83,mix(r,R1,.58)),
                (u+dx,r+.011),(u+1.65*dx,r+.01),(u+1.72*dx,r)],SHADE[q],CUT)
        out.add(g,SHORT[q]+' • Conical disc drives',floor,q,'Shaft')
    for title,x,r,outer,n,roller in [
       ('LP • Forward roller',1.973,.074,.126,32,1),
       ('IP • Forward roller',2.207,.107,.163,36,1),
       ('LP • Location race',3.229,.074,.090,44,0),
       ('IP • Location race',3.240,.107,.148,38,0),
       ('HP • Location race',3.307,.137,.198,40,0),
       ('HP • Turbine roller',4.465,.137,.19,40,1),
       ('IP • Turbine roller',4.828,.107,.165,32,1),
       ('LP • Tail roller',6.001,.074,.148,24,1)]:
        g=Half();g.bearing(x,r,outer,n,roller)
        for k in (-1,1):
            t=x+k*(outer-r)*.614
            g.drum(t-.002,t+.002,r+.004,outer-.004,'Bearing cavity',.00074,n=56)
        out.add(g,title,floor,STATIC,'Bearing',count=n)
    g=Half()
    # Coaxial housings. Oil seals have a set of raised labyrinth lands.
    for x,w,r,h in [(1.973,.047,.126,.178),(2.207,.048,.163,.199),
                     (3.24,.033,.148,.212),(3.307,.061,.198,.240),
                     (4.465,.057,.19,.212),(4.828,.047,.165,.203),(6.001,.071,.148,.226)]:
        g.lathe([(x-w,r+.004),(x-w,h-.005),(x-w+.007,h),
            (x-w+.012,h),(x-w+.016,h-.009),(x+w-.016,h-.009),
            (x+w-.013,h),(x+w-.004,h),(x+w,h-.005),
            (x+w,r+.005),(x+w-.006,r),(x-w+.005,r)],'Steel blue',CUT,60)
        for j in range(3):
            u=x+w*.185*(j-1)
            g.bead(u,h-.0098,w*.162,.004,'Inconel')
        for a in angles(22):g.fastener(P(x-w,h-.011,a),-X,.00325,'Steel')
    out.add(g,'Sumps • Seal lands, retainer lips and fasteners',floor,STATIC,'Bearing')
    # Front and intermediate frame. The main structural vanes sit in
    # channels deliberately separated from the revolving drums.
    for name,x,d,h0,h1,r0,r1,N,group in [
         ('Front bearing housing',2.106,.102,.364,.30,.672,.639,16,'01   Fan and inlet'),
         ('Intermediate casing',3.214,.181,.355,.301,.45,.424,14,floor),
         ('Tail bearing housing',5.942,END-5.942,.368,.434,.795,.808,12,'09   Tail bearing housing')]:
        g=Half()
        g.lathe([(x,h0),(x+d,h1),(x+d,h1-.032),(x+.76*d,h1-.042),
          (x+.68*d,.225),(x+.38*d,.212),(x+.29*d,h0-.048),(x,h0-.039)],'Titanium',CUT)
        g.lathe([(x,r0),(x,r0+.019),(x+d*.23,r0+.025),(x+d*.711,r1+.027),
                (x+d,r1+.022),(x+d,r1)],'Casing',CUT)
        for a in angles(N):
            blade(g,x+.5*d,mix(h0,h1,.43)-.023,mix(r0,r1,.51)+.024,
                .751*d,a,tau/N,.138,False,'Silver',.12,8,7,'Wear')
            at=P(x+.49*d,mix(r0,r1,.5)+.013,a)
            g.box(at,(d*.53,.044,.038),'Steel',R(a),.008)
            g.fastener(at+across(a)*.021,across(a),.009,'Inconel')
        g.collar(x+.53*d,mix(r0,r1,.5)+.025,.014,.025,'Titanium',N*2)
        out.add(g,name,group,STATIC,'Support',count=N)
    g=Half()
    # Aft bearing flange is the aft dimension datum in EASA.E.012.
    g.lathe([(6.061,.188),(6.08,.177),(END-.01,.184),(END,.196),
          (END,.244),(END-.019,.244),(END-.024,.218),(6.063,.216)],'Inconel',CUT)
    g.drum(6.058,6.09,.058,.094,'Steel',.004)
    for a in angles(28):
        g.fastener(P(END,.221,a),X,.009,'Silver')
    out.add(g,'Tail flange • Plug mounting face','09   Tail bearing housing',STATIC,'Bearing')

def variable(out):
    sec='02   Intermediate compressor'
    m=mods[0]
    start,stop=2.208,2.326
    g=Half()
    g.lathe([(start,.302),(start,.286),(stop,.281),(stop,.299)],'Casing',CUT)
    g.lathe([(start,.639),(start,.664),(stop,.628),(stop,.602)],'Casing',CUT)
    for a in angles(36):
        blade(g,2.267,.295,.636,.089,a,tau/36,-1.,False,'Steel blue',.013,9,10,'Titanium')
    out.add(g,'IPC • Variable inlet vanes',sec,STATIC,'Vanes',count=36)
    links=[(2.267,.622,36)]
    links.extend((m.xat(i,.756),m.radii(i,.756)[1],m.guides[i]) for i in [0,1])
    g=Half()
    lever=Half()
    for x,r,count in links:
        top=r+.083
        g.drum(x-.047,x-.024,top-.011,top,'Casing',.0014,CUT)
        g.drum(x-.044,x-.027,top-.003,top+.0016,'Clocking band',.0006,CUT)
        for a in angles(count):
            u=across(a);t=tangent(a)
            p=P(x,r+.019,a)
            lever.rod(p-u*.019,p+u*.026,.0125,'Steel blue',16,end=.0114,edge=.0012)
            lever.rod(p+u*.024,p+u*.071,.006,'Chrome',12)
            q=p+u*.065
            lever.rod(q-u*.0082,q+u*.0075,.014,'Casing',14,edge=.0022)
            lever.fastener(q+u*.007,u,.0043,'Steel')
            w=P(x-.0344,top+.006,a+tau/count*.182)
            lever.hose([q,w],.0066,'Titanium',8,0)
            lever.rod(w-u*.012,w+u*.009,.008,'Silver',12)
            lever.fastener(w+u*.009,u,.0042,'Inconel')
    out.add(g,'IPC • Unison bands',sec,STATIC,'Case')
    out.add(lever,'IPC • Vane spindles, clevises and nuts',sec,STATIC,'Case')
    g=Half()
    a=.684;u=across(a)
    for x,r,N in links:
        p=P(x-.0344,r+.095,a)
        g.box(p,(.04,.061,.048),'Steel',R(a),.0076)
        g.fastener(p+u*.032,u,.012,'Chrome')
    p0,p1,p2=(P(x-.035,r+.117,a) for x,r,N in links)
    g.hose([p0,p1,p2],.013,'Inconel',12,0)
    p3=P(2.921,.586,a+.035)
    d=(p3-p2).normalized()
    g.rod(p2,p2+d*.145,.014,'Chrome',16)
    g.rod(p2+d*.096,p3,.032,'Titanium',22,edge=.003)
    for t in (0.,.113):
        p=p2+d*(.093+t)
        g.rod(p,p+.014*d,.035,'Bronze',18,edge=.0022)
    g.hose([p3,p3+.02*u,P(2.986,.614,a+.02),P(3.121,.602,.43)],.0052,'Hose',10,4)
    out.add(g,'IPC • Alignment beam and actuator',sec,STATIC,'Case')


def tile(g,x0,x1,ro,ra,arc,k,inner=False):
    """One curved liner segment with a real, flared through-hole."""
    xm=(x0+x1)*.5
    R=ro(.5)
    hw=x1-xm
    ha=arc*.486
    sign=-1. if inner else 1.
    s=min(hw,R*ha)*.339
    def rim(t):
        dx,dy=hw*cos(t),ha*sin(t)
        scale=max(abs(cos(t)),abs(sin(t)))
        return dx/scale,dy/scale
    def point(dx,da,extra):
        r=ro(.5+.5*dx/hw)
        return P(xm+dx,r+sign*extra,ra+da)
    rows=[[] for i in range(8)]
    for i in range(24):
        t=tau*i/24
        dx,da=rim(t)
        for row,d,e,z in [(0,dx,da,-.0048),(1,dx,da,-.00165),(2,dx*.964,da*.963,0),
                     (3,s*1.35*cos(t),s*1.35*sin(t)/R,0),
                     (4,s*1.15*cos(t),s*1.15*sin(t)/R,.0028),
                     (5,s*cos(t),s*sin(t)/R,.0028),
                     (6,s*.941*cos(t),s*.941*sin(t)/R,.001),
                     (7,s*.941*cos(t),s*.941*sin(t)/R,-.0048)]:
            rows[row].append(point(d,e,z))
    rings=[g.row(r) for r in rows]
    for j,(a,b) in enumerate(pairs(rings)):
        mat='Bearing cavity' if j==6 else 'Stellite' if j in (3,4,5) else 'Heat bloom' if j==0 else k
        g.join(a,b,mat,s=j in (2,3,5,6),rev=not inner)
    # Smaller relief, lap rivets and heat staining at the edges.
    for side in (-1,1):
        for i in range(5):
            dx=hw*(i-2)*.319
            da=ha*.809*side
            o=point(dx,da,-.00015)
            g.rod(o,point(dx,da,.00068),.00215 if not inner else .00171,'Bearing cavity',7)
        for v in (-.77,.77):
            g.rod(point(hw*v,side*ha*.51,-.001),point(hw*v,side*ha*.51,.00125),.0029,'Stellite',8)

def burner(out):
    sec='05   Annular combustor'
    g=Half()
    g.lathe([(3.941,.328),(3.941,.308),(3.993,.284),(4.108,.249),
      (4.288,.216),(4.499,.226),(4.568,.252),(4.568,.287),
      (4.54,.282),(4.484,.251),(4.248,.239),(4.114,.264),
      (3.99,.306)],'Inconel',CUT)
    g.lathe([(3.941,.364),(3.941,.381),(4.021,.441),(4.046,.452),
       (4.13,.478),(4.274,.486),(4.446,.464),(4.532,.43),
       (4.568,.424),(4.568,.404),(4.532,.407),(4.422,.445),
       (4.269,.469),(4.141,.462),(4.054,.441),(4.018,.42)],'Heat bloom',CUT)
    g.collar(4.075,.45,.024,.044,'Bronze',40,-1)
    g.collar(4.449,.453,.023,.042,'Titanium',44)
    g.drum(4.428,4.441,.46,.484,'Stellite')
    for x,r in [(3.984,.418),(4.174,.48),(4.319,.481),(4.413,.466),(4.506,.439)]:g.hoop(x,r,.005,'Stellite',72,8)
    out.add(g,'Annulus • Diffuser, casing and end flanges',sec,STATIC,'Case')
    inner=Half();outer=Half()
    # The inner and outer walls taper back towards the turbine.
    xs=[4.112,4.214,4.325,4.434,4.553]
    rin=[.289,.269,.268,.275,.285]
    rout=[.407,.427,.425,.416,.402]
    for index in range(4):
        for inside,g,values,n in [(True,inner,rin,32),(False,outer,rout,40)]:
            t=values[index:index+2];u=xs[index];v=xs[index+1]
            for j,a in enumerate(angles(n)):
                k=('Ceramic tile','Flame tube','Coated rotor','Ceramic tile','Ceramic tile')[(j+3*index)%5]
                tile(g,u+.0013,v-.0013,lambda q:mix(t[0],t[1],q),a,tau/n,k,inside)
            if index>0:
                g.hoop(u,t[0]+(-.003 if inside else .003),.0033,'Clocking band')
    out.add(inner,'Combustor • Inner tiled liner',sec,STATIC,'Liner',count=128)
    out.add(outer,'Combustor • Outer tiled liner',sec,STATIC,'Liner',count=160)
    g=Half()
    for r in (.287,.407):
        g.hoop(4.105,r,.006,'Inconel')
    for a in angles(20):
        u,t=across(a),tangent(a)
        o=P(4.114,.348,a)
        # Recessed ferrule, angled vanes, machined metering cone.
        for u0,u1,r0,r1,mat in [(-.077,-.058,.019,.027,'Steel'),
             (-.058,-.043,.035,.035,'Stellite'),
             (-.043,-.021,.028,.04,'Heat bloom'),(-.021,-.015,.051,.052,'Clocking band'),
             (-.015,.001,.05,.058,'Inconel'),(.001,.007,.058,.054,'Bronze'),
             (.007,.011,.051,.045,'Stellite'),(.011,.013,.046,.046,'Black ceramic')]:
            g.rod(o+u0*X,o+u1*X,r0,mat,32,r1,.0013)
        for i in range(16):
            p=a+i*tau/16
            b=across(p)
            h=tangent(p)
            g.hose([o+.019*X+.017*b-.004*h,o+.022*X+.03*b,o+.014*X+.042*b+.005*h],.0032,'Stellite',7,0)
        g.rod(o+.004*X,o+.022*X,.0175,'Inconel',20,.012,.002)
        g.rod(o+.022*X,o+.024*X,.0107,'Bearing cavity',14,.009)
        # Ceramic-lipped dome edges and outer boss.
        g.hose([P(4.112,.286,a-.151),P(4.097,.297,a-.151),P(4.08,.347,a-.151),
          P(4.097,.397,a-.151),P(4.112,.407,a-.151)],.0046,'Heat bloom',9,3)
        g.hose([o-.07*X,o-.075*X+u*.026,P(4.037,.429,a),P(4.02,.468,a)],.0103,'Inconel',12,3)
        q=P(4.02,.446,a)
        g.rod(q-.012*u,q+.014*u,.026,'Stellite',20,edge=.002)
        for k in (-1,1):g.fastener(q+.015*u+t*k*.018,u,.0043,'Steel')
        g.rod(q+.014*u,q+.044*u,.013,'Steel',8)
        g.rod(q+.044*u,q+.051*u,.0147,'Bronze',6)
        g.rod(q+.051*u,q+.064*u,.009,'Chrome',10)
    out.add(g,'Combustor • Twenty swirl cups, ferrules and domes',sec,STATIC,'Swirlers',count=20)
    g=Half()
    for j,r in enumerate((.517,.530)):
        x=4.088+j*.041
        g.hoop(x,r,.009,'Fire sleeve',112)
        for a in angles(20):
            q=P(x,r,a)
            u=across(a)
            if j==0:
                g.hose([q,P(4.042,.514,a+.013),P(4.023,.512,a+.008),P(4.02,.498,a)],.0059,'Oil line',9,5)
            if j==1:
                g.hose([q,P(4.082,.532,a-.013),P(4.044,.523,a-.012),P(4.02,.507,a)],.0054,'Inconel',9,4)
            g.rod(q+u*.011,q-u*.01,.0117,'Titanium',10,edge=.0016)
        for a in angles(10):
            g.box(P(x,r-.017,a),(.027,.043,.016),'Stellite',R(a),.0025)
            g.fastener(P(x,r+.005,a),across(a),.0048,'Steel')
    out.add(g,'Combustor • Twin manifolds and heat sleeves',sec,STATIC,'Lines')
    g=Half()
    for a in [-.96,.21]:
        u=across(a)
        g.rod(P(4.255,.404,a),P(4.255,.547,a),.014,'Ceramic coating',16,.012)
        for t in range(5):
            r=.503+.007*t
            g.rod(P(4.255,r,a),P(4.255,r+.004,a),.018,'Stellite',16,edge=.0008)
        g.rod(P(4.255,.462,a),P(4.255,.497,a),.025,'Steel',8,edge=.0014)
        g.hose([P(4.255,.545,a),P(4.222,.592,a),P(4.03,.638,a-.03),
                P(3.71,.587,a-.129),P(3.53,.578,a-.185)],.0087,'Wire braid',11,5)
    out.add(g,'Combustor • Ceramic fittings and braided conduits',sec,STATIC,'Lines')


def front(out):
    sec='01   Fan and inlet'
    # Keep the actual fan and spinner used on the four installations.
    for n,g in fan_parts():
        if n.startswith('08'):continue
        me=out.add(g,n[4:],sec,LP,'Fan',False,24 if n.startswith('06') else 0,'full')
        import bmesh
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(0,0,0),
                              plane_no=(0,1,0),dist=.000001,clear_inner=True)
        chunk=me.copy()
        chunk.name='970 • Section '+n[4:]
        bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000004)
        bmesh.ops.dissolve_degenerate(bm,edges=bm.edges[:],dist=.000001)
        bm.to_mesh(chunk);bm.free();chunk.update()
        out.parts.append(Piece('Section • '+n[4:],sec,chunk,LP,'Fan',False,0,'slice'))
    g=Half()
    g.lathe([(1.417,.102),(1.426,.154),(1.469,.177),(1.51,.192),
       (1.54,.337),(1.501,.358),(1.43,.373),(1.384,.386),
       (1.395,.398),(1.735,.428),(1.87,.39),(1.868,.351),
       (1.807,.335),(1.722,.327),(1.682,.167),(1.738,.102),
       (1.726,.076),(1.43,.076)],'Steel blue',CUT,96)
    for a in angles(24):
        g.fastener(P(1.405,.382,a),-X,.012,'Chrome')
        g.fastener(P(1.866,.366,a),X,.009,'Steel')
    g.drum(1.273,1.44,.238,.253,'Titanium',.006)
    g.lathe([(.679,.008),(.731,.014),(1.056,.139),(1.203,.258),(1.248,.327),
            (1.302,.342),(1.297,.325),(1.248,.265),(1.145,.187),(.738,.005)],'Bearing cavity')
    out.add(g,'Fan • Load disc and spinner support',sec,LP,'Disc')
    g=Half()
    g.lathe([(1.248,1.486),(1.271,1.514),(1.33,1.554),(1.47,1.559),
        (2.062,1.573),(2.47,1.569),(2.865,1.556),(2.899,1.539),
        (2.895,1.509),(2.431,1.518),(2.044,1.521),(1.904,1.503),
        (1.731,1.485),(1.421,1.483)],'Front cone',CUT,120)
    g.lathe([(1.308,1.52),(1.308,1.548),(1.356,1.588),(1.412,1.59),
        (1.422,1.555),(1.386,1.532)],'Titanium',FACE,120)
    for x,r,width,height in [(1.327,1.54,.021,.058),(1.53,1.553,.018,.022),(1.944,1.565,.021,.021),
                             (2.329,1.563,.02,.031),(2.64,1.56,.017,.024),(2.872,1.54,.034,.064)]:
        g.collar(x,r,width,height,'Steel',108 if x in (1.327,2.872) else 0,-1 if x<2 else 1)
    g.lathe([(1.454,1.563),(1.455,1.572),(1.91,1.585),(1.91,1.566)],'Carbon','Graphite',120)
    for a in angles(88):
        for x,r,w in [(1.431,1.559,.45),(2.09,1.574,.203)]:
            v=P(x,r,a)
            g.hose([v,v+w*X+across(a)*.009],.0025,'Titanium',6,0)
    out.add(g,'Fan • Doubler rings and containment wraps',sec,STATIC,'Case')
    # The bypass splitter encloses the three vane controls. Its internal
    # chamfer clears the pivot levers and the actuator near the front.
    # Split an inspection sector, including the OGV airfoils above it.
    edge0,edge1=.057,1.176
    outer=[(2.019,.65),(2.02,.669),(2.039,.685),(2.098,.721),
        (2.213,.768),(2.266,.773),(2.483,.773),(2.731,.779),
        (2.994,.786),(3.029,.772)]
    profile=outer+[(2.932,.754),(2.668,.742),(2.287,.753),(2.208,.756),
        (2.162,.729),(2.109,.698),(2.064,.661),(2.036,.644)]
    g,cover=Half(),Half()
    g.lathe(profile,'Titanium',CUT,60,(CUT_A,edge0))
    g.lathe(profile,'Titanium',CUT,16,(edge1,CUT_B))
    cover.lathe(profile,'Titanium',CUT,46,(edge0,edge1))
    out.add(g,'Flow splitter • Annular bypass lip',sec,STATIC,'Case')
    out.add(cover,'Inspection • Bypass splitter sector',sec,STATIC,'Case')
    def edge(x):
        return float(np.interp(x,*zip(*outer[1:])))
    for count,x,r1,delta,angle,mat in [(46,2.259,1.522,.264,-.92,'Guide'),(12,2.663,1.523,.397,.14,'Front cone')]:
        case,sector=Half(),Half()
        removable=0
        for a in angles(count):
            inside=edge0<=a<=edge1
            g=sector if inside else case
            if inside:removable+=1
            blade(g,x,lambda t:edge(x+delta*t)-.003,r1,delta,a,tau/count,angle,False,mat,.109,11,15,'Wear')
            for d,wide in ((edge(x)+.005,.062),(r1-.012,.048)):
                g.box(P(x,d,a),(delta*.883,.022,wide),mat,R(a),.006)
        label='Outlet guide vanes' if count==46 else 'Fan frame struts'
        out.add(case,'Bypass • '+label,sec,STATIC,'Vanes',count=count-removable*2)
        out.add(sector,'Inspection • '+label,sec,STATIC,'Vanes',count=removable*2)

def drive_box(out):
    sec='03   Transmission and supports'
    g=Half()
    for x,r,width,k in [(3.302,.265,.071,'Bronze'),(3.333,.296,.037,'Steel blue'),(3.364,.277,.017,'Titanium')]:
        g.drum(x-width/2,x+width/2,r-.042,r,k,.0028,n=72)
        for a in angles(72):
            t=P(x,r,a)
            g.box(t,(width*.695,.009,.0129),'Clocking band',R(a)@Matrix.Rotation(.205,3,'Y'),.0017)
    out.add(g,'HP • Accessory take-off gear',sec,HP,'Shaft')
    g=Half()
    # Vertical and angled transfer casings on the underside.
    g.box(V((3.302,0,-.394)),(.131,.126,.247),'Steel blue',edge=.014)
    for i,r in enumerate([.541,.599,.655]):
        g.rod(V((3.303,0,-r+.068)),V((3.303,0,-r)),.07,'Casting',24,edge=.005)
        g.rod(V((3.303,0,-r+.012)),V((3.303,0,-r)),.083,'Silver',24,edge=.003)
    a=V((3.301,0,-.671));b=V((2.827,0,-1.676))
    direction=(b-a).normalized()
    g.rod(a,b,.055,'Steel',32)
    for k0,k1,r,k in [(0,.17,.082,'Front cone'),(.07,.105,.093,'Silver'),(.17,.61,.065,'Casing'),(.58,.613,.075,'Silver'),(.62,.85,.063,'Casing'),(.86,.99,.086,'Titanium')]:
        g.rod(a.lerp(b,k0),a.lerp(b,k1),r,k,32,edge=.0022)
    for w in (-1,1):
        g.hose([a+Y*(w*.064),a.lerp(b,.39)+Y*(w*.076),
               a.lerp(b,.67)+Y*(w*.068),b+Y*(w*.088)],.0073,'Oil line',10,3)
    out.add(g,'Accessory drive • Transfer shaft and feet',sec,STATIC,'Gearbox',False)
    import accessories as a
    a.materials()
    tmp=bpy.data.collections.new('970 • Build')
    for name,kind,gen in [('Lower accessory drive','Gearbox',a.gearbox),('Starter, generators and pumps','Gearbox',a.units)]:
        ob=gen().finish('970 • '+name,tmp)
        me=ob.data
        out.parts.append(Piece(name,sec,me,STATIC,kind,False))
        bpy.data.objects.remove(ob,do_unlink=True)
    bpy.data.collections.remove(tmp)

def lines(out):
    g=Half()
    sec='10   Core dress'
    # Braided and insulated pipes on the upper surface of the cases.
    for i,(a,k,r) in enumerate([(1.411,'Fire sleeve',.0081),(1.33,'Steel',.0074),(.827,'Oil line',.0097),
            (.787,'Wire braid',.0061),(.38,'Black ceramic',.0092),(.264,'Steel',.006),
            (-.507,'Wire braid',.0066),(-1.016,'Oil line',.0091),(-1.082,'Inconel',.0071)]):
        p=[(3.172,.51),(3.249,.577),(3.452,.557),(3.554,.523),(3.877,.507),
           (4.209,.583),(4.582,.533),(4.838,.595),(5.138,.704)]
        bend=sin(i*2.7+.13)*.062
        v=[P(x,r0+.004*(i%3),a+bend*j*.35) for j,(x,r0) in enumerate(p)]
        g.hose(v,r,k,10,5)
        for j in (0,1,3,5,7,8):
            axis=(v[min(len(v)-1,j+1)]-v[max(0,j-1)]).normalized()
            g.rod(v[j]-axis*.007,v[j]+axis*.007,r*1.35,'Silver',10,edge=.0012)
            if j in (0,8):
                g.rod(v[j],v[j]-across(a)*.058,r*.91,'Steel',9)
            else:
                g.box(v[j]-across(a)*.018,(.021,.014,.025),'Steel',R(a),.0014)
    for a in [.615,1.157,-.334,-.83]:
        g.hose([P(5.276,.643,a),P(5.269,.699,a-.147),P(5.56,.789,a-.19),P(5.819,.843,a-.272)],.0067,'Wire braid')
        p=P(5.283,.688,a-.12)
        g.rod(p-.026*X,p+.039*X,.018,'Stellite',16,edge=.003)
    out.add(g,'Core • Flexible looms, fittings and fire sleeves',sec,STATIC,'Lines')

def build():
    out=Set()
    front(out)
    print('Trent • Fan and inlet',flush=True)
    shafts(out);variable(out)
    for m in mods:
        for i in range(m.N):stage(m,i,out)
        barrel(m,out)
        print('Trent •',m.title,m.N,'stages',flush=True)
    burner(out);lines(out);drive_box(out)
    names=[p.name for p in out.parts]
    assert len(set(names))==len(names)
    assert sum(p.layer=='Blades' for p in out.parts)==21
    return out.parts
