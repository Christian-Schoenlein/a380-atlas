"""Optional Lufthansa service display, fitted to the fully deployed cabin tables.
Local authoring units are mm. +x points to the diner's right, +y forward.
No drivers, scene selection, world, rendering or lighting changes here.
"""
from pathlib import Path
from math import sin,cos,pi,sqrt,exp
from random import Random
import bpy
from mathutils import Vector,Matrix
from seats import Parts,linear,rounded,line

ASSETS=Path(__file__).resolve().parents[1]/'assets/onboard'
CAMERAS={
    'Economy':((28.797,-2.820,6.295),(28.546,-2.883,5.910),36),
    'Premium':((12.132,-2.057,6.398),(11.795,-2.113,5.973),37),
    'First':((13.972,-1.950,9.300),(13.481,-2.064,8.739),35),
}

def material(name,col,rough=.39,metal=0,grain=0,dark=None,image=None,glass=0):
    m=bpy.data.materials.new('Dining | '+name)
    m.diffuse_color=linear(col)
    m.use_nodes=True
    nd=m.node_tree.nodes
    link=m.node_tree.links.new
    def add(typ,x,y):
        n=nd.new('ShaderNode'+typ)
        n.location=x,y
        return n
    p=nd.get('Principled BSDF')
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Base Color'].default_value=m.diffuse_color
    if image:
        a=add('TexImage',-530,350)
        a.image=bpy.data.images.load(str(ASSETS/(image+'.png')),check_existing=False)
        a.image.pack()
        a.image.filepath='//assets/onboard/'+image+'.png'
        link(a.outputs['Color'],p.inputs['Base Color'])
    if grain:
        coord=add('TexCoord',-1260,0)
        noise=add('TexNoise',-970,0)
        noise.inputs['Scale'].default_value=grain
        noise.inputs['Detail'].default_value=4.
        noise.inputs['Roughness'].default_value=.68
        link(coord.outputs['Object'],noise.inputs['Vector'])
        bump=add('Bump',-336,-110)
        bump.inputs['Strength'].default_value=.39 if dark else .18
        bump.inputs['Distance'].default_value=.0008 if dark else .00025
        link(noise.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs[0],p.inputs['Normal'])
        if dark:
            color=add('ValToRGB',-548,316)
            for e,h,v in zip(color.color_ramp.elements,[dark,col],[.285,.693]):
                e.color=linear(h);e.position=v
            link(noise.outputs['Fac'],color.inputs[0])
            link(color.outputs[0],p.inputs['Base Color'])
    if glass:
        p.inputs['Transmission Weight'].default_value=1
        p.inputs['IOR'].default_value=glass
        # The path tracer receives a transparent shadow for thin crystal.
        p.location=(-330,230)
        shadow=add('LightPath',-630,580)
        clear=add('BsdfTransparent',-305,514)
        mix=add('MixShader',10,410)
        link(shadow.outputs['Is Shadow Ray'],mix.inputs[0])
        link(p.outputs[0],mix.inputs[1]);link(clear.outputs[0],mix.inputs[2])
        link(mix.outputs[0],nd.get('Material Output').inputs[0])
    return m

