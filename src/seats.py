"""Lufthansa classic A380-800, D-AIMK, 509 places.
Metres, +X aft. The LOPA is transcribed from LH's 8/78/52/371 drawing.
One linked assembly per place, plus an engraved station number in a small separate mesh.
"""
from pathlib import Path
from math import sin, cos, pi, sqrt, exp, atan2, radians
from mathutils import Vector
from collections import Counter
import bpy

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT/'assets'/'seats'
CLASSES = dict(F='First', C='Business', W='Premium Economy', Y='Economy')
M = {}
TEXTURES = {}


def linear(hexcode):
    def f(x): return x / 12.92 if x < .04045 else ((x + .055) / 1.055) ** 2.4
    return tuple(f(c/255) for c in bytes.fromhex(hexcode)) + (1.,)


def artwork(image):
    if image not in TEXTURES:
        t = bpy.data.images.load(str(ASSETS/(image+'.png')), check_existing=False)
        t.pack()
        t.filepath = '//assets/seats/'+image+'.png'
        TEXTURES[image] = t
    return TEXTURES[image]


def finish(name, col, rough=.42, metal=0, cloth=0, image=None, light=0, grain=False):
    m = bpy.data.materials.new('Cabin | '+name)
    m.diffuse_color = linear(col)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    pbr = nodes.get('Principled BSDF')
    pbr.inputs['Base Color'].default_value = m.diffuse_color
    pbr.inputs['Metallic'].default_value = metal
    pbr.inputs['Roughness'].default_value = rough
    pbr.inputs['Specular IOR Level'].default_value = .33 if not metal else .5
    def add(typ, x, y):
        n = nodes.new('ShaderNode'+typ)
        n.location = (x, y)
        return n
    if image:
        t = add('TexImage', -540, 460)
        t.image = artwork(image)
        t.extension='EXTEND'
        link(t.outputs[0],pbr.inputs['Base Color'])
        if light:
            link(t.outputs[0],pbr.inputs['Emission Color'])
            pbr.inputs['Emission Strength'].default_value = light
    elif light:
        pbr.inputs['Emission Color'].default_value=m.diffuse_color
        pbr.inputs['Emission Strength'].default_value=light
    if cloth or grain:
        coord=add('TexCoord',-1200,0)
        mapping=add('VectorMath',-1000,0)
        mapping.operation='MULTIPLY'
        mapping.inputs[1].default_value=(1,1,1) if not grain else (7,2,70)
        link(coord.outputs['Object'],mapping.inputs[0])
        n=add('TexNoise',-770,0)
        n.inputs['Scale'].default_value=cloth if cloth else 1.9
        n.inputs['Detail'].default_value=2.2
        link(mapping.outputs[0],n.inputs[0])
        height=n.outputs[0]
        if cloth in (565,490,640,615):
            scale=add('VectorMath',-1000,-340)
            scale.operation='SCALE'
            scale.inputs['Scale'].default_value=25
            link(coord.outputs['Object'],scale.inputs[0])
            sample=add('TexImage',-740,-380)
            sample.image=artwork('twill')
            sample.image.colorspace_settings.name='Non-Color'
            sample.projection='BOX'
            sample.projection_blend=.28
            link(scale.outputs[0],sample.inputs[0])
            fibers=add('MixRGB',-480,-105)
            fibers.inputs[0].default_value=.67
            link(n.outputs[0],fibers.inputs[1])
            link(sample.outputs[0],fibers.inputs[2])
            height=fibers.outputs[0]
        if not image:
            ramp=add('ValToRGB',-510,280)
            for i,k in enumerate((.57,1.42) if cloth else (.78,1.18)):
                v=ramp.color_ramp.elements[i]
                v.position=.23+i*.54
                v.color=tuple(min(1,a*k) for a in m.diffuse_color[:3])+(1,)
            link(height,ramp.inputs[0])
            link(ramp.outputs[0],pbr.inputs['Base Color'])
        bump=add('Bump',-300,-230)
        bump.inputs['Strength'].default_value=.28 if cloth else .1
        bump.inputs['Distance'].default_value=.0008 if cloth else .0003
        link(height,bump.inputs['Height'])
        link(bump.outputs[0],pbr.inputs['Normal'])
        if cloth:
            pbr.inputs['Sheen Weight'].default_value=.22
            pbr.inputs['Sheen Roughness'].default_value=.68
    return m


def finishes():
    M.clear()
    TEXTURES.clear()
    M.update(
        navy=finish('Atlantic blue • woven bolster','14254F',.83,0,660),
        Y=finish('Graphite • economy jacquard','606673',.79,0,565),
        W=finish('Basalt • premium jacquard','535862',.76,0,490),
        C=finish('Silver fog • business wool','858492',.75,0,640),
        F=finish('Aubergine • First wool','554349',.8,0,615),
        thread=finish('Pearl thread','c2bfbb',.69),
        stitch=finish('Bonded nylon thread','85878f',.7),
        welt=finish('Piping • charcoal','41414a',.67),
        ochre=finish('Saffron headrest gussets','fbbc16',.52),
        cocoa=finish('Espresso nappa','493636',.38,0,1320),
        linen=finish('Cotton ticking','F9F5EC',.88,0,810),
        pillow=finish('Smoke sateen','858389',.62,0,740),
        black=finish('Carbon elastomer','161823',.4),
        belt=finish('Belt webbing','242637',.69,0,870),
        dark=finish('Anthracite','383C46',.34),
        trim=finish('Light alloy • satin','B3B7BF',.3,.68),
        chrome=finish('Brightwork','d7d5d5',.2,.92),
        pewter=finish('Bead blasted • titanium','7e8086',.32,.62),
        shell=finish('Moonstone • ABS','C9C7C3',.37),
        pearl=finish('Porcelain • laminate','e9e7e1',.32),
        taupe=finish('Warm stone • privacy partition','ac998a',.48),
        wood=finish('Birdseye maple','d4aa7b',.32,grain=True),
        saddle=finish('Cognac leather','9D512F',.43,0,960),
        gold=finish('Champagne alloy','d9b786',.28,.75),
        led=finish('Status LED','79c6f7',.32,light=2),
        water=finish('Mineral water','95b5c5',.18,.18),
        bottle=finish('PET • rolled collar','d3e2e8',.22,.14),
        ruby=finish('Baccara petals','a00621',.61),
        stem=finish('Olive foliage','335032',.51),
        screen=finish('IFE • Alpenlicht','314e70',.24,image='summit',light=.77),
        badge=finish('Place marker','162543',.44,image='seat-code'),
        card=finish('Safety instructions • A380','1c2950',.54,image='safety'),
        warning=finish('Safety decal','343740',.56,image='plaque'),
        keys=finish('Recline controls','1f2027',.3,image='recline')
    )
    for k,c in zip('YWCF',('4c505a','393b42','f9f8f2','faf9f3')):
        M['cloth'+k]=finish(CLASSES[k]+' • antimacassar',c,.8,0,780,'linen-'+k)


