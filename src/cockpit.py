"""Flight deck for D-AIMK, built in situ, in metres. Call build() once.
Internal hardware drawings use millimetres and panel-relative right, up, out.
Photo references for the A380-800 LH installation (studied, not embedded):
https://theairchive.net/lufthansa-aircraft-interiors-airbus-a380-cabin-2011/
Airbus AC A380 figures 2-2-0 and 2-3-0, plan/front/elevation CAD pane outlines.
Displays are illustrative stills. No system logic or real dispatch data.
"""
from pathlib import Path
import math,json
from math import sin,cos,pi,radians as rad,sqrt
import bpy
from mathutils import Vector as Vec
ROOT=Path(__file__).resolve().parents[1]
ASSET=ROOT/'assets/cockpit'
X,Y,Z=[Vec(v) for v in [(1,0,0),(0,1,0),(0,0,1)]]
M={}; images={}; legends=set()
# Matrices are kept orthonormal, including mirrored installations.
class Frame:
    def __init__(self,pos=(0,0,0),u=X,v=Y):
        self.o=Vec(pos);self.u=Vec(u).normalized();self.w=self.u.cross(v).normalized();self.v=self.w.cross(self.u)
    def __call__(self,a,b,c=0):return self.o+self.u*a+self.v*b+self.w*c
    def at(self,x,y,z=0,rot=0):
        a=rad(rot);return Frame(self(x,y,z),self.u*cos(a)+self.v*sin(a),self.v*cos(a)-self.u*sin(a))
    def tilt(self,a):
        a=rad(a);return Frame(self.o,self.u,self.v*cos(a)+self.w*sin(a))
    def yaw(self,a):
        a=rad(a);return Frame(self.o,self.u*cos(a)+self.w*sin(a),self.v)
    def box(self,x,y,z,w,h,t,m='slate',r=1.5,n=2,lip=None):
        """Round-ended cuboid with continuous fillets and analytic shading normals."""
        A=w*.5;B=h*.5;C=t*.5
        r=min(r,A*.995,B*.995)
        if r<=0:
            return loft([[self(x+i*A,y+j*B,z+k*C) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]] for k in (-1,1)],m,False)
        b=min(.98*r,.98*C,r if lip is None else lip)
        u,v,d=self.u,self.v,self.w
        rings=[];norms=[];org=self(x,y,z)
        ca=angles(n)
        for k in (-1,1):
            for j in (range(n,-1,-1) if k<0 else range(n+1)):
                a=j*pi*.5/n;sa=sin(a);co=cos(a)
                R=r-b+b*co
                zz=k*(C-b+b*sa)
                rings.append([org+u*((A-r)*i+R*cx)+v*((B-r)*l+R*cy)+d*zz for i,l,cx,cy in ca])
                norms.append([u*(cx*co)+v*(cy*co)+d*(k*sa) for _,_,cx,cy in ca])
        loft(rings,m,True,norms)
    def turn(self,x,y,profile,m='steel',n=20,flute=0):
        ca=circle(n);org=self(x,y);rings=[]
        for z,r in profile:
            rings.append([org+self.w*z+(self.u*c+self.v*s)*(r-(flute if j%2 else 0)) for j,(c,s) in enumerate(ca)])
        loft(rings,m,not flute)
    def disc(self,x,y,z,r,h,m='black',b=.45,n=18):
        b=min(b,h*.45,r*.45)
        shape=[(z,r-b),(z+b,r),(z+h-b,r),(z+h,r-b)] if b else [(z,r),(z+h,r)]
        self.turn(x,y,shape,m,n)
    def label(self,x,y,z,s,size=3.3,width=500,m='ink'):
        if not s:return
        legends.add(s)
        if s not in lookup:return
        u,v,U,V,w,h=lookup[s]
        self.image(x,y,z,min(width,w*size),h*size,(u,v,U,V),m)
    def image(self,x,y,z,w,h,tc,m='lcd'):
        u,v,U,V=tc
        face([self(x+i*w*.5,y+j*h*.5,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],m,[(u,v),(U,v),(U,V),(u,V)])
    def line(self,x,y,X,Y,z=0.15,w=1,m='ivory'):
        self.at((x+X)*.5,(y+Y)*.5,z,math.degrees(math.atan2(Y-y,X-x))).box(0,0,0,math.hypot(X-x,Y-y),w,.22,m,0)
world=Frame()
def panel(x,y,z,theta=0,yaw=0):return Frame((x,y,z),Y,Z).yaw(yaw).tilt(-theta)
from functools import lru_cache
@lru_cache(None)
def angles(n):
    return [(i,j,cos((k+q/n)*pi/2),sin((k+q/n)*pi/2)) for k,(i,j) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]) for q in range(n+1)]
@lru_cache(None)
def circle(n):return [(cos(i*2*pi/n),sin(i*2*pi/n)) for i in range(n)]