def palette():
    specs={
        'china':('Glazed bone china','f8f6f1',.19),'linen':('Damask','fcf9f2',.86,0,1800),
        'hem':('Bound selvedge','dbdad5',.67),'grey':('Slate napkin','78818d',.82,0,1400),
        'silver':('Polished stainless','f1efeb',.174,.97),'nickel':('Brushed nickel','c1c4cb',.26,.86),
        'pearl':('Mother of pearl','fffbf2',.17,.09,320,'d6cdbe'),
        'foil':('Spun aluminium','e0dfe0',.29,.89,1810),
        'navy':('Ink','09214b'),'red':('Cap','c8142a'),'gold':('Marigold','ffbd12'),
        'tray':('Pearl melamine','dededa',.34),'biscuit':('Table edge','c0aba0',.28),
        'glass':('Crystal','fbfdff',.047,0,0,None,None,1.47),
        'wine':('Brut','ffe29b',.064,0,0,None,None,1.338),
        'water':('Mineral water','d9f3fb',.096,0,0,None,None,1.333),
        'pet':('PET','f2faff',.137,0,0,None,None,1.45),
        'coffee':('Arabica','361703',.18),'crema':('Crema','c18245',.33,0,510,'6d3716'),
        'crust':('Oven crust','f0bc72',.57,0,113,'97441a'),
        'crumb':('Bread crumb','ffe3ae',.65,0,595,'ca803b'),
        'seed':('Sesame','f1d599',.53),'cocoa':('Fudge','603728',.45,0,376,'2b1511'),
        'frosting':('Ganache','47221b',.27,0,163,'271512'),
        'cream':('Crème fraîche','fff9e2',.36,0,580),'butter':('Butter','ffe594',.34),
        'oil':('Olive oil','d4aa27',.13),'lemon':('Lime','64732d',.39,0,1140),
        'egg':('Chopped egg','ffda54',.49,0,290,'eea62e'),
        'pearl1':('Caviar • amber','594120',.21),'pearl2':('Caviar • umber','362d1a',.19),
        'pearl3':('Caviar • black','1c1b15',.17),'onion':('Sweet onion','eceace',.31),
        'heart':('Romaine hearts','deea73',.37,0,216,'98bb3b'),
        'leaf':('Green leaf','a7ca4a',.38,0,176,'42761a'),
        'ruby':('Radicchio','a02542',.37,0,160,'53132a'),'vein':('Midrib','dcdfa1',.42),
        'tomato':('Cherry tomato','f1331b',.23,0,212,'a80e09'),
        'berry':('Strawberry flesh','ffb89a',.36,0,135,'ec4f41'),
        'fruit':('White grapes','bfdb61',.27),'plum':('Black grapes','584460',.31,0,171,'1f1426'),
        'broccoli':('Broccoli','86a639',.43,0,960,'245c1c'),
        'stem':('Stalks','9ab44c',.41),'carrot':('Carrot','ff8918',.36,0,302,'dd4906'),
        'mash':('Duchess potato','ffe5a7',.51,0,270,'dfa546'),
        'corn':('Polenta','ffdc78',.61,0,293,'a55612'),
        'sauce':('Roast gravy','8d411b',.24,0,176,'401603'),
        'beef':('Braised beef','804526',.35,0,266,'2d1108'),
        'squash':('Pumpkin sauce','ed9e34',.32,0,122,'ab5316'),
    }
    specs['juice']=('Orange juice','ffa50e',.32,0,480,'d85b06')
    specs['ginger']=('Apple spritzer','eba53f',.09,0,0,None,None,1.339)
    mats={k:material(*spec) for k,spec in specs.items()}
    for key in ('band','bottle','butter','herbs','seasoning','liner','snack'):
        mats['ink'+key]=material(key.title()+' • print','eeeeee',.23 if key=='snack' else .43,image=key)
    return mats

class Form(Parts):
    """Reusable dish profiles with split rims and an independent printed face."""
    def emit(self,mats,parent,matrix,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in self.v],[],self.f)
        for k in self.mats:mesh.materials.append(mats[k])
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',[True]*len(self.mi))
        if self.uv:
            lay=mesh.uv_layers.new(name='Printing')
            lay.data.foreach_set('uv',[x for f in self.f for i in f for x in self.uv.get(i,(0,0))])
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        parent.objects.link(obj)
        obj.matrix_world=matrix
        return obj

    def loft(self,m,rings):
        prev=None
        for ring in rings:
            ids=[self.point(p) for p in ring]
            if prev is None:self.face(ids[::-1],m)
            else:self.bridge(prev,ids,m)
            prev=ids
        self.face(prev,m)

    def lathe(self,m,x,y,z,profile,n=40,aspect=1,warp=None):
        def ring(r,h):
            for i in range(n):
                a=i*2*pi/n
                p=x+r*cos(a),y+aspect*r*sin(a),z+h
                yield warp(*p,a) if warp else p
        self.loft(m,[ring(r,h) for r,h in profile])

    def ball(self,m,x,y,z,a,b,c,n=12,t=6,angle=0,rough=0):
        def ring(h):
            for i in range(n):
                u=2*pi*i/n
                r=cos(h)*(1+rough*(sin(4*u+2*h+x)+.5*sin(7*h+y+3*u)))
                dx=a*r*cos(u);dy=b*r*sin(u)
                yield x+dx*cos(angle)-dy*sin(angle),y+dx*sin(angle)+dy*cos(angle),z+c*sin(h)
        self.loft(m,[ring(h) for h in line(-1.5,1.5,t)])

    def print(self,m,x,y,z,w,h):
        self.surface('ink'+m,lambda u,v:(x+w*(u-.5),y+h*(v-.5),z))

    def rect(self,m,x,y,z,w,h,r,profile,n=6,crimp=0):
        def ring(d,t):
            for i,(a,b) in enumerate(rounded(w-2*d,h-2*d,max(.8,r-d),n)):
                f=1+crimp*sin(i*2.7)*sin(pi*t/32)
                yield x+a*f,y+b*f,z+t
        self.loft(m,[ring(d,t) for d,t in profile])

    def dish(self,x,y,z,w,h,r,t,metal=False):
        if metal:
            self.rect('foil',x,y,z,w,h,r,[(14,0),(11,0),(9,2),(4,t-3),(2,t-1),(0,t-1),(0,t),(2,t+.4),(5,t),(5,t-2),(10,3),(12,1)],22,.009)
        else:
            self.rect('china',x,y,z,w,h,r,[(15,0),(12,0),(11,1),(8,2),(6,5),(2,t*.58),(0,t-1),(1,t),(2.5,t),(3.3,t-1),(6,t*.45),(10,7),(14,4),(16,4)],9)

    def plate(self,x,y,z,r,aspect=1):
        self.lathe('china',x,y,z,[(r*a,h*r/87) for a,h in [(.33,0),(.38,0),(.39,1),(.41,2),(.56,2),(.63,4),(.77,7),(.96,9),(.99,10),(1,11),(.992,12),(.965,12.4),(.84,12),(.7,11),(.65,10),(.62,7),(.58,6),(.54,6)]],72,aspect)

    def bowl(self,x,y,z,r,h):
        self.lathe('china',x,y,z,[(r*.48,0),(r*.56,0),(r*.6,1),(r*.77,h*.2),(r*.93,h*.6),(r,h-1),(r-1,h),(r-2,h),(r-3,h-1),(r*.77,h*.41),(r*.64,5),(r*.57,3.8)],44)

    def ring(self,m,x,y,z,r,d,n=36):
        self.tube(m,[(x+r*cos(a),y+r*sin(a),z) for a in line(0,2*pi,n)[:-1]],d,7,True)