def line(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]


def rounded(w,h,r,n=4):
    r=min(w*.4999,h*.4999,r)
    for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for t in line(i*pi/2,(i+1)*pi/2,n):
            yield sx*(w*.5-r)+r*cos(t),sy*(h*.5-r)+r*sin(t)


class Parts:
    def __init__(self):
        self.v=[]; self.f=[]; self.mi=[]; self.uv={}
        self.mats={}
        self.transform=None
        self.sections={}

    def point(self,p,uv=None):
        i=len(self.v)
        self.v.append(self.transform(*p) if self.transform else p)
        if uv is not None:self.uv[i]=uv
        return i

    def face(self,idx,m):
        self.f.append(idx)
        self.mi.append(self.mats.setdefault(m,len(self.mats)))

    def bridge(self,a,b,m,closed=True):
        for i in range(0 if closed else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m)

    def mesh(self,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for k in self.mats:mesh.materials.append(M[k])
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',[True]*len(self.mi))
        if self.uv:
            lay=mesh.uv_layers.new(name='Inlay')
            lay.data.foreach_set('uv',[x for f in self.f for i in f for x in self.uv.get(i,(0,0))])
        mesh.update()
        return mesh

    def box(self,m,c,d,r=.007,b=None,ax=2,n=3,s=2,warp=None):
        """Rounded cross section with an independent edge radius on both faces."""
        u,v,w=d[(ax+1)%3],d[(ax+2)%3],d[ax]
        r=min(r,u*.499,v*.499)
        b=min(b if b is not None else r*.8,r*.985,w*.495)
        profile=[]
        for t in line(0,pi/2,s):
            profile.append((-w*.5+b*(1-cos(t)),b*(1-sin(t))))
        profile+=[(-z,p) for z,p in reversed(profile)]
        if n>=3:
            eps=min(.00075,(r-b)*.42)
            profile.insert(0,(-w*.5,b+eps))
            profile.append((w*.5,b+eps))
        rings=[]
        for z,p in profile:
            ring=[]
            for x,y in rounded(u-2*p,v-2*p,r-p,n):
                local=((z,x,y),(y,z,x),(x,y,z))[ax]
                pt=tuple(a+l for a,l in zip(c,local))
                ring.append(self.point(warp(*pt) if warp else pt))
            if rings:self.bridge(rings[-1],ring,m)
            rings.append(ring)
        self.face(rings[0][::-1],m);self.face(rings[-1],m)

    def tube(self,m,pts,r=.002,n=7,closed=False):
        pts=[Vector(p) for p in pts]
        rings=[]; x=None
        for i,p in enumerate(pts):
            tangent=(pts[(i+1)%len(pts) if closed else min(i+1,len(pts)-1)]-pts[i-1 if closed else max(i-1,0)]).normalized()
            if x is None:x=Vector((0,0,1)) if abs(tangent.z)<.88 else Vector((1,0,0))
            y=tangent.cross(x).normalized()
            x=y.cross(tangent)
            rad=r[i] if isinstance(r,list) else r
            ring=[self.point(tuple(p+rad*(cos(t*2*pi/n)*x+sin(t*2*pi/n)*y))) for t in range(n)]
            if rings:self.bridge(rings[-1],ring,m)
            rings.append(ring)
        if closed:self.bridge(rings[-1],rings[0],m)
        else:
            self.face(rings[0][::-1],m);self.face(rings[-1],m)

    def surface(self,m,fn,nu=1,nv=1,uv=None,flip=False):
        rows=[]
        for v in line(0,1,nv):
            row=[self.point(fn(u,v),uv(u,v) if uv else (u,v)) for u in line(0,1,nu)]
            if flip:row.reverse()
            if rows:self.bridge(rows[-1],row,m,False)
            rows.append(row)
        return rows

    def placard(self,m,x,y,z,w,h,sign=1,slant=0):
        self.surface(m,lambda u,v:(x+slant*(v-.5)*h,y+sign*(u-.5)*w,z+(v-.5)*h))

    def stitch(self,m,path,a,b,n,width=.00062):
        for i in range(n):
            start=a+(b-a)*i/n
            self.tube(m,[path(start),path(start+.61*(b-a)/n)],width,4)

    def bar(self,m,a,b,w,h,r=.007):
        a,b=Vector(a),Vector(b)
        x=(b-a).normalized()
        y=Vector((0,0,1)).cross(x).normalized()
        z=x.cross(y)
        c=(a+b)*.5
        self.box(m,(0,0,0),((a-b).length,w,h),r,r*.55,n=2,s=2,
                 warp=lambda u,v,t:tuple(c+u*x+v*y+t*z))


def rounded_uv(i,j,rx,ry):
    """Continuous boundary, quarter ellipse corners and uniform interior grid."""
    a,b=abs(i),abs(j)
    x=max(0,(a+rx-1)/rx)
    y=max(0,(b+ry-1)/ry)
    return i-(1 if i>0 else -1)*rx*x*(1-sqrt(1-y*y*.5)),j-(1 if j>0 else -1)*ry*y*(1-sqrt(1-x*x*.5))


def pad(g,m,shape,w,h,r,depth,nu=18,nv=16,welt=None):
    """Upholstered skin, rolled return, piping. Local u/v spans -1..1, t is inward."""
    def fn(i,j,t=0):
        u,v=rounded_uv(2*i-1,2*j-1,2*r/w,2*r/h)
        return shape(u,v,t)
    a=g.surface(m,fn,nu,nv)
    outline=a[0][:-1]+[row[-1] for row in a[:-1]]+a[-1][:0:-1]+[row[0] for row in a[:0:-1]]
    coords=[g.uv[i] for i in outline]
    prev=outline
    for t in (.15,.45,.85,1.):
        ring=[g.point(fn(u,v,t*depth)) for u,v in coords]
        g.bridge(ring,prev,m)
        prev=ring
    g.face(prev[::-1],m)
    if welt:g.tube(welt,[fn(u,v,.17*depth) for u,v in coords],.00145,5,True)


def upholstery(g,k,w,z0,z1):
    isF=k=='F'; flat=k in 'YW'
    top=z1
    half=w/2
    # Waterfall pan, underthigh roll and two side bolsters
    length=dict(Y=.465,W=.49,C=.52,F=.594)[k]
    cx=dict(Y=-.044,W=-.046,C=-.056,F=-.048)[k]
    def seat(u,v,t):
        side=abs(v)**4
        x=cx+u*(length*.5-.018*(2*t/.11-1)**2)
        y=v*(half-.012*(2*t/.11-1)**2)
        z=z0+.015*side-.013*u-.020*abs(u)**8-.006*abs(v)**8
        z+=.0023*side*sin(26*u+sin(7*u))-.003*cos(3*u)
        return x,y,z-t
    pad(g,k,seat,length,w,.055,.11,20,16,'welt')
    # Tilted backrest with a shaped lumbar region, darts and inset center field
    base=.14 if flat else (.177 if isF else .145)
    def back(u,v,t=0):
        z=.407+(top-.407)*(.5+v*.5)
        taper=1-.022*v-.045*v**4
        y=-u*(half*taper-.012*(2*t/.09-1)**2)
        x=base+.166*(z-.5)-.030*exp(-((z-.618)/.118)**2)
        x-=.035*abs(u)**3*(1-.33*v*v)
        x+=.015*(abs(v)**10+abs(u)**12)+.003*exp(-((abs(u)-.74)*21)**2)
        x+=.0016*sin(29*v+sin(u*10))*abs(u)**6
        return x+t,y,z
    pad(g,k,back,w,top-.407,.075,.09,24,24,'welt')
    for s in (-1,1):
        g.tube('welt',[(x-.0004,y,z) for x,y,z in
                       [back(s*(.732-.05*max(v,0)),v) for v in line(-.83,.69,22)]],.0012,5)
        g.stitch('stitch',lambda v:back(s*(.708-.05*max(v,0)),v,-.0012),-.65,.53,56)
    if k in 'CF':
        for t in [-.53,-.05,.44]:
            g.tube('welt' if k=='C' else 'cocoa',
                   [(x-.0008,y,z) for x,y,z in [back(u,t+.06*u*u) for u in line(-.716,.716,24)]],.00145,6)
    if k!='Y':
        g.tube('thread' if k!='C' else 'dark',[(x-.001,y,z) for x,y,z in [back(u,.13) for u in line(-.25,.25,14)]],.0015,6)
    return seat


def headrest(g,k,w,z,x):
    wide=k=='F'
    hw={'F':.642,'C':.457,'W':.419,'Y':.391}[k]
    hh={'F':.274,'C':.231,'W':.211,'Y':.190}[k]
    def shape(u,v,t=0):
        curl=abs(u)**2.4
        return (x+t-.056*curl+.014*abs(v)**6+.013*u**10+.02*v,
                -u*(hw*.5-.014*(2*t/.089-1)**2),z+v*hh*.5+.005*cos(u*4))
    pad(g,k,shape,hw,hh,.058,.089,28,12,'welt')
    for sign in (-1,1):
        g.tube('welt',[shape(sign*.61,v,-.0017) for v in line(-.91,.96,12)],.0014,6)
        if k in ('Y','C'):
            # Leather end pieces or polished grip on the business headrest
            cy=sign*(hw*.5-.006)
            if k=='Y':
                g.box('ochre',(x+.003,cy,z-.002),(.077,.021,hh-.021),.036,.008,1,n=6,s=3,
                      warp=lambda a,b,c:(a+.17*(c-z),b,c))
            else:
                g.tube('trim',[(x+.006+.026*cos(t),cy,z+.077*sin(t)) for t in line(-pi/2,pi/2,15)],.009,10)
    # Printed, round-corner cloth draped across the crown, front and top return.
    ww={'Y':.183,'W':.201,'C':.228,'F':.374}[k]
    bottom=z-hh*.36; height=hh*.895
    def towel(u,v):
        uu,vv=rounded_uv(2*u-1,2*v-1,.21,.23)
        py=-uu*ww*.5
        pz=bottom+(vv+1)*height*.5+.004*cos(uu*4)
        pu=-py/(hw*.5-.014)
        pv=min(1.,(pz-z-.005*cos(pu*4))/(hh*.5))
        px=shape(pu,pv)[0]-.004-.002*sin(5*uu+v)-.0014*sin(19*uu+3*v)-.001*cos(27*uu-v)
        if wide:px+=.003*sin(42*uu-5*v)-.006
        elif k in "CWY":px-=.003
        return px,py,pz
    g.surface('cloth'+k,towel,26,14)
    def fold(u,v):
        x1,y1,z1=towel(u,1)
        return x1+.101*v,y1,z1+.007*sin(v*pi)-.023*v**6
    g.surface('cloth'+k,fold,26,6,uv=lambda u,v:(u,1))
    g.tube('saddle' if k=='W' else ('linen' if k in 'CF' else 'welt'),[towel(u,0) for u in line(0,1,24)],.0018,6)


def restraint(g,w,z0,variant=0):
    # Two webbing halves run from the anchors over the bolsters, then fan onto the pan.
    for sign in (-1,1):
        a=sign*w*.465
        end_y=sign*(.028 if variant==0 else .06)
        end_x=-.10+variant*sign*.038
        def pos(t,s=0):
            x=.142+(end_x-.142)*t
            y=a+(end_y-a)*t-.012*sign*sin(t*pi)
            z=z0+.005+.012*(y/(w*.5))**4+.012*sin(2*t*pi)*(1-t)**2-.032*exp(-40*t)
            z+=.003*sin(pi*t*3+variant)*sin(pi*t)
            return x-sign*s*.024*(.86+.14*t),y+s*.019,z+.002*s*s+.009*sign*s*(1-t)**3
        g.surface('belt',lambda u,v:pos(v,2*u-1),4,16)
        for edge in (-1,1):
            g.tube('dark',[pos(t,edge) for t in line(0,1,16)],.00125,5)
            g.stitch('welt',lambda t:pos(t,.83*edge),.05,.912,24,.00058)
        x,y,z=pos(1)
        if sign==-1:
            g.box('pewter',(x,y,z+.004),(.064,.062,.015),.008,.003)
            g.box('black',(x,y,z+.012),(.053,.046,.006),.006,.002)
            g.box('chrome',(x,y+.006,z+.016),(.052,.042,.006),.006,.002)
            g.tube('pewter',[(x-.029,y+.024,z+.018),(x+.029,y+.024,z+.018)],.0035,9)
            g.box('dark',(x,y+.001,z+.019),(.017,.002,.001),.0008,n=1,s=1)
        else:
            g.box('trim',(x,y+.006,z+.003),(.057,.025,.008),.006,.002)
            g.box('chrome',(x,y-.018,z+.004),(.033,.035,.005),.006,.001)
            g.box('black',(x,y-.024,z+.0065),(.015,.009,.001),.003,n=2,s=1)


def cushion(g,k,variant=0):
    """Canted, gathered pillow with a pinched sewn edge and compression folds."""
    w,h,depth={'F':(.445,.328,.155),'C':(.382,.258,.133),'W':(.315,.245,.113),'Y':(.313,.225,.107)}[k]
    z={'F':.670,'C':.611,'W':.596,'Y':.565}[k]
    ang=.14 if variant else -.109
    def shape(u,v,t):
        i=1-abs(u); j=1-abs(v)
        yy=-u*w*.5*(1-.074*cos(pi*v/2))+.003*sin(v*9+1)
        zz=v*h*.5*(1-.083*cos(pi*u/2))+.003*sin(u*8+v)
        a=1-(2*t/depth)
        stuffing=pow(max(0,(1-u*u)*(1-v*v)),.45)
        fold=.003*sin(u*17+6*v+sin(u*6))*exp(-j*5)+.003*cos(v*19+u*5)*exp(-i*6)
        for p,q in ((-.62,.18),(.72,.19),(.17,-.43),(-.32,.2)):
            fold+=.019*exp(-((u-p-v*q)*16)**2)*exp(-j*4.7)
            fold+=.013*exp(-((v+p-u*q)*15)**2)*exp(-i*5.2)
        fold+=.012*sin(14*u+v*5)*exp(-((v+.7)*4)**2)
        x=.034+.43*zz-a*(.003+depth*.58*stuffing)+fold+.007*sin(u*6+v*3)
        return x,yy*cos(ang)-zz*sin(ang)+(.046 if variant else -.053),z+zz*cos(ang)+yy*sin(ang)
    pad(g,'linen' if k in 'YW' else 'pillow',shape,w,h,.025,depth,38,28,'thread')
    for s in (-1,1):
        g.tube('thread',[shape(u,s*.946,-.0012) for u in line(-.935,.935,36)],.001,5)
    px,py,pz=shape(-.77,1,depth*.5)
    g.box('navy',(px,py,pz+.006),(.005,.032,.016),.002,n=2,s=1)
    g.box('ochre',(px-.003,py+.007,pz+.006),(.002,.006,.014),.001,n=2,s=1)


def monitor(g,x,y,z,width,style,slope=0):
    """Unobstructed face of a recessed panel. x is the luminous surface."""
    econ=style in 'YW'
    h=width*9/16
    outer=width+(.077 if econ else .049)
    def frame(m,dx,dz,w,h,d,r,b):
        g.box(m,(x+dx,y,z+dz),(d,w,h),r,b,0,n=5,s=2,warp=lambda a,b,c:(a+slope*(c-z),b,c))
    if econ:
        frame('black',-.034,-.016,outer+.011,h+.107,.044,.035,.006)
        frame('shell',-.022,-.016,outer,h+.096,.036,.030,.005)
    else:
        frame('trim',-.024,0,outer+.012,h+.009+.049,.043,.018,.006)
    frame('black',-.0045,0,width+.009 if econ else outer,h+(.009 if econ else .049),.008,.008,.0018)
    g.placard('screen',x,y,z,width,h,1,slope)
    if econ:
        z1=-h*.5-.024
        frame('pewter',-.004,z1,.117,.020,.006,.009,.002)
        for i in [-1,0,1]:
            yy=y+i*.035
            g.box('dark',(x+slope*z1,yy,z+z1),(.007,.032,.013),.006,.001,0,n=3,s=1)
            g.tube('led' if not i else 'shell',[(x+slope*z1+.0035,yy,z+z1),(x+slope*z1+.0046,yy,z+z1)],.0019,8)
        g.placard('warning',x-.003+slope*(z1-.021),y,z+z1-.021,.111,.018,1,slope)
    else:
        g.tube('led',[(x,y+width*.47,z-h*.5-.011),(x+.001,y+width*.47,z-h*.5-.011)],.0018,9)


def y_back(g,k,w,top):
    prem=k=='W'
    off=.020 if prem else 0
    slope=.165
    X=lambda z:.272+off+slope*(z-.5)
    trans=lambda x,y,z:(x+slope*(z-.5),y,z)
    for m,x,d,width,t,r in [('navy' if not prem else 'W',.205,.078,w+.018,top+.012,.066),
                            ('shell',.234,.076,w+.014,top+.005,.066)]:
        g.box(m,(x+off,0,(t+.372)*.5),(d,width,t-.372),r,.019,0,n=7,s=3,warp=trans)
    if prem:
        from premium import rear
        rear(g,w,top)
        return
    zm=top-.115
    monitor(g,X(zm)+.022,0,zm,.28 if prem else .224,k,slope)
    # Stowable table with reinforced hinge rails, lower shelf, locking tab and side hook
    zt=top-.264
    tableW=w-.025
    first=len(g.v)
    height=.27
    for m,dx,d,ww,hh in [('pewter',.007,.009,.004,.004),('shell',.0145,.019,0,0)]:
        g.box(m,(.272+off+dx,0,zt-height*.5),(d,tableW+ww,height+hh),.020,.003,0,n=4,s=2,warp=trans)
    # A rolled edge, inset cup position and keyed rail shoes on the working face.
    g.box('pearl',(.274,0,zt-.135),(.002,tableW-.012,.258),.018,.0007,0,n=5,s=1,warp=trans)
    for r in (.036,.039):
        g.tube('trim',[(X(zt-.084+r*cos(q))+.00087,.144+r*sin(q),zt-.084+r*cos(q)) for q in line(0,2*pi,36)],.00052,5)
    for sy in (-1,1):
        yz=zt-.239
        g.tube('dark',[(X(yz)+.013,sy*(tableW*.5+d),yz) for d in (-.032,.003)],.0128,12)
        g.tube('pewter',[(X(yz)+.013,sy*(tableW*.5+d),yz) for d in (.003,.005)],.009,10)
    g.sections['tray']=(first,len(g.v))
    for sign in (-1,1):
        yy=sign*(w*.5-.007)
        g.bar('trim',(.233+off,yy,.44),(X(zt-.204)+.012,yy,zt-.204),.018,.021,.006)
        z=zt-.239
        g.tube('trim',[(X(z)+.013,sign*(tableW*.5-.005),z),(X(z)+.013,yy,z)],.0085,10)
    latchz=zt+.015
    g.tube('trim',[(X(latchz)+d,0,latchz) for d in (0,.032)],.0105,16)
    first=len(g.v)
    g.box('pewter',(X(latchz)+.0325,0,latchz-.014),(.011,.017,.05),.007,.003,0)
    g.box('shell',(X(latchz)+.039,0,latchz-.014),(.007,.015,.046),.007,.002,0)
    g.tube('chrome',[(X(latchz)+d,0,latchz) for d in (.042,.0435)],.0046,10)
    g.sections['catch']=(first,len(g.v))
    y=-w*.412
    g.tube('pewter',[(X(zm),y,zm),(X(zm)+.011,y,zm)],.016,14)
    g.tube('shell',[(X(zm)+.011,y,zm),(X(zm)+.022,y,zm)],.012,14)
    # Safety folder and a bow-front, elasticated literature pocket below tray.
    g.box('pearl',(.319+off,-.055,.549),(.006,.179,.209),.008,.001,0)
    g.placard('card',.3226+off,-.055,.549,.178,.208)
    g.box('navy',(.314+off,.09,.507),(.016,.145,.257),.01,.003,0)
    def pouch(u,v):
        t=u*2-1
        return (.273+off+(.056+.019*v)*(1-t**4)+.0025*sin(t*21+v*4),t*(w*.5-.018),.329+.265*v-.012*(1-t*t))
    g.surface('dark',pouch,18,6)
    g.tube('welt',[pouch(u,1) for u in line(0,1,24)],.006,8)
    for u in line(.035,.965,17):
        g.tube('black',[pouch(u,v) for v in line(0,.965,5)],.0013,4)
    for v in line(.05,.95,9):
        g.tube('black',[pouch(u,v) for u in line(.02,.98,15)],.0013,4)


def pedestal(g,k,spacing,end):
    for x in (-.143,.127):
        g.tube('pewter',[(x,-spacing*.5,.328),(x,spacing*.5,.328)],.026,12)
    g.box('dark',(-.024,0,.352),(.434,spacing-.06,.042),.044,.01,n=4)
    if end:
        for x,j in ((-.149,-.079),(.139,.102)):
            y=-.153 if end<0 else .153
            g.bar('trim',(x,y,.039),(j,y,.332),.034,.061,.012)
            g.box('dark',(x,y,.021),(.145,.055,.042),.013,.007)
            g.box('pewter',(x,y,.009),(.159,.06,.018),.011,.005)
            g.tube('chrome',[(x-.039,y,.04),(x-.039,y,.045)],.008,10)
        g.bar('pewter',(-.141,y,.035),(.11,y,.316),.019,.03)
        g.bar('dark',(-.158,y,.056),(.138,y,.056),.028,.03)


def coach(g,k,spacing,edge,variant,inward=1):
    prem=k=='W'
    w,top,z0=(.493,1.278,.479) if prem else (.453,1.213,.459)
    upholstery(g,k,w,z0,top)
    headrest(g,k,w,top-.116,.133 if prem else .141)
    pedestal(g,k,spacing,edge)
    y_back(g,k,w,top)
    restraint(g,w,z0,variant%2)
    if variant:cushion(g,k,variant%2)
    if prem:
        import premium
        # The middle arm is shared within each pair. The two adjoining
        # pairs in the centre bank need independent table wells.
        # The lower bolster flattens against the two console walls.
        # Taper before the arm pads and recover the full width at the shoulder.
        def fit_console(x,y,z):
            a=abs(y)
            if a<=.163 or z<=.35 or z>=.822:return x,y,z
            hold=min(1.,(.822-z)/.105,(z-.35)/.035)
            room=spacing*.5-(.056 if y*inward>0 else .078 if not edge else .051)
            q=min(1.,max(0.,(a-.163)/.094))
            end=min(.163+(room-.163)*q,room)
            return x,y+(1 if y>0 else -1)*(end-a)*hold,z
        g.v=[fit_console(x,y,z) for x,y,z in g.v]
        if inward==1:premium.rest(g,spacing*.5,True)
        y=-inward*(spacing*.5-(.038 if not edge else .011))
        premium.rest(g,y,False)
        premium.tray_leaf(g,y,inward)
        premium.bottle(g,inward*(spacing*.5-.035))
        return
    # Each common arm belongs to its neighbour on the starboard side.
    for s in ([-1,1] if edge==1 else [-1]):
        y=spacing*s*.5
        ww=.05
        g.bar('pewter',(.115,y,.355),(.18,y,.61),.033,.041)
        g.tube('dark',[(.165,y-.022,.593),(.165,y+.022,.593)],.029,12)
        g.box('shell',(-.006,y,.603),(.426,ww,.063),.023,.008,1,n=4)
        g.tube('trim',[(-.143,y-.026,.606),(-.143,y+.026,.606)],.012,12)
        g.tube('dark',[(-.143,y-.027,.606),(-.143,y+.027,.606)],.008,10)
        g.box('dark',(-.010,y,.637),(.419,ww-.003,.031),ww*.41,.011,2,n=4,s=3)


def layout():
    """Yield id, class, position, yaw, seat pitch across, arm ownership, dressing."""
    def bank(row,letters,x,y,spacing,k='Y',yaw=0):
        for i,ch in enumerate(letters):
            offset=(i-(len(letters)-1)*.5)*spacing
            edge=-1 if not i else 1 if i==len(letters)-1 else 0
            variant=(row*3+i*3+ord(ch))%7
            dress=0 if variant<4 else (1 if variant==4 else 2)
            yield str(row)+ch,k,(x-offset*sin(yaw),y+offset*cos(yaw),7.90 if row>=95 or row<50 else 5.15),yaw,spacing,edge,dress
    for row in range(50,58):
        x=8.24+.966*(row-50)
        if 52<=row<=56:yield from bank(row,'DEFG',x+.060,0,.59,'W')
        for s,chars in ((-1,'AC'),(1,'HK')):
            y=(2.17,2.284,2.38,2.443,2.47,2.47,2.47,2.47)[row-50]
            yield from bank(row,chars,x,s*y,.568,'W',s*(.105,.089,.073,.047,.021,0,0,0)[row-50])
    for row in range(60,95):
        if row<=74:x=20.19+.79*(row-60)
        elif row<=87:x=33.595+.7796*(row-75)
        else:x=47.44+.79*(row-88)
        if row not in (60,74,75):
            yield from bank(row,'DEFG',x+(.26 if 76<=row<=87 else -.18 if row>=88 else 0),0,.518)
        dy=max(0,row-90)**2*.007
        for s,chars in ((-1,'ABC'),(1,'HJK')):
            if row==75:
                yield from bank(row,'BC' if s==-1 else 'HJ',x,s*2.114,.507)
            else:yield from bank(row,chars,x,s*(2.365-dy),.507,'Y',-s*max(0,row-90)*.014)
    for row in range(95,100):
        x=50.095+.779*(row-95)
        yield from bank(row,'DEFG' if row<99 else 'DEG',x-.15,0,.518)
        if row<99:
            for s,chars in ((-1,'AC'),(1,'HK')):
                yield from bank(row,chars,x,s*(2.10-.014*(row-95)**2),.505,'Y',-s*.021*(row-95))
    for row in (1,2):
        for y,ch in zip((-2.11,-.51,.51,2.11),'ADGK'):
            yield str(row)+ch,'F',(13.93+(row-1)*2.08,y,7.90),0,1.,(-1 if ch in 'AG' else 1),row%2
    for rows,x0,shift in [([10,11,12,14,15,16,18,19,20],25.14,-.50),([21,22,23,24],43.01,.50)]:
        for i,row in enumerate(rows):
            for y,letters in ((-1.95,'AC'),(0,'DG'),(1.95,'HK')):
                for id,k,loc,yaw,p,e,v in bank(row,letters,x0+i*1.61+(shift if not y else 0),y,.685,'C'):
                    yield id,k,loc,yaw,p,e,(-1 if y<0 else 1 if y>0 else 0)


def build():
    finishes()
    meshes={}
    decks={}
    for deck in ('Main','Upper'):
        collection=bpy.data.collections.new('Seats • '+deck)
        bpy.context.scene.collection.children.link(collection)
        decks[deck]=collection
    seats={}
    for id,k,loc,angle,p,e,v in layout():
        aft_fit=int(id[:-1])-92 if int(id[:-1]) in (93,94) and id[-1] in 'AK' else 0
        inward=1 if k!='W' or id[-1] in 'ADFH' else -1
        key=(k,p,e,v,aft_fit,inward)
        if key not in meshes:
            g=Parts()
            if k in 'YW':coach(g,k,p,e,v,inward)
            elif k=='C':business(g,e,v)
            else:first(g,e,v)
            if aft_fit:
                # The last pair of outboard legs follows the inward turn of the lower lobe.
                def foot(y,z):
                    load=max(0,min(1,(e*y+.12)/.245))
                    return y-e*(.050*aft_fit)*max(0,min(1,(.54-z)/.286))*load
                g.v=[(x,foot(y,z),z) for x,y,z in g.v]
            if k=='C' and v==e:
                g.v=[(x,y-e*max(0,z-1.153)*.19*min(1,max(0,(e*y-.17)/.14)),z) for x,y,z in g.v]
            meshes[key]=g.mesh(f'LH {k} • {int(p*1000)} • {e:+} • {v}')
        o=bpy.data.objects.new(id,meshes[key])
        o.location=loc
        o.rotation_euler.z=angle
        o['seat_id']=id; o['travel_class']=CLASSES[k]
        deck=decks['Main' if loc[2]<6 else 'Upper']
        deck.objects.link(o)
        marker=bpy.data.objects.new('Locator • '+id,station_marker(id,k,p,e))
        marker.parent=o
        deck.objects.link(marker)
        seats[id]=o
    assert len(seats)==509 and Counter(o['travel_class'] for o in seats.values())=={'Economy':371,'Premium Economy':52,'Business':78,'First':8}
    return seats


def return_wall(g,side,bx,by,end,r,z0,z1,t,skin,lip,fall=0):
    """Continuous wraparound privacy shell, with a lowered shoulder at the aisle."""
    path=[(bx,0,1,0,z1),(bx,side*(by-r)*.5,1,0,z1)]
    for a in line(0,pi/2,16):
        path.append((bx-r+r*cos(a),side*(by-r+r*sin(a)),cos(a),side*sin(a),z1))
    for f in line(.04,1,25):
        path.append((bx-r+(end-bx+r)*f,side*by,0,side,z1-fall*(f*f*(3-2*f))))
    prev=None
    for x,y,nx,ny,z in path:
        ring=[g.point((x+nx*u,y+ny*u,(z+z0)*.5+v)) for u,v in rounded(t,z-z0,min(t*.39,.011),4)]
        if side>0:ring.reverse()
        if prev is None:g.face(ring[::-1],skin)
        else:g.bridge(prev,ring,skin)
        prev=ring
    g.face(prev,skin)
    g.tube(lip,[(x,y,z+.001) for x,y,nx,ny,z in path],.006,9)


def rose(g,x,y,z):
    # Turned vase and a spiral of folded red petals.
    base=Vector((x,y,z))
    g.tube('chrome',[base+Vector((0,0,i)) for i in [0,.003,.009,.057,.062,.063]],
           [.016,.017,.016,.012,.014,.013],24)
    g.tube('stem',[(x,y,z+.058),(x-.008,y,z+.115),(x-.004,y,z+.17)],.0025,9)
    for i in range(5):
        a=i*2.39
        g.surface('stem',lambda u,v:(x-.005+.047*cos(a)*v-.013*sin(a)*sin(pi*v)*(u*2-1),
                  y+.047*sin(a)*v+.013*cos(a)*sin(pi*v)*(u*2-1),
                  z+.086+.009*i+.034*v+.005*sin(pi*u)*sin(pi*v)),5,8)
    for i in range(19):
        f=i/19
        def petal(u,v):
            angle=2.4*i+1.9*(u-.5)+.46*v
            r=.004+.018*f*v**1.5+.0035*sin(u*pi)
            return (x-.004+r*cos(angle),y+r*sin(angle),z+.148+(.041-f*.009)*v+.006*sin(u*pi)*v-.003*cos(5*angle)*v)
        g.surface('ruby',petal,8,7)


def pedestal_premium(g,k,w):
    for y in (-w*.43,w*.43):
        g.box('pewter',(.04,y,.021),(.55,.059,.042),.012,.006)
        g.box('black',(.05,y,.064),(.49,.048,.075),.012,.009)
    g.box('dark',(.065,0,.204),(.566,w-.049,.257),.057,.023,2,n=6,s=3)
    g.box('trim',(.063,0,.315),(.597,w-.015,.056),.06,.009,2,n=5)
    g.box('cocoa' if k=='F' else 'dark',(-.248,0,.239),(.097,w-.025,.22),.042,.016,0,n=5,s=3,
          warp=lambda x,y,z:(x+.22*(z-.25),y,z))
    g.box(k,(-.302,0,.237),(.054,w-.056,.211),.045,.019,0,n=6,s=3,warp=lambda x,y,z:(x+.22*(z-.25),y,z))


def controls(g,x,y,z,width=.066):
    g.box('trim',(x,y,z),(.009,width,.154),.016,.002,0,n=4)
    g.box('black',(x-.004,y,z),(.006,width-.007,.146),.014,.002,0,n=4)
    g.placard('keys',x-.0075,y,z,.046,.128,-1)


def first(g,s,variation):
    # A and G have their console to port. Give the open side a sweeping tapered arm.
    g.transform=lambda x,y,z:(x,y-.048*s,z)
    pedestal_premium(g,'F',.64)
    g.box('F',(.33,0,.856),(.154,.674,.873),.101,.043,0,n=8,s=5,
          warp=lambda x,y,z:(x+.16*(z-.83),y,z))
    upholstery(g,'F',.658,.493,1.281)
    headrest(g,'F',.658,1.196,.177)
    restraint(g,.648,.493,variation)
    cushion(g,'F',variation)
    g.transform=None
    # Maple-lined console, storage access, recessed literature and dark sliding tabletop.
    y=.392*s
    g.box('cocoa',(-.46,y,.061),(1.862,.192,.122),.041,.014)
    g.box('wood',(-.438,y,.383),(1.861,.208,.589),.044,.009,1,n=6,s=3)
    g.box('gold',(-.461,y,.646),(1.806,.214,.031),.014,.006)
    g.box('pearl',(-.45,y,.678),(1.866,.211,.041),.045,.009,2,n=5)
    g.box('trim',(-.817,.286*s,.411),(.468,.018,.194),.029,.007,1,n=5)
    g.box('taupe',(-.817,.278*s,.411),(.451,.013,.176),.023,.004,1,n=4)
    g.box('navy',(-.784,.266*s,.404),(.270,.016,.126),.008,.003,1)
    g.box('pearl',(-.787,.262*s,.461),(.258,.01,.006),.002)
    g.box('trim',(-.817,.256*s,.361),(.461,.019,.083),.018,.006,1)
    for i,x in enumerate((-.975,-.642,-.264,.122)):
        span=(.462,.197,.54,.217)[i]
        g.box('gold',(x,y,.701),(span,.189,.009),.023,.003,n=5)
        g.box('wood' if i<2 else 'cocoa',(x,y,.707),(span-.01,.178,.009),.019,.003,n=6)
    g.box('black',(-.237,y,.715),(.313,.127,.014),.018,.004)
    g.box('cocoa',(-.239,y,.722),(.296,.117,.012),.013,.003)
    g.box('trim',(-.398,y,.724),(.035,.128,.018),.009,.003)
    for yy in (-.039,0,.039):
        g.box('dark',(-.4,y+yy,.733),(.025,.027,.008),.006,.002)
        g.box('led',(-.401,y+yy,.737),(.004,.012,.001),.001)
    # Continuous head shell and an upholstered arm with exposed chrome and controls.
    for side in (-1,1):
        outside=side!=s
        return_wall(g,side,.526,.462 if outside else .458,.017 if outside else -.27,.141,.041,1.307,.073,
                    'taupe' if outside else 'wood','trim',.584 if outside else .531)
    # Privacy wing lining, two recessed reading lamp bezels and a polished lens.
    lamp_y=.411*s
    g.box('pewter',(.110,lamp_y,1.099),(.102,.023,.163),.028,.005,1,n=7)
    for z,rad in ((1.124,.031),(1.044,.013)):
        for distance,r,m in ((0,rad,'black'),(.005,rad*.86,'chrome'),(.010,rad*.71,'pearl' if rad>.02 else 'gold')):
            g.tube(m,[(.110,lamp_y-s*(.012+distance),z),(.110,lamp_y-s*(.017+distance),z)],r,24)
    g.box('pearl',(.526,0,.835),(.084,.741,1.024),.055,.019,0,n=6)
    arm=-s*.429
    g.box('cocoa',(.005,arm,.339),(.638,.124,.597),.054,.018,1,n=6)
    g.box('cocoa',(-.01,arm-.06*s,.352),(.588,.011,.526),.041,.005,1,n=6)
    g.box('pewter',(-.01,arm-.061*s,.115),(.570,.010,.032),.009,.003,1,n=4)
    for x in (-.233,-.119,-.005,.109,.223):
        g.box('cocoa',(x,arm-.059*s,.139),(.082,.009,.006),.002,n=2)
    g.box('trim',(-.005,arm,.643),(.642,.129,.054),.031,.011,n=5)
    g.box('cocoa',(-.031,arm,.677),(.566,.118,.053),.035,.019,n=6,s=3)
    g.box('trim',(-.202,arm,.704),(.029,.121,.011),.005,.003)
    g.box('dark',(-.203,arm,.708),(.016,.047,.009),.004,.003)
    for sign in (-1,1):
        g.stitch('taupe',lambda x:(x,arm+sign*.046,.704),-.277,.213,61)
    controls(g,-.316,arm,.497)
    # Front monument and wide screen in an anodised silver surround.
    g.box('taupe',(-1.384,0,.585),(.105,.932,1.152),.079,.024,0,n=8,s=3)
    g.box('pearl',(-1.335,0,.637),(.035,.892,1.076),.063,.014,0,n=7,s=3)
    g.box('cocoa',(-1.302,-.039*s,.874),(.059,.707,.411),.034,.015,0,n=7)
    monitor(g,-1.246,-.039*s,.876,.555,'F')
    g.box('pewter',(-1.29,-.039*s,.654),(.055,.691,.027),.012,.006)
    g.placard('warning',-1.26,-.039*s,.654,.119,.021)
    # Foot stool's storage box, recessed drawer, tailored leather lid and grab rail.
    ott=-.040*s
    for m,x,z,d,w,h,r in [('dark',-1.104,.053,.426,.573,.088,.048),
                          ('cocoa',-1.095,.216,.455,.607,.295,.059),
                          ('trim',-1.09,.375,.47,.621,.031,.067),
                          ('black',-1.09,.394,.46,.611,.019,.069)]:
        g.box(m,(x,ott,z),(d,w,h),r,.01,n=7,s=3)
    g.box('black',(-.868,ott,.222),(.014,.509,.212),.029,.006,0,n=5)
    g.box('cocoa',(-.86,ott,.222),(.013,.5,.202),.026,.005,0,n=5)
    g.box('chrome',(-.848,ott,.293),(.022,.207,.037),.013,.009,0,n=6)
    g.box('dark',(-.835,ott,.289),(.006,.168,.017),.007,.002,0)
    def leather(u,v,t):
        return (-1.085+.236*u,ott+.316*v,.513-.024*(u**6+v**6)-t+.0016*cos(30*u)*v**8)
    pad(g,'cocoa',leather,.472,.632,.075,.105,24,24,'taupe')
    for sign in (-1,1):
        g.stitch('taupe',lambda v: leather(.913*sign,v,-.0011),-.8,.8,76)
    g.box('cocoa',(-1.262,ott,.563),(.113,.604,.208),.045,.032,0,n=7,s=4)
    rose(g,-1.151,.411*s,.714)


def business(g,e,bank):
    # V geometry in the centre pair. Both tubes on each window pair turn inboard.
    theta=.132*(bank or e)
    cx=.005
    def swivel(x,y,z):
        return (cx+x*cos(theta)-y*sin(theta),x*sin(theta)+y*cos(theta),z)
    g.transform=swivel
    pedestal_premium(g,'C',.489)
    g.box('C',(.287,0,.825),(.123,.515,.835),.093,.038,0,n=7,s=4,
          warp=lambda x,y,z:(x+.16*(z-.83),y,z))
    upholstery(g,'C',.502,.47,1.239)
    headrest(g,'C',.502,1.127,.151)
    restraint(g,.50,.47,int(e>0))
    cushion(g,'C',int(e<0))
    g.transform=None
    # Saddle leather and the common retracting table between seatmates.
    ys=-e*.292
    g.box('saddle',(.135,ys,.598),(.431,.10,.919),.043,.017,n=7,s=3)
    g.box('trim',(-.080,ys,.899),(.014,.081,.044),.015,.004,0,n=4)
    for j in [-1,0,1]:
        g.tube('dark',[(-.087,ys+j*.023,.899),(-.089,ys+j*.023,.899)],.007,12)
        g.tube('chrome',[(-.089,ys+j*.023,.899),(-.090,ys+j*.023,.899)],.0036,12)
    g.box('trim',(.135,ys,1.06),(.43,.099,.022),.041,.007,n=6)
    g.box('dark',(.135,ys,1.072),(.411,.094,.011),.039,.004,n=6)
    g.box('dark',(-.205,ys,.354),(.467,.098,.563),.028,.01,n=5)
    g.box('trim',(-.239,ys,.645),(.553,.1,.041),.024,.009,n=5)
    g.box('dark',(-.184,ys,.674),(.422,.098,.034),.024,.013,n=5,s=3)
    g.box('pewter',(-.459,ys,.664),(.106,.099,.021),.017,.006)
    controls(g,-.441,ys,.502)
    y=.297*e
    g.box('shell',(.043,y,.331),(.564,.083,.599),.056,.012,1,n=6)
    g.box('trim',(.021,y,.64),(.537,.086,.036),.023,.008)
    g.box('dark',(.021,y,.666),(.495,.08,.034),.024,.011,n=5)
    # One half of the forked aft housing. Its lower recess holds the next guest's feet.
    return_wall(g,e,.482,.321,.036,.127,.047,1.324,.039,'shell','trim',.44)
    g.box('shell',(.48,-.157*e,.717),(.081,.369,1.212),.035,.012,0,n=5)
    g.box('shell',(.442,0,.981),(.153,.553,.672),.085,.024,0,n=7,s=3)
    for sign in (-1,1):
        g.box('pewter',(.484,sign*.282,.366),(.239,.039,.614),.018,.009)
    g.box('dark',(.553,0,.382),(.065,.559,.497),.038,.017,0,n=6)
    g.box('pewter',(.522,0,.128),(.264,.576,.103),.041,.009)
    g.box('C',(.539,0,.196),(.243,.544,.065),.043,.020,n=5,s=3)
    g.box('shell',(.542,0,.695),(.184,.582,.209),.057,.017,0,n=7)
    g.box('black',(.633,0,.723),(.018,.458,.097),.021,.006,0,n=4)
    g.box('navy',(.644,-.033,.715),(.012,.268,.062),.004,.002,0)
    g.placard('card',.652,-.059,.697,.197,.127)
    g.box('shell',(.646,0,.643),(.034,.49,.121),.027,.007,0,n=5)
    g.box('trim',(.548,0,1.048),(.127,.532,.449),.067,.032,0,n=7,s=4)
    g.box('dark',(.607,0,1.064),(.029,.432,.298),.022,.008,0,n=6)
    monitor(g,.638,0,1.071,.379,'C')
    g.placard('warning',.624,0,.930,.155,.026)


def station_marker(ident,k,spacing,edge):
    # The placard stays a child of the linked assembly so moving a seat moves both.
    x,y,z,height={
        'Y':(-.220,-spacing*.5,.604,.014),
        'W':(-.278,-spacing*.5,.568,.021),
        'C':(-.440,-.292*edge,.369,.021),
        'F':(-.316,-.429*edge,.323,.026)
    }[k]
    g=Parts()
    w=.79*height
    g.box('trim',(x,y,z),(.004,w*(len(ident)+.59),height*1.35),height*.24,.001,0,n=3,s=1)
    g.box('navy',(x-.002,y,z),(.002,w*(len(ident)+.37),height*1.2),height*.21,.00065,0,n=3,s=1)
    for i,c in enumerate(ident):
        index='0123456789ABCDEFGHJK'.index(c)
        g.surface('badge',lambda u,v:(x-.0031,y+(len(ident)/2-i-u)*w,z+height*(v-.5)),
                  uv=lambda u,v:((u+index%16)/16,(1-index//16+v)*.5))
    return g.mesh('Locator • '+ident)

def business_headwalls(col,floor):
    """The first places of both business sections look at monuments instead
    of seatbacks. Fit an independent display, card slot and padded footrest
    to each such position. Use the same screens and cloth as the seat shells.
    """
    if not M:finishes()
    g=Parts()
    # Local X is depth from the mounting face.
    g.box('pewter',(.009,0,.627),(.016,.465,1.122),.042,.006,0,n=5)
    g.box('dark',(.018,0,.409),(.008,.44,.495),.029,.003,0,n=5)
    for sign in (-1,1):
        g.box('shell',(.051,sign*.227,.34),(.102,.024,.507),.012,.004,1,n=6)
        g.box('trim',(.054,sign*.227,.589),(.106,.025,.014),.006,.002,2,n=5)
    g.box('trim',(.056,0,.122),(.111,.479,.106),.023,.009,n=6)
    g.box('C',(.069,0,.197),(.113,.436,.067),.026,.011,n=7,s=3)
    g.tube('pewter',[(.116,y,.19) for y in [-.19,-.135,0,.135,.19]],.0022,7)
    g.box('shell',(.051,0,.74),(.09,.477,.316),.035,.015,0,n=7)
    g.box('black',(.098,0,.751),(.009,.396,.095),.011,.003,0,n=4)
    g.box('navy',(.105,-.027,.722),(.005,.237,.081),.004,.002,0)
    g.placard('card',.11,-.043,.731,.176,.117)
    g.box('shell',(.103,0,.675),(.026,.437,.116),.022,.007,0,n=6)
    g.box('trim',(.042,0,1.024),(.081,.491,.333),.032,.021,0,n=7,s=4)
    g.box('dark',(.068,0,1.024),(.036,.451,.289),.022,.009,0,n=6)
    monitor(g,.107,0,1.024,.379,'C')
    g.placard('warning',.096,0,.837,.162,.024)
    me=g.mesh('LH C • Bulkhead console')
    for row,outer,center in [(10,24.235,23.762),(21,42.3515,42.680)]:
        for side in (-1,1):
            for letter,y,x in zip('ACD' if side<0 else 'KHG',[2.271,1.739,.331],[outer,outer,center]):
                ident=str(row)+letter
                o=bpy.data.objects.new('Upper • Forward screen '+ident,me)
                o.location=(x,side*y,floor)
                o['Facing seat']=ident
                col.objects.link(o)