def color(rgb):
    return [((int(rgb[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]+[1]
def mat(key,rgb,rough=.45,metal=0,emit=0,grain=0,tex=None):
    a=bpy.data.materials.new('FD · '+key);a.use_nodes=True;M[key]=a
    a.diffuse_color=color(rgb);a.metallic=metal;a.roughness=rough
    nt=a.node_tree;link=nt.links.new;bs=nt.nodes.get('Principled BSDF');inp=bs.inputs
    inp['Base Color'].default_value=color(rgb);inp['Roughness'].default_value=rough;inp['Metallic'].default_value=metal
    if emit:
        inp['Emission Color'].default_value=color(rgb);inp['Emission Strength'].default_value=emit
    if tex:
        node=nt.nodes.new('ShaderNodeTexImage');node.location=(-400,310)
        node.image=images.get(tex)
        if node.image is None:
            node.image=images[tex]=bpy.data.images.load(str(ASSET/tex),check_existing=False)
        if bpy.data.filepath:node.image.filepath=bpy.path.relpath(str(ASSET/tex))
        node.extension='EXTEND'
        if tex=='legends.png':
            node.image.colorspace_settings.name='Non-Color';link(node.outputs['Color'],inp['Alpha'])
        else:
            link(node.outputs['Color'],inp['Emission Color']);inp['Base Color'].default_value=color('03050b')
            inp['Specular IOR Level'].default_value=.18
    if grain:
        coord=nt.nodes.new('ShaderNodeTexCoord');coord.location=(-850,-320)
        ns=nt.nodes.new('ShaderNodeTexNoise');ns.location=(-610,-320);ns.inputs['Scale'].default_value=grain;ns.inputs['Detail'].default_value=2.5
        link(coord.outputs['Object'],ns.inputs['Vector'])
        bump=nt.nodes.new('ShaderNodeBump');bump.location=(-260,-315);bump.inputs['Strength'].default_value=.25 if grain>500 else .44;bump.inputs['Distance'].default_value=.00045 if grain>500 else .0012
        link(ns.outputs['Fac'],bump.inputs['Height']);link(bump.outputs['Normal'],inp['Normal'])
        if key in ['wool','carpet','webbing','sky']:
            inp['Sheen Weight'].default_value=.26
            mix=nt.nodes.new('ShaderNodeValToRGB');mix.location=(-310,210)
            for i,factor in enumerate([.34,1.43]):
                e=mix.color_ramp.elements[i];e.position=.26+i*.47;e.color=[p*factor for p in color(rgb)[:3]]+[1]
            link(ns.outputs['Fac'],mix.inputs[0]);link(mix.outputs[0],inp['Base Color'])
def materials():
    M.clear();images.clear()
    for args in [
        ('slate','60778d',.51,.15,0,1050),('edge','46596e',.47,.22),('liner','8399ae',.51,.07,0,920),
        ('roof','658097',.6,.06),('coaming','192736',.51,.04,0,890),('night','142136',.34,.16),
        ('black','10151d',.38,.05),('button','232733',.44,.07),('grip','161a22',.245,.19,0,1400),
        ('rubber','29323f',.55,.02),('steel','9ca9b7',.29,.82),('alu','c2c7c7',.31,.63),
        ('nickel','687789',.3,.73),('ivory','d9d4bf',.42,.09,.07),('pale','b6bdc2',.4,.15),
        ('red','c52f21',.29,.14),('guard','8f1b1b',.25,.25),('warning','ffc42e',.33,.12,.19),
        ('segment','e1deff',.31,.08,2.4),('active','60fa85',.31,.1,1.65),('amber','ff9e22',.28,.09,1.35),('blue','24b7fc',.28,.1,1.7),
        ('strip','fff3dc',.29,.11,1.7),('lamp','fff1dd',.22,.05,4),('indigo','15162e',.32,.08,.28),('carpet','28384d',.85,0,0,415),
        ('wool','1b3455',.8,.01,0,610),('sky','7597ba',.76,0,0,640),('webbing','283140',.69,0,0,760),
        ('leather','203044',.41,.03,0,610),('lcd','112437',.235,.01,1.65,0,'avionics.png')]:mat(*args)
    for k,c,p in [('ink','fff1d2',.46),('fcu','dedaff',2.4),('darkink','152435',0),('cyanink','48e7ff',1.25)]:
        mat(k,c,.54,0,p,0,'legends.png' if lookup else None)
def group(name):
    flush()
    global col
    col=bpy.data.collections.new('FD   '+name);deck.children.link(col)
def part(name):
    global verts,faces,uvs,ids,normals,smooth,object_name
    flush();object_name=name;verts=[];faces=[];uvs={};ids=[];normals=[];smooth=[]
def flush():
    if not verts:return
    # Keep a transverse volume aft of the two observer positions for the
    # flight crew rooms. Stowage is shallow on the return to the passage.
    if object_name.startswith('Equipment storage'):
        for p in verts:
            p.x=4080+(p.x-4110)*.243
            if p.z>7415:p.z=7415+.395*(p.z-7415)
    if object_name.startswith('Flat lockers'):
        for p in verts:p.x=4387+(p.x-5270)*.34
    if object_name.startswith('Aft trim'):
        for p in verts:p.x=4154+(p.x-4148)*.375
    if object_name.startswith('Crown header'):
        for p in verts:
            if p.x>4200:p.x=4200+(p.x-4200)*.81
    mesh=bpy.data.meshes.new(object_name)
    centre=Vec(tuple((min(v[i] for v in verts)+max(v[i] for v in verts))*.5 for i in range(3)))
    mesh.from_pydata([(v-centre)*.001 for v in verts],[],faces)
    keys=list(dict.fromkeys(ids))
    for k in keys:mesh.materials.append(M[k])
    mesh.polygons.foreach_set('material_index',[keys.index(k) for k in ids])
    mesh.polygons.foreach_set('use_smooth',smooth)
    if uvs:
        layer=mesh.uv_layers.new(name='Screenprint')
        for f,uv in uvs.items():
            for i,p in zip(mesh.polygons[f].loop_indices,uv):layer.data[i].uv=p
    mesh.update()
    if any(normals):mesh.normals_split_custom_set_from_vertices(normals)
    obj=bpy.data.objects.new('FD · '+object_name,mesh);obj.location=centre*.001;col.objects.link(obj)
    verts.clear()
def face(points,m,uv=None):
    i=len(verts);verts.extend(Vec(p) for p in points);normals.extend([(0,0,0)]*len(points))
    if uv:uvs[len(faces)]=uv
    faces.append(tuple(range(i,len(verts))));smooth.append(False);ids.append(m)
def loft(rings,m,sm=True,ns=None,caps=True):
    k=len(verts);n=len(rings[0])
    for ring in rings:verts.extend(ring)
    if ns:
        for nsrow in ns:normals.extend(nsrow)
    else:normals.extend([(0,0,0)]*(len(rings)*n))
    for j in range(len(rings)-1):
        a=k+j*n
        for i in range(n):
            l=a+i;h=a+(i+1)%n;faces.append((l,h,h+n,l+n));ids.append(m);smooth.append(sm)
    if caps:
        a=k+(len(rings)-1)*n
        faces.extend([tuple(reversed(range(k,k+n))),tuple(range(a,a+n))]);ids.extend([m,m]);smooth.extend([False,False])
def rod(a,b,r,m='steel',n=12,bevel=.4):
    a=Vec(a);b=Vec(b);v=(b-a).normalized();u=v.orthogonal().normalized()
    Frame(a,u,v.cross(u)).disc(0,0,0,r,(b-a).length,m,bevel,n)
def tube(points,r,m,n=10):
    p=[Vec(x) for x in points];rings=[]
    for i,pt in enumerate(p):
        a=(p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
        if not i:u=a.orthogonal().normalized()
        v=a.cross(u).normalized();u=v.cross(a)
        rings.append([pt+(u*c+v*s)*r for c,s in circle(n)])
    loft(rings,m)
def bulb(f,x,y,z,w,h,t,m,n=16):
    rings=[]
    for i in range(11):
        a=pi*(i/10-.5)*.995
        rings.append([f(x+w*c*cos(a),y+h*s*cos(a),z+t*sin(a)) for c,s in circle(n)])
    loft(rings,m)
def screw(f,x,y,z=0,r=2.7):
    f.disc(x,y,z,r*1.16,.45,'black',.1,10);f.disc(x,y,z+.45,r,.97,'nickel',.25,12)
    f.at(x,y,z+1.52,((x*13+y*7)%180)).box(0,0,0,1.7*r,.24*r,.17,'black',0)
def plate(f,x,y,w,h,m='slate',screws=True):
    g=f.at(x,y)
    g.box(0,0,-3,w-1,h-1,6,m,3,2,1.1)
    if screws:
        for i in (-1,1):
            for j in (-1,1):screw(g,i*(w*.5-5),j*(h*.5-5))
    return g
def key(f,x,y,s='',w=16,h=13,led=None,m='button',size=3.45):
    f.box(x,y,.75,w+1.55,h+1.55,2,'black',1.2,1)
    f.box(x,y,3.2,w,h,4.4,m,1.55,2,.8)
    f.label(x,y-(1.4 if led else 0),5.58,s,size,w-1.6)
    if led:f.box(x,y+h*.32,5.55,w*.65,1.6,.52,led,.25,1)
def knob(f,x,y,r=10,rot=0,m='pale',blade=False):
    f.disc(x,y,.1,r*1.26,1.4,'black');f.disc(x,y,1.5,r*1.17,1.7,'nickel')
    f.turn(x,y,[(2.9,r*.92),(5,r),(r*1.5,r*.95),(r*1.6,r*.8)],m,32,.07*r)
    f.disc(x,y,r*1.57,.79*r,.9,m)
    g=f.at(x,y,r*1.62,rot)
    if blade:g.box(0,0,1.8,r*.62,1.85*r,7,m,1.45)
    g.box(0,r*.44,5.4 if blade else .65,max(.75,.16*r),r*.84,.55,'black',.22,1)
def toggle(f,x,y,rot=0,m='ivory'):
    g=f.at(x,y,0,rot);g.disc(0,0,0,5.6,2,'black');g.disc(0,0,2,5,3,'steel',.4,6)
    rod(g(0,0,4),g(0,6,16),2,'alu');rod(g(0,5.5,15),g(0,10,23),3.7,m)
def screen(f,name,w=210,h=265):
    f.box(0,0,-6,w,h,15,'edge',5,3)
    f.box(0,0,1,w-10,h-10,4,'black',3,2)
    f.image(0,0,3.18,w-19,h-20,displays[name])
    for s in (-1,1):
        f.box(s*(w/2-4),0,4,8,h-8,8,'slate',1.75)
        f.box(0,s*(h/2-4),4,w-9,8,7,'slate',1.7)
        for t in (-1,1):screw(f,s*(w/2-4),t*(h/2-9),8,2.1)

def digits(f,x,y,z,s,h=10):
    """Individual chamfered segments behind the AFCS readout glass."""
    active={'0':'abcdef','1':'bc','2':'abdeg','3':'abcdg','4':'bcfg','5':'acdfg','6':'acdefg','7':'abc','8':'abcdefg','9':'abcdfg','-':'g','+':'gh'}
    for idx,ch in enumerate(s):
        g=f.at(x+(idx-(len(s)-1)/2)*.859*h,y,z)
        if ch==':':
            for i in (-1,1):g.disc(0,i*h*.21,0,h*.079,.12,'segment',.03,8)
            continue
        for k,dx,dy,a in [('a',0,.47,0),('b',.293,.235,90),('c',.293,-.235,90),('d',0,-.47,0),('e',-.293,-.235,90),('f',-.293,.235,90),('g',0,0,0),('h',0,0,90)]:
            if k not in active[ch]:continue
            u=g.at(dx*h,dy*h,0,a);r=.214 if a else .277;t=.068
            face([u(i*h,j*h) for i,j in [(-r,0),(-r+t,-t),(r-t,-t),(r,0),(r-t,t),(-r+t,t)]],'segment')
def fcu():
    group('02    Glare shield  /  automatic flight')
    part('Eyebrow • stitched anti-glare shroud')
    # The eyebrow rises across the EFIS equipment and sweeps aft at the tips.
    shapes=[(0,0,6867),(399,0,6867),(465,6,6859),(563,14,6819),(900,106,6798),(1070,220,6758),(1145,300,6723)]
    for s in (-1,1):
        rings=[]
        for y,sweep,z in shapes:
            x=2440+sweep*.82
            ring=[(x-231,y*s,6711),(x+13,y*s,6718),(x+12,y*s,z-40),(x+57,y*s,z-27),(x+58,y*s,z-9),(x+46,y*s,z),(x-214,y*s,z-9)]
            if s==1:ring.reverse()
            rings.append([Vec(a) for a in ring])
        loft(rings,'coaming',False)
        tube([(2492+a*.82,s*y,z-3) for y,a,z in shapes],5,'rubber')
        for i in range(3):
            world.disc(2318,s*(185+i*112),6857,5,8,'black')
        # hood-mounted chart clip
        f=panel(2375,641*s,6812,90,8*s)
        f.box(0,0,0,213,122,10,'rubber',5);f.box(0,0,5,197,105,4,'coaming',1.8)
        f.box(0,39,9,92,9,7,'nickel',2)
    f=panel(2480,0,6775,5)
    part('FCU • speed, track, altitude and climb')
    plate(f,0,0,348,119)
    for x,s in [(-104,'SPD   •          HDG   •'),(104,'ALT                 V/S')]:
        f.box(x,21,2,131,32,5,'black',3)
        f.box(x,21,4,126,28,2,'indigo',1)
        f.label(x,28,5.25,s,5,116,'fcu')
    for x,s,q in [(-144,'---','SPD'),(-68,'262','HDG'),(65,'05000','ALT'),(140,'+0000','V/S')]:
        digits(f,x,15.8,5.4,s,10.7);f.disc(x,-17,.2,18.3,.55,'ivory');f.disc(x,-17,.75,17.3,.5,'slate')
        knob(f.at(0,0,1.3),x,-17,13,0,'pale',q=='ALT')
        f.label(x,47,.23,{'SPD':'MACH   SPD','HDG':'TRUE   MAG','ALT':'100      1000','V/S':'UP      DN'}[q],3.7)
    for x,y,s,led in [(-12,-14,'AP1',None),(12,-14,'AP2',None),(0,-41,'A/THR',None),(0,14,'FD','active'),(-68,-45,'LOC',None),(65,-45,'ALT',None),(139,-45,'APPR',None)]:
        key(f,x,y,s,20,16,led)
    for x in (-142,-66,0,64):
        f.disc(x+5,37,1,4,4,'nickel');f.disc(x+5,37,5,3,2,'button')
    for s in (-1,1):
        part(('L' if s<0 else 'R')+' • electronic flight instrument system')
        g=plate(f,s*289,0,228,119)
        g.box(0,24,1,215,32,5,'black',2.4)
        g.box(0,24,3,211,28,2,'indigo',1)
        g.label(78*s,31,4.2,'QNH',5.3,49,'fcu');digits(g,78*s,18,4.2,'1016',11.4)
        for i,(a,b) in enumerate(zip(['CSTR','WPT','VORD','NDB','ARPT'],['VOR1','WX','TERR','TRAF','VOR2'])):
            x=i*30-60-29*s
            g.label(x,31,4.2,a,5.1,25,'fcu');g.label(x,17,4.2,b,5.1,25,'fcu')
            for j in (0,1):key(g,x,48-j*49,'',21,10,'active' if i in (0,4) and j==1 else None)
        for x,t,r in [(78*s,'QNH',30),(-38-29*s,'NAV',-35),(38-29*s,'RANGE',25)]:
            y=-27 if t!='QNH' else -16
            knob(g,x,y,10,r,'pale',t!='QNH')
            if t!='QNH':
                for i,q in enumerate(('LS','VOR','NAV','ARC','PLAN') if t=='NAV' else ('10','20','40','80','160','320','640')):
                    a=rad(-116+232*i/(4 if t=='NAV' else 6))
                    g.label(x+23*sin(a),y+17*cos(a),.2,q,3.8,14)
            else:
                g.label(x+18,0,.2,'hPa',3.3);key(g,x-12,-44,'LS',17,12);key(g,x+12,-44,'VV',17,12)
        g=panel(2480,453*s,6763,5,s*6)
        g.box(0,0,-8,95,88,16,'edge',5)
        for i,t in enumerate(['WARN','CAUT']):key(g,18*s,20-34*i,t,24,24,None,'guard' if not i else 'button',4)
        g.disc(-16*s,18,0,9,5);g.label(-16*s,33,.2,'CHRONO',3)
        key(g,-16*s,-15,'PRIO',22,20);g.label(-16*s,1,.2,'SIDESTICK',3)
        g=panel(2512,684*s,6759,6,s*14)
        g.box(0,0,-22,374,60,44,'edge',4)
        plate(g,0,0,372,56)
        knob(g,151*s,-3,10,31);key(g,109*s,0,'PFD',17,18);g.label(150*s,17,.24,'BRT',3.2)
        for i in range(7):
            g.box((i*26-78),-18,1,16,2,.8,'edge',0)
        # Task luminaires under the brow
        for y in (144,366,613):
            world.disc(2385,s*y,6700,18,13,'black')
            world.disc(2385,s*y,6699,13,2,'ivory')
def main_panel():
    group('01    Instrument panel  /  CDS')
    part('MIP carrier • avionics shelf')
    p=panel(2434,0,6540,10)
    p.box(0,0,-71,1672,330,141,'coaming',16,3)
    p.box(0,0,-10,1664,292,18,'slate',6,2)
    p.box(0,148,-6,1674,24,59,'edge',4)
    p.box(0,-143,1,1654,18,46,'edge',5)
    p.box(0,-152,-30,1649,19,123,'coaming',6)
    for s in [-1,1]:
        p.box(964*s,0,-116,267,300,132,'coaming',18)
        p.box(986*s,-119,0,323,45,36,'edge',4)
        for j,k in enumerate(['ND' if s<0 else 'OANS','PFD']):
            part(('CAPT' if s<0 else 'F/O')+' • '+k)
            screen(p.at(s*(405+j*214),0),k)
        part('Display controls • '+str(s))
        g=plate(p,800*s,0,129,267)
        for i in range(4):
            x=(i%2-.5)*53;y=99-50*(i//2);knob(g,x,y,9,15+24*i)
            g.label(x,y-17,.22,['PFD','ND','CONTRAST','LOUD SPKR'][i],3.55)
        g.disc(0,-54,.12,54,1.5,'edge',.3,48);g.disc(0,-54,1.6,50,.7,'rubber',.2,48)
        for j in range(-10,11):
            a=sqrt(47**2-(4*j)**2);g.box(0,-54+j*4,2.4,2*a,1.8,1,'black',0)
        # Outboard OIS screen is canted back toward its pilot.
        part(('CAPT' if s<0 else 'F/O')+' • Onboard Information System')
        g=panel(2582,1004*s,6511,13,42*s)
        g.box(0,0,-52,324,290,101,'coaming',10,3);plate(g,0,0,320,275,'edge')
        screen(g.at(0,-19,2),'EFB',296,207)
        row=plate(g.at(0,0,1),0,106,288,51)
        for i,t in enumerate(['OIS','BRIGHT','CONTRAST','KBD','CURSOR']):
            x=i*55-110;knob(row,x,-3,7,23*i);row.label(x,15,.3,t,4.2)
        g.box(0,142,-12,332,13,53,'coaming',4)
        g.box(0,-138,-7,332,12,39,'coaming',4)
        # Retracted laptop table with latches
        g=panel(2492,557*s,6374,6)
        g.box(0,0,-38,477,65,112,'coaming',5)
        g.box(0,6,25,427,30,18,'night',5)
        g.box(0,8,36,140,12,8,'nickel',3)
        for i in (-1,1):screw(g,i*186,7,34,4)
        g.label(0,-20,18.3,'PULL   •   TABLE',4.8)
    part('EWD • four-engine primary indications')
    screen(p,'EWD')
    part('Independent standby instrument system')
    g=plate(p,-202,0,187,269)
    for i,k in enumerate(['ISIS','DDR']):
        x=34;y=76-i*101
        g.box(x,y,5,98,97,11,'black',11,3,2)
        g.image(x,y,11,77,77,displays[k])
        knob(g.at(0,0,11),x+42,y-41,5.6,18)
        g.label(x,y+43,10.75,'ATT    LS' if not i else 'HDG    TRK',3.1)
    for i,t in enumerate(['ATT / HDG','AIR DATA','FMS']):
        y=44-68*i;knob(g,-55,y,12,-14,'pale',True)
        g.label(-55,y+25,.24,t,4.3);g.label(-55,y+17,.24,'BOTH    NORM    BOTH',3.2)
    g.label(-54,111,.25,'SWITCHING',5.3)
    for i,t in enumerate(['VFE   FULL    177','        3    196','        2    222','       1+F   222']):
        g.label(-54,94-i*8,.25,t,3.7)
    g.box(31,-107,8,100,44,16,'black',4)
    for i in range(9):g.at(-4+8.5*i,-109,16.3,-25).box(0,0,0,4,14,.5,'warning',0)
    g.label(30,-94,16.3,'L/G    GRVTY',3.3)
    part('Gear lever • autobrake • GMT • accumulator')
    g=plate(p,202,0,187,269)
    for i in range(5):
        x=-38 if i==0 else -74+(i-1)*24;y=105 if not i else 73
        g.box(x,y,2,22,20,5,'black',2)
        for u,v,a,b in [(-6,4,6,4),(-6,4,0,-4),(6,4,0,-4)]:g.line(x+u,y+v,x+a,y+b,4.75,1.8,'active')
    g.label(-38,121,.3,'L/G',4)
    g.disc(45,94,0,34,4,'black',1.5,36);g.image(45,94,4.25,51,50,displays['BRAKE'])
    plate(g.at(0,0,1),0,23,176,66)
    g.label(-9,47,1.3,'AUTO BRK',4.1);key(g.at(0,0,1.1),-45,24,'RTO',20,18,'active')
    knob(g.at(0,0,1),10,18,13,-30,'pale',True);toggle(g.at(0,0,1),65,12)
    g.label(60,37,1.3,'A-SKID',4)
    g.box(38,-78,2,93,105,8,'edge',13,3,2)
    g.box(38,-76,7,71,81,4,'black',7)
    digits(g,38,-75,9.3,'13:02:46',9.4);g.label(38,-57,9.3,'UTC',5.1);g.label(38,-100,9.3,'ET     00:12',4.3,64)
    for s in (-1,1):knob(g.at(0,0,8),38+s*36,-44,4)
    g.box(-52,-74,2,59,103,7,'edge',11)
    g.box(-56,-75,6,15,76,6,'black',5)
    g.label(-33,-45,6,'UP',3.8);g.label(-33,-112,6,'DN',3.8)
    rod(g(-56,-101,7),g(-56,-117,50),5,'steel');rod(g(-63,-117,50),g(-49,-117,50),17,'rubber',28,2)
    g.at(-49,-117,50).yaw(90).disc(0,0,.1,9,1,'nickel')

def pedestal():
    group('03    Pedestal  /  FMS and communications')
    part('Centre console • side cheeks & footwell')
    world.box(3063,0,6093,1210,680,403,'night',29,4)
    h=panel(3071,0,6305,90)
    h.box(0,-123,-16,662,923,25,'edge',9,3)
    p=panel(2614,0,6348,70)
    p.box(0,0,-52,674,304,98,'edge',11,3)
    for s in (-1,1):
        p.box(328*s,0,1,16,294,16,'slate',4)
        h.box(328*s,-124,-3,16,930,19,'slate',4)
        g=Frame((3080,341*s,6124),X*s,Z)
        for i in range(3):
            a=plate(g,(i-1)*300,0,294,277,'edge')
            for j in range(12):a.box(0,61-j*10,.3,175,5,2,'black',.8,1)
    for i,k in enumerate(['FPLN','SD','INIT']):
        part(['Left MFD • active route','System display • doors and oxygen','Right MFD • fuel prediction'][i])
        screen(p.at((i-1)*214,0),k,212,267)
    for s in (-1,1):
        part(('Left' if s<0 else 'Right')+' keyboard and cursor control unit')
        f=plate(h,s*215,188,216,287)
        f.box(0,41,1,197,174,3,'edge',4)
        f=f.at(0,0,2.5)
        for j,row in enumerate([['ESC','▲','DIR','PERF','INIT','NAV','MAIL','ATC'],['CLR','▼','F-PLN','DEST','SEC','SURV','DATA','ND']]):
            for i,t in enumerate(row):key(f,-82.25+i*23.5,115-j*17,t,18,12,None,'button',3.65)
        for j,row in enumerate(['QWERTYUIOP','ASDFGHJKL←','ZXCVBNM /+']):
            for i,t in enumerate(row):key(f,-85.5+i*19,78-j*17,t,15.2,12,None,'button',5.75)
        for j,row in enumerate(['123','456','789','.0±']):
            for i,t in enumerate(row):
                x=(66+18*(i-1))*-s;y=24-j*17
                f.disc(x,y,0,7.7,5,'black');f.label(x,y,5.25,t,5.1)
        f.box(27*s,-18,1,113,99,5,'coaming',6)
        f.box(27*s,-19,4,91,92,3,'rubber',5)
        for i in (-1,1):f.box((27+i*36)*s,-8,8,12,59,8,'black',4)
        bulb(f,s*27,-20,5,29,30,22,'black',24)
        f.box(s*27,-93,22,126,82,42,'edge',22,4)
        bulb(f,s*27,-88,38,67,48,42,'slate',32)
        toggle(f,-88*s,-117);f.label(-88*s,-100,.3,'ON',3.6)
        part(('Left' if s<0 else 'Right')+' RMP • transceivers and interphone')
        radio(plate(h,217*s,-81,213,248))
    part('Masters • engine start')
    g=plate(h,0,-9,216,105)
    for i in range(4):
        x=(i-1.5)*50
        g.box(x,13,1,45,65,3,'coaming',1.8)
        g.box(x,-4,5,20,36,8,'black',3)
        rod(g(x,-5,9),g(x,11,30),6,'nickel')
        g.box(x,13,37,23,29,19,'edge',3);g.box(x,13,47,19,25,2,'pale',.8)
        g.box(x,13,48,17,23,1,'slate',.4);g.label(x,13,48.75,str(i+1),7)
        g.label(x,-28,.2,str(i+1),4.3);g.label(x-18,-18,.2,'OFF',3.4);g.label(x-18,3,.2,'ON',3.4)
    g.label(0,-42,.25,'ENG  MASTER',4.2)
    part('ECAM • system selection')
    g=plate(h,0,-134,217,143)
    for i,row in enumerate([['T.O','ECL','✓','✓','ABN','EMER'],['ENG','BLEED','PRESS','ELEC','HYD','CB'],['APU','COND','DOOR','F/CTL','WHEEL','ALL'],['CLEAR','STS','VIDEO','MORE','RCL','CLEAR']]):
        for j,t in enumerate(row):key(g,(j-2.5)*31,48-i*31,t,24,16,None,'guard' if t=='EMER' else 'button',3.8)
    part('Surveillance • weather • trims')
    f=plate(h,0,-274,218,134)
    for s in (-1,1):
        for i,t in enumerate(['GAIN','TILT','MODE']):
            knob(f,s*82,41-i*42,8,20*i);f.label(s*56,41-i*42,.3,t,3.8)
    for i,t in enumerate(['TCAS','WXR','TAWS','XPDR']):key(f,-19+38*(i%2),38-(i//2)*32,t,32,20,'active' if i==3 else None)
    f.box(0,-30,3,68,24,6,'indigo',1.5);digits(f,0,-30,6.25,'2000',12)
    for s in (-1,1):
        part('Flap gate' if s>0 else 'Speedbrake gate')
        f=plate(h,s*216,-274,214,134)
        x=-s*51
        f.box(x,0,1,22,108,4,'black',8,3,1)
        f.label(s*43,0,.2,'FLAPS' if s>0 else 'SPEED BRAKE',5.6)
        for i,t in enumerate(['0','1','2','3','FULL'] if s>0 else ['RET','','1/2','','FULL']):
            y=44-i*22
            f.label(x+s*25,y,.3,t,4);f.line(x-s*14,y,x-s*23,y,.5,1.3)
            f.box(x+s*9,y,3,7,5,3,'nickel',1)
        rod(f(x,23,3),f(x,19,64),6,'black')
        if s>0:
            f.box(x,17,66,34,27,34,'black',5);f.box(x,17,84,38,32,8,'rubber',3)
        else:
            rod(f(x-25,17,67),f(x+25,17,67),14,'grip',20,2)
    part('Parking brake • trim • cockpit door')
    for s in (-1,1):
        g=plate(h,219*s,-396,208,108)
        for i,t in enumerate(['FLOOD','MAIN PNL','PEDESTAL','CONSOLE']):
            x=(i-1.5)*46;knob(g,x,13,8,-25);g.label(x,35,.25,t,3.3)
        if s<0:
            g.disc(-47,-28,0,18,6,'black')
            g.at(-47,-28,0,-23).box(0,0,15,51,13,23,'grip',4)
            g.label(27,-19,.3,'PARK BRK',5);g.label(27,-34,.3,'ACCUS   REINFLATE',3.6)
        else:
            toggle(g,43,-26);toggle(g,-43,-26)
            g.label(-43,-9,.24,'DFDR  EVENT',3.6);g.label(43,-9,.24,'CKPT DOOR',3.6)
    g=plate(h,0,-396,228,108)
    knob(g,0,0,21,0,'button',True);g.label(0,38,.22,'RUDDER TRIM',5.7)
    key(g,-67,0,'RESET',32,20);g.box(67,0,2,47,25,4,'black',1.8);g.label(67,0,4.2,'0.0',10,40,'fcu')
    part('ACARS thermal printer and service covers')
    g=plate(h,0,-518,326,135)
    g.box(0,0,2,264,103,7,'edge',4);g.box(0,-6,9,230,18,9,'black',3)
    rod(g(-103,-4,18),g(103,-4,18),13,'pale',22)
    g.label(0,28,5.7,'PRINTER',4.6)
    for s in (-1,1):plate(h,244*s,-518,158,135)
    part('Thrust quadrant • scalloped gate')
    q=plate(h,0,187,209,285)
    q.label(0,124,.2,'D-AIMK     •     A380-841',6.9)
    for i in range(4):
        x=(i-1.5)*41
        q.box(x,-3,3,38,205,8,'black',5,2)
        q.box(x,-3,6,14,195,9,'coaming',5)
        # Rotary quadrant drums with IDLE, climb and maximum detents.
        g=Frame(q(x-16,-5,-132),-X,Z)
        g.disc(0,0,0,161,32,'rubber',3,56)
        q.box(x,-9,29,11,154,3,'black',1)
    for i,t in enumerate(['TO GA','FLX','CL','0','REV']):
        for s in (-1,1):
            q.label(93*s,76-i*40,.25,t,3.6,17);q.line(82*s,76-i*40,88*s,76-i*40,.42)
    for i in range(4):
        part('Thrust lever '+str(i+1)+' • reverser & disconnect')
        x=(i-1.5)*41
        a=q.at(x,-39,19).tilt(-12)
        a.box(0,0,68,31,49,139,'grip',6,3)
        a.box(0,13,123,31,61,57,'grip',7,3)
        a.box(0,-26,90,25,8,47,'button',3)
        # Number plates face the observer.
        t=Frame(a(0,-30.4,88),a.u,a.w)
        t.label(0,0,0,str(i+1),13)
        rod(a(-20,17,140),a(20,17,140),25,'grip',32,3.2)
        for s in (-1,1):rod(a(s*16,17,140),a(s*19,17,140),24.5,'nickel',32)
        if i in (0,3):
            s=-1 if not i else 1
            g=Frame(a(s*19,17,140),a.v*s,a.w)
            g.turn(0,0,[(0,24),(5,24),(26,16),(28,13)],'grip',32)
            g.disc(0,0,28,10,5,'red',1.5)
        else:
            a.box(0,-31,47,14,18,51,'black',2)
            rod(a(-14,-37,69),a(14,-37,69),7,'steel')
def radio(f):
    for i,t in enumerate(['VHF','HF','TEL','SQWK','MENU','NAV']):key(f,-75+30*i,107,t,24,12)
    f.box(0,51,3,162,85,6,'black',5)
    f.image(0,51,6.25,153,76,displays['RMP'])
    for s in (-1,1):
        for j in range(3):key(f,s*91,77-j*26,'–',12,14)
    for j,row in enumerate(['123','456','789','.0±']):
        for i,t in enumerate(row):
            x=(i-1)*21;y=-5-j*20
            f.disc(x,y,0,8,6,'button');f.label(x,y,6.2,t,5.3)
    for s in (-1,1):
        for i in range(3):
            for j in range(2):
                x=(48+i*21)*s;y=-21-j*53
                knob(f,x,y,6,40+12*i,'button')
                key(f,x,y-18,['VHF1','VHF2','VHF3','PA','CAB','INT'][3*j+i],17,10,'active' if i==0 and not j else None,size=2.8)
    key(f,0,-99,'VOICE',44,18)

def ceiling_unit():
    group('04    Overhead  /  electrical, hydraulic and environmental')
    part('Overhead bridge and undertray')
    p=panel(3188,0,7490,-74)
    p.box(0,0,-38,919,1300,71,'coaming',23,4)
    for x in (-443,-214,214,443):
        p.box(x,0,0,15,1250,15,'edge',5)
        for j in range(13):screw(p,x,-590+j*98,8,3.8)
    def bank(x,y,w,h,title,rows,wire=False):
        part('OVHD • '+title)
        f=plate(p,x,y,w,h)
        f.label(0,h/2-9,.3,title,5.6,w-30)
        step=(h-17)/len(rows)
        if wire:
            f.line(-w*.39,h*.5-18,w*.39,h*.5-18,.33,1.55,'active')
            for i in (-1,1):
                f.line(i*w*.39,h*.5-18,i*w*.39,-h*.5+22,.33,1.3,'active')
                f.line(i*w*.39,-h*.5+22,0,-h*.5+22,.33,1.3,'active')
        for j,row in enumerate(rows):
            cols=row.split('|');yy=h/2-18-step*(j+.5);pitch=(w-24)/len(cols)
            for i,t in enumerate(cols):
                if not t:continue
                xx=(i-(len(cols)-1)/2)*pitch
                flag=t[0];t=t[1:] if flag in '!@#%$^+' else t
                f.label(xx,yy+min(17,step*.39),.37,t,3.52,pitch-2)
                if flag=='@':knob(f,xx,yy-3,min(10,pitch*.26),-24 if i%2 else 16,'pale',True)
                elif flag=='#':toggle(f,xx,yy-5,180 if i%2 else 0)
                elif flag=='%':
                    f.disc(xx,yy-4,0,6,6,'nickel',1,16);f.disc(xx,yy-4,6,4,3,'black')
                else:
                    key(f,xx,yy-4,'ON' if flag in '$+' else 'OFF' if flag=='^' else '',min(21,pitch-4),min(19,step*.47),
                        'amber' if flag=='^' else 'blue' if flag=='$' else 'active' if flag=='+' else None,'button')
                    if flag=='!':
                        f.box(xx,yy+5,7,26,6,8,'red',1.4)
                        for s in (-1,1):f.box(xx+12*s,yy-5,7,3,21,9,'guard',1)
        return f
    bank(0,-555,419,137,'EXT   LT   /   SIGNS',['#STROBE|#BEACON|#WING|#NAV & LOGO|#RWY TURN OFF|#TAXI|#NOSE','#LAND L|#LAND R|@DOME|#SEAT BELTS|#NO SMOKING|#EMER EXIT LT'])
    bank(0,-403,419,166,'AIR   /   CAB PRESS',['PACK 1|ENG 1|ENG 2|!RAM AIR|ENG 3|ENG 4|PACK 2','@COCKPIT|@CABIN|HOT AIR 1|$APU BLEED|HOT AIR 2|@MAIN DECK|@UPPER DECK','RAMAIR|EXT AIR|MODE SEL|#MAN V/S|@LDG ELEV|!DITCHING|VENT'],True)
    bank(0,-224,419,190,'ELEC',['BAT 1|BAT 2|APU BAT|!EMER GEN|BUS TIE|BAT 3|BAT 4','GEN 1|GEN 2|$APU GEN 1|$APU GEN 2|GEN 3|GEN 4','!IDG 1|!IDG 2|EXT 1|EXT 2|EXT 3|EXT 4|!IDG 3|!IDG 4','AC ESS|GALY|CABIN|COMMERCIAL|SHED|IFE|UTIL'],True)
    bank(0,-26,419,204,'FUEL',['X FEED 1|X FEED 2|X FEED 3|X FEED 4','MAIN 1|STBY 1|MAIN 2|STBY 2|MAIN 3|STBY 3|MAIN 4|STBY 4','OUTR L|MID L|INR L|TRIM TK|INR R|MID R|OUTR R','!JETTISON|XFR L|XFR R|MODE SEL|!FWD XFR|!AFT XFR'],True)
    f=bank(0,121,419,88,'HYD',['ENG 1 A|!ENG 1 B|ENG 2 A|!ENG 2 B|ENG 3 A|!ENG 3 B|ENG 4 A|!ENG 4 B'])
    f.line(-190,25,-20,25,.4,2.4,'active');f.line(20,25,190,25,.4,2.4,'warning')
    part('Engine fire pushbuttons • latched guards')
    f=plate(p,0,227,419,121)
    for i,x in enumerate([-154,-62,62,154]):
        f.label(x,48,.24,'ENG '+str(i+1),7)
        f.box(x,14,1,77,49,6,'black',3)
        f.box(x,14,7,68,38,10,'guard',3)
        f.label(x,13,12.25,'FIRE',6.2)
        for s in (-1,1):
            f.box(x+s*36,14,11,5,45,13,'red',1.6)
            f.label(x+s*19,-17,.3,'AGENT '+('1' if s<0 else '2'),3.2)
            key(f,x+s*19,-35,'',21,19)
        rod(f(x-36,34,14),f(x+36,34,14),4,'red')
        rod(f(x-18,34,14),f(x+18,34,14),4.3,'black')
    f.disc(0,-25,0,11,5,'black');f.disc(0,-25,5,7,3,'nickel');f.label(0,-6,.3,'TEST',4)
    for i in (-1,1):f.line(i*199,53,i*199,-51,.27,1.4)
    part('Dome • overhead reading lamp and horn')
    f=plate(p,0,353,419,129)
    f.disc(0,0,.1,46,8,'coaming',2,36);f.disc(0,0,8,33,7,'black',3,32);bulb(f,0,0,13,22,22,13,'lamp',22)
    f.disc(-158,12,.1,21,5,'black');f.disc(-158,12,5,19,3,'pale')
    for i in range(-3,4):
        for j in range(-3,4):
            if i*i+j*j<=10:f.disc(i*4.6-158,j*4.6+12,8,.95,.5,'black',.1,6)
    key(f,-105,13,'CALL',21,21)
    bank(0,521,419,205,'GND HYD   /   MAINT',['OXYGEN|!CREW SUPPLY|!ELEC PUMP A|ELEC PUMP B|!ELEC PUMP A|ELEC PUMP B','REFUEL|AUTO XFR|!GND HF|!CKPT DOOR|@BAT|EXT PWR','!FADEC 1|!FADEC 2|!FADEC 3|!FADEC 4|!GND CONNECTION|REMOTE CB|FANS RESET'])
    bank(-329,-528,209,191,'ANTI ICE',['WING|ENG 1|ENG 2|ENG 3|ENG 4','PROBE|WINDOW|RAIN RPLNT','@WIPER L|#WASHER|@PANEL'])
    bank(-329,-327,209,209,'EMER ELEC PWR',['!MAN ON|%TEST|#GEN','!RAT MAN ON|#EVAC|COMMAND','!EXTRACT|!BLOWER|#CAB FANS','@MASK|%CALL|MECH|ALL'])
    bank(-329,-112,209,218,'FLT CTL',['!PRIM 1|PRIM 2|PRIM 3','SEC 1|SEC 2|SEC 3','FCDC 1|FCDC 2|!BACKUP','!BACKUP|!RUD TRIM|PITCH TRIM'])
    bank(-329,101,209,205,'APU   /   CARGO',['$MASTER SW|$START|%TEST','@FWD|@AFT|@BULK','!FWD ISOL|!AFT ISOL|SMOKE'])
    f=bank(-329,264,209,118,'APU   FIRE',['|%TEST|AGENT'])
    f.box(-63,-7,7,63,43,14,'guard',4);f.label(-63,-7,14.25,'FIRE',6)
    bank(329,-524,209,199,'INT LT',['@OVHD|@GLARE|@FLOOD','#STORM|#DOME|#ANN LT','@WIPER R|#WASHER|@CONSOLE'])
    bank(329,-297,209,253,'CARGO AIR COND',['FWD ISOL|BULK ISOL|AFT ISOL','@FWD TEMP|@AFT TEMP','VENT|EXTRACT|!CARGO HEAT','!CARGO SMOKE|!AGENT 1|!AGENT 2'])
    bank(329,-84,209,171,'CABIN',['CALL ALL|FWD|MID|AFT','%MECH|%EMER|%PURSER','@CABIN TEMP|@UTILITY'])
    part('Third radio management panel')
    radio(plate(p,329,126,209,247))
    for s in (-1,1):
        f=bank(329*s,473 if s<0 else 437,209,300 if s<0 else 373,'RESET   /   C/B',[
            '%FMS 1|%FMS 2|%FMS 3|%CDS','%CIDS 1|%CIDS 2|%FAP|%AINS','%ATC|%ATS|%TCAS|%ADR','%ENG 1|%ENG 2|%ENG 3|%ENG 4','%ELT|%CVR|%DFDR|%APU','%CAB|%OIS 1|%OIS 2|%ATSU'])

def upholstery(f,profile,m='wool',seam=True):
    """The cushion sections are superellipses: (station, half width, depth, crown)."""
    rings=[]
    for z,a,b,c in profile:
        rings.append([f(a*math.copysign(abs(i)**.54,i),c+b*math.copysign(abs(j)**.54,j),z) for i,j in circle(44)])
    loft(rings,m)
    if seam:
        for i in [3,19,25,41]:tube([row[i] for row in rings],1.6,'sky' if m=='wool' else 'wool',6)
        for i in (-.72,-.63,-.54,-.45,-.36,-.27,-.18,-.09,0,.09,.18,.27,.36,.45,.54,.63,.72):
            tube([f(a*i,c+b*(1-abs(i)**(1/.54))**.54+.7,z) for z,a,b,c in profile],.52,'sky',5)
def strap(f,pts,width,m='webbing'):
    path=[f(*p) for p in pts];r=[]
    for i,a in enumerate(path):
        d=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
        u=f.v.cross(d).normalized()
        if u.dot(f.u)<0:u=-u
        if not u.length:u=f.u
        v=d.cross(u)
        r.append([a+u*width*x*.5+v*y*1.6 for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    loft(r,m)
    for i in (-1,1):tube([a.lerp(b,.07 if i<0 else .93) for _,_,b,a in r],.55,'nickel',5)
def seats():
    group('06    Captain and first officer  /  seat assemblies')
    for s in (-1,1):
        prefix='CAPT' if s<0 else 'F/O'
        x=3228;y=646*s
        part(prefix+' • floor runners & cradle')
        b=world.at(x,y,5900)
        for j in (-1,1):
            b.box(156,j*173,5,1090,44,12,'nickel',4)
            b.box(156,j*173,11,1088,21,5,'coaming',2)
            for i in range(20):b.disc(-352+i*53,j*173,13,7.1,1.3,'black',.3,12)
            b.box(0,j*173,36,482,46,46,'edge',5)
            b.box(0,j*173,67,446,59,25,'night',5)
        b.box(0,0,90,395,406,50,'edge',12)
        for i in range(8):b.box(0,0,126+i*22,359-4*i,389-4*i,26,'rubber' if i%2 else 'black',12,2,7)
        b.box(0,0,319,475,478,76,'night',25,4)
        b.box(-110,0,298,305,488,60,'leather',17,3)
        for j in (-1,1):
            g=Frame(b(-70,j*245,312),X*(-j),Z)
            g.box(0,0,2,227,60,8,'edge',4)
            for k,t in enumerate(['FWD','HEIGHT','TILT','LUMBAR']):
                a=48*k-72
                g.box(a,2,9,38,19,13,'rubber',3)
                g.label(a,-17,6.3,t,4.2)
            g.disc(142,0,.1,33,19,'black',2,24);g.disc(142,0,19,24,7,'nickel')
        part(prefix+' • fluted seat pan and thigh supports')
        pan=Frame(b(0,0,389),Y,Z)
        upholstery(pan,[(-268,177,19,5),(-258,204,36,6),(-239,224,55,7),(-196,232,60,6),(-140,236,63,2),(-50,235,58,-4),(43,232,54,-8),(145,221,56,-6),(193,196,45,-8),(216,165,33,-11)])
        for j in (-1,1):
            upholstery(pan.at(j*202,25),[(-246,15,12,0),(-218,26,38,1),(-144,35,53,0),(62,36,55,1),(151,28,44,0),(180,21,28,0)],'sky',False)
        part(prefix+' • recline frame, life vest enclosure')
        back=Frame(b(176,0,0),Y,-X)
        shell=[(312,176,37,-12),(331,198,66,-16),(382,220,74,-23),(476,230,74,-38),(707,217,72,-77),(929,214,65,-110),(1016,200,58,-128),(1053,172,46,-131),(1067,124,26,-129)]
        upholstery(back,shell,'night',False)
        rear=panel(x+371,y,6731, -8)
        rear.box(0,0,-28,324,432,83,'leather',58,5)
        rear.box(0,42,18,263,246,24,'night',28,4)
        rear.box(0,114,31,84,29,4,'guard',2)
        rear.label(0,114,33.3,'LIFE VEST',9,79)
        rear.box(0,147,35,48,14,17,'nickel',4)
        for j in (-1,1):
            rear.box(j*161,-19,-24,36,302,40,'black',13,3)
            rear.box(j*161,62,1,25,78,26,'grip',8)
            rear.box(j*161,92,16,19,7,9,'nickel',2)
            for k in (-1,1):screw(rear,j*156,161*k,9,4)
        part(prefix+' • lumbar support and stitched shoulder bolsters')
        upholstery(back,[(414,143,24,42),(433,166,43,43),(487,187,51,46),(558,186,48,48),(668,169,50,12),(796,181,49,-21),(905,196,48,-42),(982,194,41,-57),(1039,173,27,-71),(1051,121,15,-74)])
        for j in (-1,1):
            g=back.at(j*186,0)
            upholstery(g,[(417,16,22,22),(466,42,75,31),(597,49,81,18),(804,48,76,-14),(934,43,61,-33),(990,24,33,-50)],'sky',False)
        part(prefix+' • adjustable head restraint')
        for j in (-1,1):
            b.disc(292,j*89,1035,11,115,'steel',2)
            b.disc(292,j*89,1063,17,17,'black',2)
        hr=back.at(0,-95)
        upholstery(hr,[(1094,115,31,0),(1105,148,66,2),(1125,167,84,2),(1198,177,92,-1),(1279,182,89,-12),(1320,169,73,-15),(1336,142,54,-16),(1340,104,40,-16)])
        for j in (-1,1):hr.box(j*172,-8,1213,34,132,191,'sky',16,4)
        part(prefix+' • harness retractors and lap belts')
        for j in (-1,1):
            strap(back,[(j*99,-159,1037),(j*93,-137,1066),(j*89,-65,1069),(j*95,-29,1036),(j*112,7,936),(j*133,39,786),(j*145,92,609),(j*177,117,505),(j*177,147,471)],44)
            # Buckle faces forward on the seat.
            g=Frame(back(j*137,69,747),-Y,Z).at(0,0,0,j*9)
            g.box(0,0,3,56,47,10,'nickel',5);g.box(0,0,10,45,24,7,'black',3)
            g.box(0,0,14,37,8,2,'webbing',.9)
            belt=[(210*j,44,356),(221*j,61,415),(216*j,82,464),(192*j,128,480),(162*j,179,478),(112*j,217,455),(82*j,241,453)]
            strap(back,belt,44)
            gb=Frame(back(j*82,241,454),X,Y).at(0,0,0,-j*24)
            gb.box(0,0,5,62,47,11,'steel',4);gb.box(0,0,12,43,26,7,'black',2)
            if j<0:gb.disc(0,0,15,25,11,'nickel',2);gb.disc(0,0,26,18,4,'guard')
            else:gb.box(0,-30,4,27,19,4,'alu',1)
        for j in (-1,1):
            part(prefix+(' • outboard arm support' if j==s else ' • inboard arm support'))
            g=b.at(0,j*251)
            rod(g(187,-22,558),g(187,22,558),43,'edge',28)
            rod(g(187,-26,558),g(187,26,558),21,'nickel')
            g.box(165,0,598,61,38,114,'night',13,3)
            cut=115 if j!=s else 0
            g.box(36+cut*.5,0,640,345-cut,53,37,'night',13,3)
            g.box(32+cut*.5,0,666,367-cut,75,58,'leather',26,5)
            g.box(-100+cut,0,623,45,29,19,'black',6)
            g.box(-101+cut,0,612,33,22,5,'nickel',2)
            for k in (-1,1):rod(g(-122+cut,k*37,667),g(186,k*37,667),1.25,'edge',8)

def side_stations():
    group('05    Sidesticks, tillers and rudder pedals')
    for s in (-1,1):
        pfx='CAPT' if s<0 else 'F/O'
        part(pfx+' • lower instrument bay and footrest')
        world.box(2135,600*s,6135,294,586,465,'coaming',23,3)
        f=panel(2298,625*s,6140,10)
        g=plate(f,0,0,527,421,'edge')
        for i in range(13):g.box(0,164-i*9,2,422,5,4,'black',1.8)
        world.box(2627,636*s,5904,814,515,11,'rubber',5)
        for t in (-1,1):
            part(pfx+' • pedal '+('L' if t<0 else 'R'))
            u=632*s+121*t
            world.box(2605,u,5910,548,139,8,'nickel',3)
            for i in range(12):world.box(2475+i*29,u,5915,12,119,4,'rubber',1.6)
            rod((2250,u,6172),(2493,u,6071),24,'edge')
            rod((2475,u-73,6085),(2475,u+73,6085),17,'steel')
            q=panel(2485,u,6070,24)
            q.box(0,0,-13,147,208,29,'nickel',17,3)
            q.box(0,0,2,122,184,9,'rubber',9)
            q.box(0,-95,17,143,24,49,'nickel',6)
            for i in range(13):q.box(0,79-i*13,8,113,6,6,'black',2)
            for j in (-1,1):screw(q,j*63,89,2,3.8)
        part(pfx+' • rudder travel adjustment crank')
        q=panel(2489,636*s,6250,11)
        q.box(0,0,-89,108,151,179,'coaming',14,3)
        q.box(0,0,0,82,71,12,'edge',5)
        q.label(0,19,6.3,'PULL TO ADJUST',5)
        rod(q(0,-4,4),q(0,-4,48),8,'steel');rod(q(-34,-4,48),q(34,-4,48),13,'black')
        part(pfx+' • side console & chart compartment')
        world.box(3157,s*1168,6136,1044,452,476,'coaming',27,3)
        g=panel(3099,1165*s,6385,90)
        g.box(0,-68,-17,445,1043,32,'night',15,3)
        g.box(0,-70,-3,431,1022,12,'edge',5)
        g.box(3*s,203,2,420,436,9,'rubber',4)
        g.box(0,-281,4,375,525,10,'night',4)
        g.box(30*s,-298,10,205,408,6,'black',3)
        g.box(30*s,-298,14,177,379,6,'edge',4)
        for i in range(10):g.box(30*s,-173-31*i,17,155,3,2,'night',0)
        g.box(30*s,-80,19,127,11,11,'nickel',4)
        g.box(-141*s,-296,30,71,471,57,'leather',23,4)
        part(pfx+' • priority sidestick, boot and pedestal')
        f=g.at(-113*s,150,6)
        for j in range(5):f.box(0,0,j*6,174-j*19,183-j*19,11,'edge' if j%2 else 'slate',8,3,4)
        f.box(0,0,33,83,98,17,'black',8,3,4)
        rings=[]
        for z,dx,dy,a,b in [(39,0,0,37,44),(51,0,0,29,39),(75,s*2,4,23,31),(104,4*s,10,20,28),(130,8*s,18,24,32),(153,9*s,22,32,36),(164,7*s,23,36,39),(188,6*s,28,34,32),(199,5*s,28,26,27),(208,4*s,31,11,14)]:
            rings.append([f(dx+a*c,dy+b*q,z-9*q) for c,q in circle(24)])
        loft(rings,'grip')
        bulb(f,-18*s,17,155,25,26,23,'grip')
        b=Frame(f(-30*s,3,159),f.u,f.w).tilt(-24).yaw(-26*s)
        b.disc(0,0,0,13,7,'black');b.disc(0,0,7,9,5,'red',1.2)
        b=Frame(f(9*s,18,202),f.u,f.v).tilt(23)
        b.disc(0,0,0,19,6,'nickel');b.disc(0,0,6,16,3,'warning')
        f.box(0,55,144,31,15,37,'black',7)
        part(pfx+' • steering tiller')
        f=g.at(92*s,184,7)
        f.disc(0,0,0,78,6,'black',1,48);f.disc(0,0,6,73,4,'slate',1,48)
        for i in range(-8,9):
            b=f.at(0,0,10.2,i*10)
            b.box(0,65,0,1.3,9 if i%2 else 14,.4,'ivory',0)
        f.turn(0,0,[(9,55),(14,56),(24,49),(39,45),(51,34),(55,20)],'grip',36)
        f.disc(0,0,53,22,7,'nickel');f.disc(0,0,60,15,6,'black')
        f.label(0,0,66.4,'PEDAL',4.5,26)
        tube([f(s*x,y,z) for x,y,z in [(29,14,36),(32,30,60),(34,42,99),(30,45,129),(15,45,144),(-9,42,151),(-49,31,149),(-90,14,140)]],13,'grip',20)
        bulb(f,-90*s,14,140,14,14,14,'grip')
        f.label(0,-86,.35,'N / W   STEERING',5)
        part(pfx+' • vents, interphone & cup well')
        a=plate(g.at(0,0,7),0,371,396,76,'edge')
        for i,t in enumerate(['MIC','INT','CAB','CLOCK','LOUD SPKR','CHART','MAP LT']):
            x=i*56-168
            if i<4:key(a,x,2,t,32,21)
            else:knob(a,x,3,11)
            a.label(x,-23,.3,t,4.4)
        f=plate(g.at(0,0,8),73*s,17,257,93,'slate')
        for i in range(3):
            x=(i-1)*76
            f.disc(x,0,0,32,7,'black',2,26)
            f.disc(x,0,7,24,6,'steel',2,26)
            f.disc(x,0,13,19,5,'rubber',1.5,26)
            for j in range(-2,3):f.box(x,6*j,19,2*sqrt(17**2-36*j*j),2,3,'black',.8)
        f=g.at(155*s,-78,9);f.disc(0,0,0,46,9,'nickel',2,40);f.disc(0,0,9,41,2,'black',.5,40)
        # Inboard jaw of sliding window release handle
        g=Frame((3018,s*1404,6662),X*s,Z)
        g.box(0,0,-48,107,149,94,'edge',21,3)
        tube([g(i,yy,z) for i,yy,z in [(0,45,0),(0,56,36),(0,52,84),(0,40,104),(0,-56,121)]],15,'nickel',18)
        rod(g(0,-72,123),g(0,37,104),18,'grip',22)
        g.disc(0,47,114,10,6,'active')
        g.label(0,-57,0,'OPEN',6)

def lining():
    group('07    Flight deck trim  /  acoustic liner')
    part('Forward pressure shell return')
    # Reuse the optional parent loft triangulation at exactly the return depth of
    # the bonded frames. For standalone use the lower trim and headliner remain.
    import numpy as np
    for s in (-1,1):
        cut=ROOT/'assets/formed'/('shell%d.npz'%s)
        if not cut.exists():continue
        with np.load(cut) as a:
            v=a['verts'];fs=a['faces'];domain=a['domain']
            mask=(v[:,0]>=1.58)&(v[:,0]<=5.516)&(v[:,2]>5.80)&(v[:,2]<8.08)
            ff=fs[mask[fs].all(axis=1)]
            ids0,rev=np.unique(ff[:,::-1].ravel(),return_inverse=True)
            vv=v[ids0].copy();t=domain[ids0,1]
            vv[:,1]-=s*.14*np.minimum(1,np.cos(t)*1.6)
            vv[:,2]-=.14*.88*np.maximum(0,(np.sin(t)-.7)/.3)
            offset=len(verts)
            verts.extend(Vec(v)*1000 for v in vv);normals.extend([(0,0,0)]*len(vv))
            faces.extend((rev.reshape(-1,3)+offset).tolist());smooth.extend([True]*len(ff));ids.extend(['roof' if z>7.12 else 'liner' for z in v[ff,2].mean(1)])
    part('Carpet and structural floor')
    world.box(3885,0,5869,3224,3220,62,'carpet',9)
    world.box(2248,0,5862,366,2435,76,'carpet',8)
    world.box(4688,0,5871,1632,3630,58,'carpet',9)
    world.box(2170,0,6111,142,2207,478,'edge',9)
    world.box(2218,0,6478,151,1866,403,'coaming',15)
    for s in (-1,1):
        # Undercarpet tapers intersect the sill rather than the exterior loft.
        for x,y,z,w,h,t in [(2367,1065,6251,127,170,669),(2652,1162,6149,201,420,505),(2877,1485,6092,319,239,409),(3411,1547,6091,852,372,407)]:
            world.box(x,y*s,z,w,h,t,'coaming',10)
        world.box(3977,s*1461,6148,884,372,499,'night',28,3)
        world.box(4068,s*1538,6542,556,270,350,'edge',22,3)
        # Recessed floor track and access fasteners.
        for j in (0,1):
            g=world.at(4079,s*(811+j*378),5901)
            g.box(0,0,0,682,28,5,'nickel',2)
            g.box(0,0,2,665,13,3,'black',1)
            for i in range(-6,7):g.disc(i*49,0,3,5,1.3,'edge',.3,10)
    part('Cowl • demister slots and risers')
    for s in (-1,1):
        # Watertight contour below No. 1 with a recessed black demister tray.
        profile=[(0,1896,6740,2212,6811),(327,1968,6747,2212,6810),(627,2115,6761,2284,6783),(777,2192,6770,2361,6768),(935,2322,6776,2491,6734),(1050,2431,6736,2510,6695),(1164,2504,6659,2595,6664)]
        rings=[]
        for y,x,z,x1,z1 in profile:
            depth=114 if y<=777 else 43
            ring=[(x+17,s*y,z-depth),(x1,s*y,z1-depth),(x1,s*y,z1),(x+34,s*y,z-4),(x,s*y,z-10)]
            if s==1:ring.reverse()
            rings.append([Vec(pt) for pt in ring])
        loft(rings,'coaming',False)
        for i in range(13):
            y=(i+1)*42+89;x=1978+max(0,y-225)*.40
            world.box(x,s*y,6746+i*1.6,36,7,6,'black',2)
        world.box(2260,s*935,6478,188,301,318,'coaming',14)
        f=panel(2452,1040*s,6627,10,42*s)
        f.box(0,0,-68,307,98,57,'coaming',16)
        f.box(159*s,-213,-49,48,380,61,'edge',14)
        f.disc(s*158,-143,12,23,14,'black',3)
        f.disc(s*158,-143,26,18,8,'nickel',2)
        # Tapered side bins run under the two side windows.
        rings=[]
        for x,y,z in [(2655,1228,6626),(2768,1285,6602),(2932,1396,6598),(3194,1513,6571),(3500,1630,6615),(3762,1753,6650),(4050,1775,6670)]:
            ring=[(x,s*(y-74),6190),(x,s*(y+86),6190),(x,s*y,z),(x,s*(y-36),z-17),(x,s*(y-54),z-34),(x,s*(y-62),6400),(x,s*(y-74),6378)]
            if s<0:ring.reverse()
            rings.append([Vec(pt) for pt in ring])
        loft(rings,'roof',False)
        tube([(2655,1191*s,6609),(2768,1248*s,6585),(2932,1359*s,6581),(3194,s*1476,6554),(3500,s*1593,6598),(3762,1716*s,6633),(4050,s*1738,6653)],10,'edge',14)
        # Inboard storage lids and microphone cord.
        p=Frame((3765,1320*s,6300),X*s,Z)
        p.box(0,0,-69,465,410,136,'night',24)
        a=plate(p,0,-39,384,252,'edge')
        a.box(0,77,1,128,26,6,'black',7)
        a.box(0,84,5,119,9,10,'nickel',3)
        a.label(0,36,1,'CHARTS',8)
        g=Frame((3344,1261*s,6464),X*s,Z)
        g.box(0,0,-30,229,97,47,'coaming',12,3)
        g.box(0,0,5,202,48,38,'grip',17,3)
        for i in (-1,1):
            g.box(87*i,0,18,62,69,55,'black',15,3)
            for j in range(5):g.box(87*i,9*j-18,46,41,3,2,'edge',.9)
        tube([g(-89,0,4),g(-132,-21,4),g(-149,-45,6)]+[g(-149-1.6*i,-45+7*cos(i*pi*.5),7*sin(i*pi*.5)) for i in range(95)],3,'black',7)
    part('Centre post • visual alignment targets')
    p=panel(2112,0,6951,-41)
    p.box(0,0,-21,103,560,42,'roof',11,3)
    p.box(0,32,8,90,35,18,'black',7)
    for i in (-1,0,1):
        bulb(p,i*27,32,20+(19 if not i else 0),8,8,8,'red' if i else 'ivory')
    p.box(0,-37,1,68,46,2,'coaming',1)
    for i in range(5):p.label(0,-23-7*i,2.4,['HDG     STEER','090        091','180        182','270        269','360        360'][i],3.7,62)
    p.label(0,-77,.3,'D-AIMK',8)
    for i in (-1,1):
        for j in (-1,1):screw(p,42*i,95*j,0,3.8)
    p.box(0,168,34,111,90,71,'coaming',14,3)
    p.disc(0,168,68,37,8,'black',2,36)
    p.label(0,168,76.4,'24   W   30',8.4)
    for i in range(-5,6):p.box(i*6,151,76.5,1.2,6+3*(i%2),1,'ivory',0)
    part('Crown header and overhead console returns')
    # Single continuous vaulted return from the windshield header to the door.
    # An inner flat leaves room for the instrument tray. The curved outboard
    # shoulders follow the upper window contours below the pressure shell.
    stations=[(2285,3,7188,7187),(2410,211,7250,7206),(2525,396,7319,7229),
              (2580,541,7346,7253),(2680,664,7373,7261),(2780,767,7402,7271),
              (2985,928,7460,7305),(3231,1108,7531,7317),(3494,1280,7605,7328),
              (3755,1435,7684,7344),(4019,1510,7811,7384),(4478,1543,7887,7395),
              (4495,1544,7887,7395)]
    for s in (-1,1):
        rows=[];n=13
        for x,y,z,edge in stations:
            shoulder=min(y*.93,478)
            row=[Vec((x,0,z))]
            for i in range(n-1):
                q=i/(n-2)
                yy=shoulder+(y-shoulder)*q
                row.append(Vec((x,s*yy,z+(edge-z)*q**1.74)))
            rows.append(row)
        a=len(verts)
        for row in rows:
            verts.extend(row);normals.extend([(0,0,0)]*n)
        for j in range(len(rows)-1):
            for i in range(n-1):
                k=a+j*n+i
                faceidx=(k,k+1,k+n+1,k+n)
                faces.append(faceidx if s==1 else faceidx[::-1]);ids.append('roof');smooth.append(True)
        # Follow the upper rail, blending back into the shell return.
        for r0,r1 in zip(rows,rows[1:]):
            a,b=r0[-1],r1[-1]
            face([a,b,b+Vec((-20,28*s,12)),a+Vec((-20,28*s,12))],'roof')
        # Padded sun-shade cassette set behind the No. 1 pane.
        brow=[]
        for x,y,z in [(2301,0,7175),(2380,121,7189),(2491,322,7207),(2570,456,7225),(2676,623,7245),(2825,784,7267),(3004,928,7293),(3236,1092,7318)]:
            W=43 if y<475 else 103
            ring=[Vec((x+dx,y*s,z+dz)) for dx,dz in [(-7,1),(24,-6),(56,-2),(63,4),(67,18),(67,W-10),(49,W),(0,W)]]
            if s==1:ring.reverse()
            brow.append(ring)
        loft(brow,'coaming',False)
        tube([row[-1] for row in rows[7:]],5,'edge',12)
        tube([row[1] for row in rows[3:]],3.5,'edge',9)
        for x,y,z in [(3004,686,7366),(3296,768,7414),(3652,855,7533)]:
            f=panel(x,s*y,z,-72,0)
            f.disc(0,0,-7,51,18,'edge',3,32);f.disc(0,0,11,45,7,'black',3,32)
            f.disc(0,0,18,36,6,'nickel',2,32);f.disc(0,0,24,31,5,'rubber',2,28)
            for j in range(-3,4):f.box(0,j*7,30,2*sqrt(28**2-(j*7)**2),3,3,'black',1)

def bulkhead():
    group('08    Aft stations  /  door and storage')
    part('Flight deck bulkhead and acoustic barrier')
    f=Frame((5434,0,6890),-Y,Z)
    f.box(0,0,-38,940,2050,76,'roof',22)
    f.box(0,-16,1,852,1980,12,'night',12)
    f.box(0,-20,9,821,1954,11,'edge',9)
    f.box(0,-21,19,787,1926,19,'roof',12)
    f.box(0,-21,30,758,1894,8,'slate',10)
    # Exterior leaf as seen on the passenger side
    g=panel(5509,0,6890)
    g.box(0,-14,0,855,1972,11,'edge',5)
    g.box(0,-22,6,800,1930,6,'pale',3);g.box(0,567,9,321,58,2,'night',1)
    g.label(0,567,10.4,'FLIGHT DECK',23)
    g.box(0,493,9,320,49,2,'pale',1);g.label(0,493,10.3,'CREW ONLY',16,281,'darkink')
    part('Door • kick plate, deadbolt, viewer and crash bar')
    f.box(0,-877,36,755,178,4,'nickel',2)
    for i in range(-5,6):screw(f,66*i,-812,38,3)
    f.box(0,-613,35,615,261,8,'edge',4)
    for i in range(13):
        f.box(0,-718+17*i,39,573,11,4,'black',1.8)
        f.box(0,-714+17*i,43,573,7,9,'slate',3)
    for i in (-1,1):
        f.box(400*i,-21,43,19,1960,27,'nickel',5)
        for j in range(4):rod(f(i*398,-830+j*483,55),f(i*398,-701+j*483,55),18,'steel')
    f.disc(0,545,36,32,14,'steel',2,26);f.disc(0,545,50,21,6,'black',1.4,26)
    f.box(0,403,35,319,73,4,'night',1.5)
    f.label(0,418,37.4,'KEEP DOOR CLOSED',15,294)
    f.label(0,388,37.4,'DURING FLIGHT',12)
    f.box(-282,6,41,134,384,13,'night',6)
    f.box(-282,34,52,93,191,17,'nickel',5)
    f.disc(-282,86,61,23,17,'black');f.disc(-282,86,78,15,7,'alu')
    f.label(-282,12,61,'LOCKED',7)
    f.disc(-282,-41,58,39,51,'steel',4)
    f.box(-206,-41,108,193,35,37,'steel',14,3)
    tube([f(228,248,35),f(228,248,111),f(228,234,130),f(228,203,137),f(228,-187,137),f(228,-216,130),f(228,-230,111),f(228,-230,35)],17,'nickel',18)
    part('Aft trim • emergency hatch lining and recessed lamp')
    f=panel(4148,0,7839,-90)
    f.box(0,30,-36,2087,1567,72,'liner',26,3)
    f.box(0,0,6,886,1074,28,'edge',12)
    f.box(0,0,21,824,1015,24,'roof',11)
    f.box(0,-392,37,353,113,9,'slate',4)
    f.box(0,-392,47,274,64,16,'coaming',8)
    f.box(0,-392,59,214,21,27,'red',8)
    f.label(0,-324,34,'EMERGENCY EXIT',13)
    for s in (-1,1):
        f.box(688*s,59,2,160,642,23,'edge',10)
        f.box(688*s,59,14,113,604,13,'strip',6)
        for j in range(22):f.box(688*s,-229+27*j,21,110,1.8,1.6,'pale',0)
    for s in (-1,1):
        part('Equipment storage • '+str(s))
        g=Frame((4790,1390*s,6770),X*s,Z)
        g.box(0,0,-58,1344,1830,117,'night',35,3)
        g.box(0,907,-4,1350,172,46,'roof',19)
        for i in range(3):
            a=plate(g,(i-1)*431,184,424,1301,'edge',False)
            a.box(0,0,4,409,1277,12,'night',6)
            a.box(0,330,12,389,581,12,'coaming',6)
            a.box(0,420,21,366,243,9,'night',4)
            for k in range(10):a.box(0,341+k*17,26,357,9,3,'black',1)
            a.label(0,212,19,['HEADSETS','CREW OXYGEN','EQUIPMENT'][i],11.8)
            a.box(0,148,19,177,49,9,'black',4)
            a.box(0,156,27,141,22,12,'nickel',5)
            for j in range(3):
                a.box(0,-73-j*221,16,390,208,15,'slate',5)
                a.box(0,-47-j*221,27,136,35,8,'black',3)
                a.box(0,-39-j*221,31,116,14,12,'steel',4)
        g.box(0,-734,10,1343,260,32,'coaming',15,3)
        g.box(0,-557,29,1336,76,73,'leather',25,3)
        part('Flat lockers • '+str(s))
        b=Frame((5302,s*882,6793),-Y,Z)
        b.box(0,0,-64,784,1810,121,'edge',19)
        for j in range(2):
            a=plate(b,(j-.5)*379,0,369,1791,'slate')
            a.box(0,0,2,356,1764,9,'edge',4)
            a.box(0,471,11,349,766,11,'night',4)
            a.box(0,711,18,173,39,5,'coaming',2)
            a.label(0,711,21,['STOWAGE','MANUALS'][j],11)
            a.box(0,166,19,163,53,8,'black',4)
            a.box(0,166,23,137,19,11,'nickel',4)
        part('Observer station • '+str(s))
        b=world.at(4044,s*1001,5904.6)
        b.box(65,0,174,323,425,345,'night',19)
        b.box(0,0,347,477,476,61,'leather',20,3)
        a=Frame(b(0,0,394),Y,Z)
        upholstery(a,[(-241,192,14,0),(-222,218,49,0),(-125,229,57,0),(90,224,53,-3),(173,219,38,0),(189,179,17,0)])
        a=Frame(b(181,0,0),Y,-X)
        a.box(0,-91,817,480,118,1011,'night',47,4)
        upholstery(a,[(404,191,14,0),(448,221,41,0),(552,228,55,0),(924,214,53,-30),(1033,198,47,-52),(1061,168,24,-61)])
        upholstery(a,[(1090,131,32,-32),(1104,175,71,-33),(1254,180,76,-47),(1298,137,41,-48)])
        for j in (-1,1):
            strap(a,[(j*105,-95,1034),(j*103,-14,1065),(j*116,22,1013),(j*128,46,810),(j*176,76,562),(j*175,132,463),(j*81,224,457)],44)
            b.box(18,j*251,621,368,60,55,'leather',23,3)
            b.box(137,j*251,565,59,39,123,'edge',16)
            b.box(-37,j*84,462,64,51,13,'nickel',4)
            b.box(-37,j*84,471,43,34,8,'black',3)

def illumination():
    group('09    Working lights')
    def area(name,pos,target,power,size,rgb):
        d=bpy.data.lights.new('FD · '+name,'AREA')
        d.shape='DISK';d.energy=power;d.size=size;d.color=rgb
        o=bpy.data.objects.new('FD · '+name,d);col.objects.link(o)
        o.location=pos;o.rotation_euler=(Vec(target)-Vec(pos)).to_track_quat('-Z','Y').to_euler()
    for s,seat in [(-1,'CAPT'),(1,'F/O')]:
        area(seat+' panel flood',(2.92,s*.65,7.20),(2.44,s*.57,6.44),5.5,.57,(1,.89,.76))
        area(seat+' map light',(3.415,s*.96,7.235),(3.294,s*.72,6.308),4,.46,(.88,.94,1))
        area(seat+' work light',(4.188,s*.68,7.677),(4.208,s*.699,6.529),10,.61,(1,.86,.72))
    area('Aisle flood',(4.01,0,7.531),(4.819,0,6.42),9,.8,(1,.95,.89))
    area('Indirect overhead wash',(3.175,0,6.935),(3.25,0,7.535),5,.83,(1,.91,.81))
    area('Dome',(3.58,0,7.458),(2.893,0,6.421),7,.68,(.9,.94,1))

def build():
    global deck,verts,lookup,displays
    deck=bpy.data.collections.new('Flight deck')
    bpy.context.scene.collection.children.link(deck)
    verts=[];legends.clear()
    lookup=json.loads((ASSET/'legends.json').read_text()) if (ASSET/'legends.json').exists() else {}
    displays=json.loads((ASSET/'avionics.json').read_text())
    materials()
    main_panel();fcu();pedestal();ceiling_unit();seats();side_stations();lining();bulkhead();illumination()
    flush()
    return deck