def place_setting(g,x,y,z,mode):
    """Side seam and visible layered end of a rolled napkin."""
    premium=mode=='Premium'
    r=15 if premium else 19
    length=213 if premium else 176
    def point(a,t,d):
        v=d*sin(a);h=z+r+d*cos(a)*.95
        return (x+t,y+v,h) if premium else (x+v,y+t,h)
    color='grey' if premium else 'linen'
    g.tube(color,[point(0,t,0) for t in [-length/2+1,-length/2+3,0,length/2-2,length/2]],[r-2,r-1,r-1,r-1,r-2],32)
    for s in (-1,1):
        g.tube(color,[point(a,s*length*.5,2+(r-3)*a/(pi*5)) for a in line(0,5*pi,65)],1.35,7)
    for a in (-1.11,-1.23):
        g.tube('hem',[point(a,t,r) for t in line(-length/2+1,length/2-1,12)],.42,5)
    if premium:
        g.surface('inkband',lambda u,v:point((v-.5)*2*pi,(u-.5)*42,r+.8),3,64)
    else:
        g.tube('silver',[point(0,t,0) for t in (-18,-17,-15,15,17,18)],[r,r+1.3,r+1.5,r+1.5,r+1.3,r],40)
        for t in [-14,14]:
            g.tube('nickel',[point(a,t,r+1.68) for a in line(0,2*pi,48)[:-1]],.47,6,True)

def utensils(g,x,y,z,kind,turn=0,scale=1):
    """Tapered handle, shaped shoulder and individually curved tines."""
    def frame(a,b,c):
        return x+scale*(a*cos(turn)-b*sin(turn)),y+scale*(b*cos(turn)+a*sin(turn)),z+scale*c
    m='pearl' if kind=='spoon' else 'silver'
    def section(v,w,h,d):
        return [frame(w*cos(a),v,h-d*sin(a)) for a in line(0,2*pi,14)[:-1]]
    profile=[(-84,2,2.4,1),(-83,5,2.5,2),(-80,7.4,2.6,2.5),(-74,7.8,2.45,2.4),(-56,7.3,2.4,2.4),(-32,6,2.5,2.3),(0,4.7,3.8,2.2),(24,4,6,2),(34,4,6.7,1.9)]
    if kind=='knife':
        profile.extend([(37,6,6,1.9),(41,7.3,5.6,1.7),(68,7.1,4,1.2),(78,6.1,3.2,.91),(84,4.7,2.8,.72),(88,1.2,2.4,.51)])
    elif kind=='fork':
        profile.extend([(40,6.7,6,1.5),(46,10.3,4,1.3),(54,11,2,1.1),(58,11,1.3,1)])
        for k in (-1.5,-.5,.5,1.5):
            g.tube(m,[frame(k*w,t,h) for t,w,h in [(54,5.9,1.95),(60,5.75,1.5),(71,5.6,3),(81,5.4,5),(85,5.25,6.5)]],[1.75,1.57,1.38,.9,.42],8)
    else:
        def cup(r,h):
            for a in line(0,2*pi,40)[:-1]:
                yield frame(14*r*cos(a)*(1+.13*sin(a)),59+25*r*sin(a),1.25+h+6*r*r)
        g.loft(m,[cup(r,h) for r,h in [(.21,0),(.46,0),(.7,0),(.88,0),(1,.1),(1.01,.71),(.97,1.22),(.89,1.28),(.67,1.28),(.44,1.28),(.22,1.28)]])
    g.loft(m,[section(*p) for p in profile])
    # Small stamped medallion.
    g.tube('nickel',[frame(4*cos(a),-73+4*sin(a),4.8-.31*cos(a)**2) for a in line(0,2*pi,18)[:-1]],.31,5,True)

