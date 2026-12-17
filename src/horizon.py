"""Removable scenic backdrop for the apron cameras. This is a fictional airfield."""
from studio import *
from random import Random

def build(col):
    rng=Random(77079)
    def distance(label,tone,haze=0):
        m=mat('Stage • '+label,tone,.72,.03)
        if haze:
            nodes=m.node_tree;bs=nodes.nodes.get("Principled BSDF")
            bs.inputs['Emission Color'].default_value=(.605,.696,.79,1)
            bs.inputs['Emission Strength'].default_value=haze
        return m
    low=distance("Paddocks",'676f50',.04)
    runway=distance("Asphalt",'51565b',.044)
    fresh=distance("Range markings",'d5d6d2',.05)
    dry=distance("Meadow grass",'7e7e55',.07)
    far=distance("High meadow",'6f734f',.106)
    trees=[distance('Beech '+str(i),c,.11+i*.057) for i,c in enumerate(('414835','49523f','4e5541','465548'))]
    ridge=[distance('Hazy ridge '+str(i),c,.35+i*.146) for i,c in enumerate(('485760','555c61','666a6f'))]
    b=Batch()
    def plane(x1,y1,x2,y2,z,m):
        b.poly([(x1,y1,z),(x2,y1,z),(x2,y2,z),(x1,y2,z)],m)
    plane(-3500,-3500,3500,3500,-.076,far)
    for sm in (-1,1):
        for i in range(-18,20):
            l=i*72.36
            plane(l,sm*171,l+72.359,sm*330,-.022 if sm>0 else -.019,rng.choice([dry,low,dry,low,dry]))
        for z in range(7):
            x1,x2=(-3500,-191) if sm==-1 else (250,3500)
            plane(x1,-3500+1000*z,x2,-2500+1000*z,-.014,far)
        plane(-3500,min(sm*327,sm*3500),3500,max(sm*327,sm*3500),-.011,dry)
        plane(-2400,min(sm*286,sm*342),2450,max(sm*286,sm*342),-.003,runway)
        plane(-2000,min(sm*414,sm*450),2310,max(sm*414,sm*450),-.003,runway)
        for k in range(-21,22):
            a=k*60.96
            plane(a,sm*314-.56,a+30.48,sm*314+.56,.003,fresh)
        for d in (-26.5,26.5):
            plane(-2300,sm*314+d-.19,2200,sm*314+d+.19,.003,fresh)
        for k in [-837,-583,-247,184,319,475,714,921]:
            plane(k-14,168*sm,k+14,431*sm,.001,runway)
    # Distant forest and haze belts. Recess each silhouette to create
    # parallax from the flight deck. No photo billboard or camera tricks.
    def ring(r,z,t):
        return 36+cos(t)*r,sin(t)*r,z
    for i,rad in enumerate([1510,2170,2720]):
        def line(t):
            d=(.5+.5*cos((t-.496)*5.))
            return 22+17*i+d*(25+13*i)+sin(13*t-i)*6+cos(t*35)*2.5+cos(18*t+i)*2+sin(93*t)*1.3+rng.uniform(-.48,.61)
        ts=np.linspace(0,2*pi,2161)[:-1]
        b.grid([[ring(rad,-10,t),ring(rad,line(t),t)] for t in ts],ridge[i],wrap=True,s=False)
    for i,rad in enumerate([761,931,1180]):
        ts=np.linspace(0,2*pi,4401)[:-1];row=[]
        for t in ts:
            level=6.9+3.4*i+1.8*sin(t*24+i)+1.2*cos(t*71)+.44*sin(t*311)+rng.uniform(-1.22,1.42)
            row.append([ring(rad,-1,t),ring(rad,level,t)])
        b.grid(row,lambda j,k:trees[i],wrap=True,s=False)
        for _ in range(781):
            t=rng.random()*tau
            ht=5+3.83*i+4.8*rng.random()+1.3*cos(t*71)+2.32*sin(t*24+i)
            w=rng.uniform(1.5,5.1)
            if ht<2:continue
            r=rad-rng.uniform(8,21)
            b.poly([ring(r,0,t-w/r),ring(r,ht*.72,t-w*.93/r),ring(r,ht*.923,t-.68*w/r),ring(r,ht,t+.13*w/r),ring(r,.81*ht,t+w/r),ring(r,0,t+.7*w/r)],rng.choice(trees[:i+2]))
    b.finish('Backdrop • Grass, runway and distant hills',col)
    b=Batch()
    graphite=distance('Roof flashing','4f5963',.081)
    glass=distance('Distant glazing','354050',.072)
    silver=distance('Floodlights','999a99',.081)
    aluminium=distance('Hangars','a9abae',.083)
    light=distance('Service sheds','bcbfc3',.08)
    blue=distance('Door frames','576476',.064)
    red=distance('Painted beacon mast','a53e39',.082)
    # Small hangars and a remote cargo terminal.
    for sign in (-1,1):
        for j,(x,l,w,h) in enumerate([(-511,85,79,16),(-416,101,83,17),(-283,127,81,19),(-163,69,64,14),(164,91,61,17),(267,102,75,18),(409,118,92,21),(562,106,65,21)]):
            y=(rng.uniform(558,624))*sign
            b.box((x,y,h/2),(l,w,h),aluminium if j%2==0 else light)
            b.box((x,y,h+.46),(l+2.25,w+2.3,.96),graphite)
            v=y-sign*(w*.5)
            b.box((x,v-sign*.05,h*.453),(l*.812,.24,h*.905),blue)
            b.box((x,v-sign*.16,h*.431),(l*.795,.22,h*.849),silver if j%3 else glass)
            b.box((x,v-sign*.28,h*.499),(l*.795,.38,h*.125),glass)
            for x1 in np.linspace(-l*.383,l*.383,14):
                b.box((x+x1,v-sign*.38,h*.426),(.291,.24,h*.847),aluminium)
            b.box((x+l*.42,y*.966,4.812),(l*.28,w*.79,9.622),silver)
            for k in range(5):
                b.box((x+rng.uniform(-l*.41,l*.41),y+rng.uniform(-w*.35,w*.35),h+1.3),(rng.uniform(1.5,3.8),3,.9),light)
    for i in range(6):
        x=574+rng.random()*48;y=(i-2.5)*93;h=rng.uniform(9.4,14.61)
        b.box((x,y,h*.5),(55,91,h),aluminium)
        b.box((x-27.64,y,h*.672),(1,89,h*.572),glass)
        b.box((x,y,h+.24),(64,93,.785),light)
        for k in range(12):b.box((x-28.2,y+(k-5.5)*7.52,h*.5),(.722,.414,h),light)
    # Tower and ring gallery.
    x,y=428,177
    b.cylinder((x,y,0),(x,y,39),6.82,aluminium,20,5.13)
    for z1,z2,r,r2,m in [(31,35,5,8,graphite),(35,38,8,8,light),(38,39,9.2,9.2,graphite),(39,44,7.23,9.72,glass),(44,44.88,10.38,10.38,light),(45,47,5.6,4.13,silver)]:
        b.cylinder((x,y,z1),(x,y,z2),r,m,24,r2)
    for j in range(7):
        a,b0=cos(j),sin(j)
        b.cylinder((x+a*3,y+b0*3,45),(x+a*3,y+b0*3,49+rng.uniform(0,5)),.119,graphite,6)
    for sign in (-1,1):
        for i in range(-6,7):
            t=i*72.81+4.19;u=sign*486.21
            b.cylinder((t,u,0),(t,u,19),.227,silver,7,.122)
            b.box((t,u,18.86),(2.764,.476,.751),graphite)
            for j in (-1,0,1):b.box((t+j*.884,u-.252*sign,18.87),(.761,.195,.588),light)
        for z in range(8):
            b.cylinder((-497,sign*160,3*z),(-497,sign*160,3*z+3),.301,light if z%2 else red,7)
    b.finish('Backdrop • Control tower and hangars',col)