def bread(g,x,y,z,seeded,rng):
    if seeded:
        def form(a,b):
            return x+.90*a-.436*b,y+.436*a+.90*b
        def loop(t):
            r=pow(max(.00001,1-abs(t)**1.68),.7)
            return [(*form(51*t,31*r*cos(u)),z+13-r*(18*sin(u)-5)) for u in line(0,2*pi,30)[:-1]]
        # Rings advance along x, y crossed into z.
        g.loft('crust',[loop(t)[::-1] for t in line(-.999,.999,24)])
        for _ in range(100):
            t=rng.uniform(-.84,.84);u=rng.uniform(-1.09,1.09)
            r=(1-abs(t)**1.68)**.7
            g.ball('coffee' if rng.random()<.05 else 'seed',*form(t*51,31*r*sin(u)),z+13+r*(18*cos(u)+5),1.9,.97,.66,6,3,rng.uniform(0,pi))
    else:
        def carve(X,Y,H,a):
            radius=sqrt((X-x)**2+(Y-y)**2)
            return X,Y,H-max(0,sin(5*a+.11*radius))**13*2.7*max(0,(H-z)/42)
        g.lathe('crust',x,y,z,[(16,0),(24,2),(30,9),(33,15),(34,20),(32,26),(28,32),(22,37),(14,40),(7,41),(2,42)],80,warp=carve)
        for j in range(5):
            g.tube('crumb',[carve(x+r*cos(a),y+r*sin(a),z+h,a) for r,h in [(30,29),(27,34),(22,38),(14,41),(7,42)] for a in [(pi*.5+2*pi*j-.11*r)/5]],[.44,1.26,1.34,.83,.3],7)

def greens(g,x,y,z,rng):
    """Curled leaves with a pale rib under the cherry tomatoes."""
    for j in range(25):
        a=j*2.399
        r=21*sqrt(j/24)
        h=28-9*j/24+rng.uniform(-5,5)
        b=a+rng.uniform(-1.3,1.3)
        def leaf(u,v):
            q=u*2-1
            X=11*q*(.34+.71*sin(2.35*v))*(1+.11*sin(v*19+b))
            Y=16*(v-.5)
            H=h+17*(v-.5)+q*q*(5+sin(v*21+a)*1.8)+v*sin(b+q*7)*1.6
            return x+r*cos(a)+X*cos(b)+Y*sin(b),y+r*sin(a)+X*sin(b)-Y*cos(b),z+H
        g.surface(rng.choice(['leaf','leaf','heart','heart','ruby']),leaf,7,9)
        g.tube('vein',[leaf(.5,v) for v in line(0,.84,6)],[1.5,1.45,1.25,1,.74,.46,.18],5)
    for X,Y,H in [(10,-10,31),(-12,10,34)]:
        g.ball('tomato',x+X,y+Y,z+H,9,10,9,18,8)
        for a in line(0,2*pi,5)[:-1]:
            g.tube('broccoli',[(x+X,y+Y,z+H+9.4),(x+X+5*cos(a),y+Y+5*sin(a),z+H+8)],[1.32,.19],4)

def floret(g,x,y,z,cauli,rng):
    body='cream' if cauli else 'stem';tip='cream' if cauli else 'broccoli'
    g.tube(body,[(x-11,y,z-8),(x-3,y,z),(x+1,y,z+1)],[3.3,4.4,5],9)
    for i in range(10):
        a=2.4*i;r=sqrt(i)*3.54
        X=x+r*cos(a);Y=y+r*sin(a);Z=z+9-r*.57
        g.tube(body,[(x-5,y,z-3),(X,Y,Z)],[2.5,3.6],7)
        g.ball(tip,X,Y,Z,5,5.4,4.4,13,6,rough=.11)
        for j in range(5 if cauli else 6):
            b=j*2.4;d=1.8*sqrt(j)
            g.ball(tip if cauli else rng.choice([tip,tip,'leaf']),X+d*cos(b),Y+d*sin(b),Z+4.3-.42*d,1.7,1.4,1.5,6,3)

def cream(g,x,y,z,r,m):
    points=[];width=[]
    for t in line(0,1,87):
        a=t*5.36*pi
        d=r*(1-t)*.75
        points.append((x+d*cos(a),y+d*sin(a),z+r*(.29+1.15*t**1.21)))
        width.append(r*(.32-.28*t**6))
    g.tube(m,points,width,11)

def sweet(g,x,y,z,rng):
    # A triangular slice with distinct fudge and ganache layers.
    for m,h,t in [('cocoa',0,23),('frosting',22.7,2.5)]:
        g.loft(m,[[(x+X*s,y+Y*s,z+h+H) for X,Y in [(-23,-24),(24,-24),(24,24)]] for H,s in [(0,.975),(.85,1),(t-.65,1),(t,.983)]])
    for i in range(48):
        X,Y=sorted((rng.uniform(-20,21),rng.uniform(-20,21)))
        g.ball(rng.choice(['cocoa','frosting']),x+Y,y+X,z+25,rng.uniform(1,3),1.55,1.28,7,3,rough=.12)
    cream(g,x-15,y+11,z,14,'cream')
    X=x-12;Y=y+13;Z=z+17
    g.ball('tomato',X,Y,Z,10,17,6.3,24,10,-.27,.039)
    g.ball('berry',X,Y,Z+3.1,9.3,15.2,4,24,9,-.27,.024)
    g.ball('cream',X+.4,Y+2,Z+6.6,2.7,9,.9,12,5,-.27)
    for j in range(6):
        a=j*1.12
        g.ball('broccoli',X+4+5*cos(a),Y+13+4*sin(a),Z+3,7,2,.61,9,4,a)

def mineral(g,x,y,z):
    g.lathe('pet',x,y,z,[(11,2),(18,0),(21,0),(23,3),(23.6,6),(23.6,88),(23,92),(21,96),(17,100),(12,104),(11,109),(11,112),(10,112),(10,106),(11,103),(16,99),(20,95),(22.5,91),(22.7,7),(21,3),(12,3)])
    g.lathe('water',x,y,z,[(15,4),(20,4),(22.5,7),(22.5,89),(21,93),(18,97),(17,97.3)])
    for h in (6,10,14,76,80,84):
        g.ring('pet',x,y,z+h,23.5,.87)
    g.surface('inkbottle',lambda u,v:(x+24*cos(2*pi*u),y+24*sin(2*pi*u),z+18+55*v),64,2)
    g.lathe('red',x,y,z,[(10,108),(12.3,108),(12.3,110),(11.3,110),(11.3,111),(12.4,111),(12.4,123),(11,124),(9,124)])
    for a in line(0,2*pi,48)[:-1]:
        X=x+12.4*cos(a);Y=y+12.4*sin(a)
        g.tube('red',[(X,Y,z+112),(X,Y,z+122)],.41,4)

def coffee(g,x,y,z):
    g.lathe('china',x,y,z,[(21,0),(23,0),(24,1),(24,4),(27,5),(29,9),(31,25),(35,60),(36,67),(35,68),(33,68),(32.5,67),(28,26),(25,12),(21,8)],52)
    g.tube('china',[(x-d,y,z+h) for d,h in [(32,55),(45,55),(51,53),(54,50),(55,44),(54,35),(50,27),(44,21),(37,17),(29,16)]],[6,5.5,5,5,4.7,4.7,4.7,4.7,5,6],12)
    g.lathe('coffee',x,y,z,[(22,10),(25,12),(30.75,52),(30.7,52.8),(29,52.4)],48)
    g.ring('crema',x,y,z+52.8,29.7,.79)
    for i in range(32):
        a=.3+.021*i
        g.ball('crema',x+(29-.05*i)*cos(a),y+(29-.05*i)*sin(a),z+52.5,.85,.86,.54,6,3)

def tray(g,premium):
    w,h=(355,260) if premium else (300,211)
    for side in (-1,1):
        g.box('tray',(side*(w*.5-40),0,1.58),(6,154,3.1),2,.77)
    g.rect('tray',0,0,3,w,h,16,[(14,0),(10,0),(7,1),(5,5),(2,12),(0,14),(0,16),(2,16.2),(3,15),(7,7),(10,4),(12,3.5)])
    if premium:g.print('liner',0,0,6.65,w-25,h-24)
    else:g.box('gold',(96,87,6.8),(68,11,.38),5,.14)

def economy(put,rng):
    g=Form();tray(g,False)
    g.box('linen',(46,13,8),(169,37,2.52),2.6,.73)
    g.box('linen',(87,26,10),(81,16,1.3),1,.41)
    g.print('seasoning',87,26,10.7,80,15)
    utensils(g,45,5,9.3,'knife',pi*.5,.92)
    utensils(g,45,13,14,'fork',pi*.5+.054,.92)
    put(g,'71A • Melamine, folded paper and flatware')
    g=Form();mineral(g,95,64,6.8)
    put(g,'71A • Still water')
    g=Form()
    g.dish(-98,56,6.8,76,74,25,29)
    greens(g,-98,56,11,rng)
    g.bowl(-9,57,6.8,37,31)
    for i in range(14):
        a=i*2.39;r=21*sqrt((i%7)/6)
        g.ball(rng.choice(['fruit','fruit','plum']),-9+r*cos(a),57+r*sin(a),23+16*(i//7)+rng.uniform(-1,1),10,10.6,9.7,14,7,a)
    g.ball('tomato',-18,44,47,10,13,8.5,15,7,.27)
    for i in range(5):g.ball('leaf',-18+3*cos(i*1.25),54+3*sin(i*1.25),51,5,1.65,.76,8,4,i*1.25)
    bread(g,-98,-15,6.8,False,rng)
    g.box('china',(-114,-73,15.2),(43,38,16.8),6,1)
    g.box('tray',(-114,-73,23.6),(47,41,1.1),6,.43)
    g.print('herbs',-114,-73,24.25,44,37)
    g.box('gold',(-69,-72,13.7),(34,25,14),3,1.4)
    g.print('butter',-69,-72,20.78,32,22.6)
    put(g,'71A • Roll, salad and fresh fruit')
    g=Form()
    g.dish(44,-53,6.8,178,88,16,32,True)
    g.rect('squash',44,-53,8.1,178,88,16,[(11,0),(7.7,14),(6.7,19.5),(7.5,19),(11,19)])
    for j in range(29):
        x=rng.uniform(-29,114);y=rng.uniform(-79,-27)
        g.box(rng.choice(['carrot','squash','corn']),(x,y,27),(9,10,8),2.5,1.4,n=2,s=1)
    for X,Y,a in [(-11,-55,-.37),(38,-38,1.2),(87,-53,.41)]:
        g.ball('corn',X,Y,33,19,29,14,32,12,a,.066)
        for j in range(14):
            dx=rng.uniform(-11,11);dy=rng.uniform(-15,15)
            g.ball(rng.choice(['crust','corn','crumb']),X+dx*cos(a)-dy*sin(a),Y+dx*sin(a)+dy*cos(a),33+13.8*sqrt(1-(dx/19)**2-(dy/29)**2),2,3,.8,7,3,a)
    floret(g,27,-72,34,False,rng);floret(g,105,-32,29,False,rng)
    put(g,'71A • Polenta and broccoli in crimped foil')

def premium(put,rng):
    g=Form();tray(g,True)
    place_setting(g,-19,101,6.9,'Premium')
    coffee(g,101,44,6.8)
    put(g,'54C • China cup, coffee and napkin')
    g=Form()
    for x in [-119,-26]:g.dish(x,40,6.8,87,86,26,36)
    greens(g,-119,40,16,rng)
    sweet(g,-26,40,11.2,rng)
    bread(g,-104,-60,6.8,True,rng)
    put(g,'54C • Sesame roll, greens and strawberry brownie')
    g=Form()
    g.dish(55,-60,6.8,212,114,27,34)
    g.rect('sauce',47,-60,11.1,180,95,22,[(10,0),(6,9),(6,12),(12,12)])
    g.ball('mash',-1,-60,28,40,43,20,37,14,.32,.068)
    for j in range(37):
        a=j*2.399;r=sqrt(j/36)
        g.ball('mash',-1+33*r*cos(a),-60+33*r*sin(a),27+17*sqrt(1-.76*r*r),rng.uniform(4.5,9),9,5,9,5,a,.11)
    for j in range(23):
        X=rng.uniform(33,79);Y=rng.uniform(-91,-27)
        g.ball('beef',X,Y,rng.uniform(26,39),rng.uniform(9,17),rng.uniform(7,15),rng.uniform(7,12),18,9,j,.14)
    for X,Y,a in [(106,-92,.18),(127,-71,-.48),(110,-34,.84),(98,-61,-.22)]:
        g.ball('stem',X,Y,30,21,9,6.5,14,5,a,.039)
        g.ball('broccoli',X+1,Y+1,34,19,6,4,12,5,a)
    for X,Y in [(88,-85),(134,-49),(131,-92),(102,-43)]:
        g.lathe('carrot',X,Y,28,[(9,0),(12,1),(12.4,9),(11.6,11),(10,11.5)],19,warp=lambda x,y,z,a:(x,y,z+.23*(x-X)+.52*cos(9*a)))
        for d in [5,7.4]:
            g.tube('squash',[(X+d*cos(a),Y+d*sin(a),39.52+.23*d*cos(a)+.52*cos(9*a)) for a in line(0,2*pi,32)[:-1]],.23,4,True)
    for X,Y in [(104,-64),(129,-31),(114,-87)]:floret(g,X,Y,37,True,rng)
    for j in range(49):
        g.ball(rng.choice(['leaf','broccoli']),rng.uniform(3,78),rng.uniform(-71,-47),46+rng.uniform(-1.3,1.8),1.85,.89,.41,6,3,j)
    put(g,'54C • Beef stew, potato and garden vegetables')

def table(g):
    # The upright First console is on the left. A cantilever clears its raised
    # switch panel. The rail post lands on the inner edge of the maple lid.
    g.box('nickel',(-414,140,-80.2),(91,58,24.5),12,3)
    g.lathe('silver',-416,140,-69,[(22,0),(22,18),(20,21),(16,22)],28)
    g.box('nickel',(-321,140,-48),(242,54,24),17,4)
    g.box('biscuit',(-216,140,-35),(72,56,25),11,3)
    g.box('biscuit',(0,0,-13),(602,406,24),17,4)
    g.box('nickel',(0,0,-19),(603,407,4),17,1)
    g.box('tray',(0,0,-4),(598,403,6),17,2)
    # Surface is sampled more finely around the rolled edges and selvages.
    def fold(x,y):
        u=max(0,(abs(x)-291)/65);v=max(0,(abs(y)-196)/53)
        q=(u**2+v**2)**.5
        a=x*(1-.044*u*u)+v*v*sin(x*.05)*2
        b=y*(1-.053*v*v)+u*u*cos(y*.05)*2
        z=.53+.25*sin(x*.07+y*.011)*sin(.05*y)+.13*sin(x*.123-y*.036)
        z+=1.2*exp(-abs(x)*.25)
        z-=q**1.43*(34+2.6*sin(.047*x+.031*y)+2*sin(.11*x+.07*y))
        return a,b,z
    xs=sorted(set(line(-290,290,80)+[s*x for s in [-1,1] for x in line(293,356,12)]))
    ys=sorted(set(line(-195,195,54)+[s*x for s in [-1,1] for x in line(197,249,10)]))
    prev=None
    for y in ys:
        row=[g.point(fold(x,y)) for x in xs]
        if prev:g.bridge(prev,row,'linen',False)
        prev=row
    for side in (-1,1):
        for d,r,m in [(0,.74,'linen'),(7,.25,'hem'),(9,.19,'hem')]:
            g.tube(m,[fold(x,side*(249-d)) for x in xs],r,6)
            g.tube(m,[fold(side*(356-d),y) for y in ys],r,6)

def champagne(g,x,y,z,rng):
    # Foot, drawn stem, bowl and return edge all share a single closed profile.
    g.lathe('glass',x,y,z,[(25,.6),(28,0),(31,0),(32,1),(32,1.8),(30,2.4),(19,3.8),(9,5),(5,7),(3.5,10),(2.8,16),(2.6,64),(3,72),(4,76),(7,79),(16,82),(22,87),(27,96),(30.5,105),(32,117),(32,126),(30.2,140),(26,157),(22,170),(21.2,170.5),(20.8,170),(24.8,157),(29,140),(30.7,126),(30.7,117),(29,105),(25,96),(20,89),(15,86),(8,84),(4,84)],64)
    g.lathe('wine',x,y,z,[(6,84.3),(14.8,86.2),(19.8,89.4),(24.8,96.2),(28.8,105.1),(30.5,117),(30.5,125),(30.25,127.6),(29,127.2),(27,127.15)],64)
    for i in range(59):
        a=i*2.39;r=rng.uniform(3,19);d=rng.uniform(.21,.41)
        g.ball('china',x+r*cos(a),y+r*sin(a),z+rng.uniform(96,126),d,d,d,6,3)

def shakers(g):
    for x,m,n in [(-18,'cream',1),(18,'coffee',4)]:
        g.lathe('nickel',x,166,1,[(12,0),(14,0),(15,1),(15,15),(14,16),(13,17),(13,29),(15,29.5),(15,44),(14,46),(12,47),(6,47),(5,48),(5,54),(4,55)],32)
        g.lathe(m,x,166,1,[(13,16),(14.8,16),(14.8,29),(13,29)],32)
        for j in range(n):
            g.ball('coffee',x+(n>1)*2.1*cos(j*pi/2),166+(n>1)*2.1*sin(j*pi/2),56,.79,.79,.26,7,3)
        for h in [4,14,32,45]:g.ring('silver',x,166,h,15,.39)

def muslin(g,x,y,z):
    g.ball('lemon',x,y,z+15,20,20,16,24,12,rough=.013)
    # Gathered mesh around the cut citrus. The lemon shows through real gaps.
    def thread(a,h):
        r=sqrt(1-h*h)*21.1+.43*sin(14*a+h)
        return x+r*cos(a),y+r*sin(a),z+15+h*16.6
    for a in line(0,2*pi,68)[:-1]:
        g.tube('linen',[thread(a,h) for h in line(-.91,.956,15)],.26,4)
    for h in line(-.81,.94,21):
        g.tube('linen',[thread(a,h) for a in line(0,2*pi,52)[:-1]],.25,4,True)
    g.ring('hem',x,y,z+32,6,1.7)
    for k in range(4):
        def pleat(u,v):
            angle=k*pi/2+u*1.94+v*.5
            r=5+v*(14+5*sin(angle*8))
            return x+r*cos(angle),y+r*sin(angle),z+30+v*(18+5*cos(angle*4)+3*sin(7*angle))
        g.surface('linen',pleat,26,6)

def first(put,rng):
    g=Form();table(g)
    put(g,'1A • Cantilever and folded damask')
    g=Form();shakers(g)
    place_setting(g,233,-57,1,'First')
    utensils(g,121,-60,1,'spoon',0,.88)
    utensils(g,155,-57,1,'knife')
    utensils(g,-118,-59,1,'fork')
    champagne(g,146,114,1,rng)
    put(g,'1A • Champagne, napkin, cruet and flatware')
    g=Form()
    g.plate(-211,-52,1,66,1.15)
    bread(g,-211,-53,7,True,rng)
    g.bowl(-235,95,1,36,19)
    for k in range(5):cream(g,-235+13*cos(1.256*k),95+13*sin(1.256*k),5,10,'butter')
    cream(g,-235,95,7,14,'butter')
    g.bowl(-148,95,1,38,19)
    g.lathe('oil',-148,95,5,[(23,0),(30,6),(32,9),(31,9.3)],44)
    g.bowl(-42,84,1,54,27)
    for j in range(2):
        for k in range(57):
            a=k*2.399;r=16*sqrt((k%29)/28)
            X=-59+35*j+r*cos(a);Y=84+r*sin(a)
            g.ball('cream' if j else 'egg',X,Y,14+7*(k//29)+rng.uniform(-1,4),4.6,4.2,4,7,4,a,.19)
    put(g,'1A • Egg, olive oil, butter and bread')
    g=Form();g.plate(0,-62,1,93)
    muslin(g,-37,-16,11)
    for i in range(74):
        a=i*2.399;r=sqrt((i%33)/32)
        X=25+13*r*cos(a);Y=-54+23*r*sin(a)
        g.box('onion',(X,Y,11+5*(i//33)+rng.uniform(-1.3,1.3)),(6,5.4,5.6),.95,.79,n=1,s=1,
              warp=lambda x,y,z:(X+(x-X)*cos(a)-(y-Y)*sin(a),Y+(x-X)*sin(a)+(y-Y)*cos(a),z+.29*(x-X)))
    g.ball('pearl3',-9,-68,12,24,23,11,26,10,rough=.08)
    for i in range(553):
        a=i*2.39996; r=sqrt(i/553)
        rr=r*(1+.055*sin(a*5)+.063*sin(a*3+1.6))
        X=-9+25*rr*cos(a);Y=-68+24*rr*sin(a)
        h=10.4+12.6*sqrt(1-r*r)+rng.uniform(-1.37,1.37)
        d=rng.uniform(1.36,1.82)
        g.ball(rng.choice(['pearl1','pearl2','pearl2','pearl3','pearl3']),X,Y,h,d,d,d,8,4)
    put(g,'1A • Caviar, onion and gauze-wrapped lime')

def snack(g,premium):
    juice='juice' if premium else 'ginger'
    g.lathe('pet',0,0,0,[(18,.2),(23,0),(25,1),(25,4),(30,55),(33,81),(33.5,83),(33.2,84),(32,84),(32,82),(29.2,55),(24,5),(21,4)],42)
    g.lathe(juice,0,0,0,[(21,4.1),(23.9,5),(29,55),(29.8,61),(29,60.7),(27,60.5)],44)
    for h in [4,7,10,13,16,19,22,25,28,31,34,37,40,43,46,49,82.5]:
        g.ring('pet',0,0,h,25+.1*h,.45 if h<60 else .81,26)
    X=114 if premium else -127
    Y=-85 if premium else 25
    def seam(u,v,top):
        a,b=u*2-1,v*2-1
        weight=(1-a**6)*max(0,1-(b/.884)**8)
        roll=(1+.09*sin(11*a-3*b)+.036*cos(23*a+5*b))
        h=10+(.46*cos(v*pi*76)+1.2*sin(a*8+b*5))*(1-weight)
        h+=weight*(17*roll if top else -9.83)
        return X+a*(46-6*weight)-12*b,Y+b*63+9*a,h
    for top in [True,False]:
        g.surface('inksnack',lambda u,v:seam(u,v,top),24,86,flip=not top)

def welcome(g,rng):
    # A bowl of almonds and the welcome drink, set on the 1D console.
    champagne(g,0,0,.1,rng)
    g.bowl(0,-95,.1,41,33)
    for i in range(37):
        a=2.399*i;r=sqrt((i%13)/13)*29
        x=r*cos(a);y=-95+r*sin(a)
        h=12+9.3*(i//13)+rng.uniform(-1.5,1.5)
        g.ball('crust',x,y,h,10,5.8,5.3,11,6,a*7,.04)
        g.tube('crumb',[(x+t*cos(a*7),y+t*sin(a*7),h+5.33-.032*t*t) for t in line(-7,7,6)],.3,4)

def build(source,parent):
    """Emit the display in its own collection, with no visibility or motion policy."""
    mats=palette()
    result={}
    for key,seat,offset,fn in [
        ('Economy','70A',(.444,-.018,.72192),economy),
        ('Premium','54C',(-.311,.062,.78441),premium),
        ('First','1A',(-.445,.046,.804),first)]:
        result[key]=[]
        matrix=source[seat].matrix_world@Matrix.Translation(offset)@Matrix.Rotation(pi/2,4,'Z')
        def put(g,name):
            result[key].append(g.emit(mats,parent,matrix,name))
        fn(put,Random(388+len(result)))
    for key,seat,offset,label in [
        ('Economy','70B',(.474,.144,.72192),'71B • Apple spritzer and crackers'),
        ('Premium','54A',(-.434,-.1735,.78441),'54A • Orange juice and crackers'),
        ('First','1D',(-.886,.392,.71153),'1D • Welcome drink and almonds')]:
        if seat not in source:continue
        matrix=source[seat].matrix_world@Matrix.Translation(offset)@Matrix.Rotation(pi/2,4,'Z')
        g=Form()
        if key=='First':welcome(g,Random(389))
        else:snack(g,key=='Premium')
        result[key].append(g.emit(mats,parent,matrix,label))
    return result
