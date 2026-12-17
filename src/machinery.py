"""A380-841 / parked undercarriage and Trent 970 installation.

All dimensions in metres. Engine coordinates run aft from top of intake lip.
Datum from Airbus AC 2-2, 2-7, 2-9, 2-12, 7-2 and three-view DXF.
The smaller details and internal shapes are for illustration, not manufacture.
"""
from pathlib import Path
from math import sin, cos, pi, tau, sqrt, radians, copysign, exp, atan2
import bpy
from mathutils import Vector as V, Matrix
try:
    from .section import Spline, surface, clamp, mix, trans
    from .foils import wing, chord
except ImportError:
    from section import Spline, surface, clamp, mix, trans
    from foils import wing, chord

ASSETS = Path(__file__).resolve().parents[1]/'assets/machinery'
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
O=V((0,0,0))
PALETTE={
    'Porcelain':('f2f4f6',.245,0), 'Pearl':('e5e8ec',.29,.04),
    'Primer':('c3c6c5',.34,.21), 'Ink':('001b41',.32,0),
    'Red':('ae2328',.32,.08), 'Yellow':('ffb424',.35,.2),
    'Joint':('5a6062',.55,.23), 'Seal':('252932',.56,.05),
    'Intake':('c7cace',.26,.86), 'Inlet liner':('717478',.44,.55),
    'Acoustic':('4b4c4e',.51,.44), 'Silver':('bbc1c4',.28,.8),
    'Chrome':('d7dce0',.145,.98), 'Titanium':('94999f',.36,.91),
    'Rotor':('62656c',.395,.80), 'Wear':('a2a3a5',.34,.83),
    'Stator':('424648',.48,.67), 'Carbon':('191b20',.39,.14),
    'Spinner':('202227',.31,.29), 'Spiral':('faf8ed',.32,.04),
    'Hot section':('544f4d',.41,.84), 'Bronze':('978570',.41,.79),
    'Inconel':('736b65',.38,.8), 'Jet':('393b40',.53,.62),
    'Void':('101116',.67,.04), 'Graphite':('37363a',.51,.19),
    'Tyre':('262628',.64,.015), 'Tread':('313133',.74,.01),
    'Rubber':('1a1b1d',.7,0), 'Casting':('c7c8c4',.36,.33),
    'Wheel':('dadcd9',.285,.24), 'Brake':('645e5b',.52,.62),
    'Steel':('82827f',.34,.74), 'Zinc':('978569',.32,.69),
    'Hose':('1e2226',.46,.1), 'Braid':('666764',.49,.61),
    'Glass':('c5d2d7',.12,.66), 'Bulb':('fff0cd',.16,.19),
}
MATS={}
def material(k):
    if k in MATS:return MATS[k]
    decal=k.startswith('@')
    h,r,m=PALETTE['Tyre' if k in ('@brand','@main','@nose','@air','@radial') else 'Porcelain'] if decal else PALETTE[k]
    def lin(i):
        c=int(h[i:i+2],16)/255
        return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
    rgba=tuple(lin(i) for i in [0,2,4])+(1,)
    mat=bpy.data.materials.new('A380 • '+k)
    mat.diffuse_color=rgba; mat.metallic=m;mat.roughness=r
    mat.use_nodes=True
    nodes=mat.node_tree.nodes; link=mat.node_tree.links.new
    shader=nodes.get('Principled BSDF');p=shader.inputs
    p['Base Color'].default_value=rgba;p['Metallic'].default_value=m;p['Roughness'].default_value=r
    if k in ('Porcelain','Ink','Pearl','Spinner','Red'):
        p['Coat Weight'].default_value=.22;p['Coat Roughness'].default_value=.21
    if k=='Bulb':
        p['Emission Color'].default_value=rgba;p['Emission Strength'].default_value=.27
    if decal:
        n=nodes.new('ShaderNodeTexImage');n.location=(-420,240)
        n.image=bpy.data.images.load(str(ASSETS/(k[1:]+'.png')),check_existing=True)
        n.extension='CLIP';link(n.outputs['Color'],p['Base Color']);link(n.outputs['Alpha'],p['Alpha'])
    if k in ('Tyre','Tread','Inlet liner','Acoustic','Hot section','Jet','Brake','Casting','Inconel','Rotor','Intake','Bronze'):
        c=nodes.new('ShaderNodeTexCoord'); c.location=(-820,200)
        n=nodes.new('ShaderNodeTexNoise'); n.location=(-630,200)
        link(c.outputs['Object'],n.inputs['Vector'])
        n.inputs['Scale'].default_value= 210 if k in ('Tyre','Tread','Casting') else 44 if k in ('Jet','Hot section','Inconel') else 125
        n.inputs['Detail'].default_value=3
        b=nodes.new('ShaderNodeBump');b.location=(-220,-160)
        b.inputs['Strength'].default_value=.22 if k in ('Tread','Tyre','Acoustic','Inlet liner') else .09
        b.inputs['Distance'].default_value=.001 if k not in ('Intake','Rotor') else .00023
        link(n.outputs['Fac'],b.inputs['Height']);link(b.outputs['Normal'],p['Normal'])
        a=nodes.new('ShaderNodeMapRange');a.location=(-360,260)
        a.inputs['To Min'].default_value=r-.11;a.inputs['To Max'].default_value=r+.11
        link(n.outputs['Fac'],a.inputs[0]);link(a.outputs[0],p['Roughness'])
    MATS[k]=mat
    return mat

def collection(name,parent=None):
    c=bpy.data.collections.new(name)
    (parent if parent is not None else bpy.context.scene.collection).children.link(c)
    return c
def instance(data,name,c,position=O,rotation=None):
    obj=bpy.data.objects.new(name,data);c.objects.link(obj)
    if rotation is not None:obj.rotation_euler=rotation.to_euler()
    obj.location=position
    return obj

def basis(d):
    w=V(d).normalized();u=(Z if abs(w.z)<.87 else X).cross(w).normalized()
    return u,w.cross(u)
def interpolate(points):
    return Spline(*zip(*points))
def circular(x,r,a):return V((x,r*cos(a),r*sin(a)))
def circle(n):return [tau*i/n for i in range(n)]
def catmull(points,n=6):
    p=list(map(V,points));p=[p[0],*p,p[-1]];result=[]
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        for i in range(n):
            t=i/n;result.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d))))
    return result+[p[-1]]

class Parts:
    """Combine milled parts and fasteners by subassembly, preserving material slots."""
    def __init__(self):
        self.v=[];self.f=[];self.m=[];self.s=[];self.uv=[];self.keys={}
    def row(self,pts):
        i=len(self.v);self.v.extend(tuple(p) for p in pts);return list(range(i,len(self.v)))
    def face(self,ids,k,s=True):
        self.f.append(ids);self.m.append(self.keys.setdefault(k,len(self.keys)));self.s.append(s)
    def join(self,a,b,k,closed=True,s=True,rev=False):
        for i in range(len(a) if closed else len(a)-1):
            j=(i+1)%len(a);ids=(a[i],a[j],b[j],b[i])
            self.face(ids[::-1] if rev else ids,k,s)
    def rows(self,rows,k,closed=True,s=True,cap=False,rev=False):
        first=last=None
        for i,pts in enumerate(rows):
            row=self.row(pts)
            if last is not None:self.join(last,row,k[i-1] if isinstance(k,list) else k,closed,s,rev)
            else:first=row
            last=row
        if cap:
            self.face(first if rev else first[::-1],k[0] if isinstance(k,list) else k,False)
            self.face(last[::-1] if rev else last,k[-1] if isinstance(k,list) else k,False)
    def turn(self,profile,k,n=96,fn=circular,rev=False):
        angles=circle(n)
        self.rows(([fn(x,r,a) for a in angles] for x,r in profile),k,rev=rev)
    def ring(self,x,r,t,k,n=80,m=8,fn=circular):
        self.turn([(x-t*cos(a),r+t*sin(a)) for a in circle(m)+[tau]],k,n,fn)
    def rod(self,a,b,r,k,n=20,end=None,edge=0):
        a,b=V(a),V(b);d=b-a
        if d.length<.00003:return
        u,v=basis(d);dirs=[u*cos(t)+v*sin(t) for t in circle(n)]
        e=r if end is None else end
        h=min(edge,d.length*.28,r*.48,e*.48)
        pts=[(a,r),(b,e)] if not h else [(a,r-h),(a+d.normalized()*h,r),(b-d.normalized()*h,e),(b,e-h)]
        self.rows(([c+q*rad for q in dirs] for c,rad in pts),k,s=n>8,cap=True)
    def hose(self,pts,r,k='Hose',n=9,sub=5,loop=False):
        pts=catmull(pts,sub) if sub else list(map(V,pts))
        rings=[];u=None;angles=circle(n)
        for i,p in enumerate(pts):
            d=(pts[min(len(pts)-1,i+1)]-pts[max(i-1,0)])
            if d.length<1e-6:continue
            d.normalize()
            if u is None:u=basis(d)[0]
            v=d.cross(u).normalized();u=v.cross(d)
            rings.append([p+r*(u*cos(t)+v*sin(t)) for t in angles])
        if loop:rings.append(rings[0])
        self.rows(rings,k)
    def box(self,p,size,k,rot=None,edge=0):
        p=V(p);x,y,z=(v/2 for v in size);edge=min(x*.7,y*.7,z*.7,edge)
        def local(a,b,c):
            q=V((a,b,c));return p+(q if rot is None else rot@q)
        if edge:
            def corners(t):
                return [(sx*(x-edge+(edge-t)*cos(a)),sy*(y-edge+(edge-t)*sin(a))) for sx,sy in ((1,1),(-1,1),(-1,-1),(1,-1)) for a in ([0,pi/4,pi/2] if sx*sy>0 else [pi/2,pi/4,0])]
            self.rows([[local(a,b,c) for a,b in corners(t)] for c,t in ((-z,edge*.78),(-z+edge,0),(z-edge,0),(z,edge*.78))],k,s=False,cap=True)
        else:self.rows([[local(a,b,c) for a,b in ((x,y),(-x,y),(-x,-y),(x,-y))] for c in (-z,z)],k,s=False,cap=True)
    def bolt(self,p,d,r=.015,k='Steel',washer=True):
        p=V(p);d=V(d).normalized()*r
        if washer:self.rod(p-d*.06,p+d*.22,r*1.28,'Titanium',12)
        self.rod(p+d*.16,p+d*.85,r,k,6)
    def patch(self,name,fn,nx=10,ny=6):
        for j in range(ny+1):
            now=self.row(fn(i/nx,j/ny) for i in range(nx+1))
            if j:
                self.join(prev,now,'@'+name,False)
                for i in range(nx):self.uv.extend([(i/nx,(j-1)/ny),((i+1)/nx,(j-1)/ny),((i+1)/nx,j/ny),(i/nx,j/ny)])
            prev=now
    def mesh(self,name):
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.f)
        for k in self.keys:me.materials.append(material(k))
        me.polygons.foreach_set('material_index',self.m);me.polygons.foreach_set('use_smooth',self.s)
        if self.uv:
            assert len(me.loops)==len(self.uv)
            me.uv_layers.new(name='Screen print').data.foreach_set('uv',[x for pair in self.uv for x in pair])
        me.update()
        return me

# Off-axis mouth: the upper rim leads the lower rim by .33 m. Transition to
# a circular fan case and a shallow boat tail, per Airbus drawing 2-12 Fig 009.
_cowl=interpolate([(.175,1.688),(.192,1.728),(.245,1.762),(.37,1.799),(.62,1.842),
                   (1.0,1.883),(1.63,1.918),(2.27,1.936),(2.74,1.94),(3.4,1.927),
                   (3.81,1.906),(4.45,1.86),(5.16,1.773),(5.84,1.663),(6.20,1.595)])
def mouth(x,r,a):
    return V((x-.193*(1-trans(.3,1.64,x))*sin(a),r*cos(a),r*sin(a)-.038*trans(.22,1.7,x)))
def skin(x,a,h=0):return mouth(x,_cowl(x)+h,a)
def span(a,b,n):return [mix(a,b,i/n) for i in range(n+1)]
def scallop(g,x,a,w,h,k='Joint',height=.002,rad=.0025,s=1):
    g.hose([skin(x+w*.5*copysign(abs(cos(t))**.35,cos(t)),a+s*h*.265*copysign(abs(sin(t))**.35,sin(t)),height) for t in circle(36)],rad,k,7,0,True)

def nacelle(refit=False):
    g=Parts()
    lip=[(.379,1.531),(.316,1.538),(.258,1.549),(.218,1.563),(.191,1.584),(.174,1.607),(.167,1.634),(.168,1.663),(.175,1.688),(.192,1.728),(.213,1.747),(.245,1.762),(.30,1.781),(.37,1.799),(.44,_cowl(.44))]
    g.turn(lip,'Intake',192,mouth)
    g.turn([(.444,_cowl(.444)),(.44,_cowl(.44))],'Joint',192,mouth,True)
    g.turn([(x,_cowl(x)) for x in span(.444,1.63,20)],'Porcelain',192,mouth)
    g.turn([(.379,1.531),(.437,1.525),(.59,1.509),(.88,1.491),(1.17,1.484),(1.32,1.483)],['Intake','Inlet liner','Inlet liner','Acoustic','Acoustic'],192,mouth,True)
    for x,r in [(.435,1.525),(.59,1.509),(.88,1.491),(1.28,1.483)]:g.ring(x,r,.003,'Joint',144,6,mouth)
    for a in circle(16):
        g.hose([mouth(x,r-.001,a) for x,r in ((.44,1.524),(.59,1.509),(.88,1.491),(1.28,1.483))],.0024,'Titanium',6,0)
    for a in circle(128):
        p=skin(.477,a,.001);d=circular(0,1,a)
        g.rod(p-d*.002,p+d*.0014,.0055,'Titanium',8)
    # Upper duct sensor with an insulated feed-through and flush bezel.
    a=1.332;radial=circular(0,1,a);p=mouth(.935,1.494,a)
    g.rod(p+radial*.018,p-radial*.008,.032,'Titanium',24,.029,.003)
    g.rod(p-radial*.007,p-radial*.021,.021,'Seal',16)
    g.rod(p-radial*.014,p-radial*.125,.009,'Silver',16,.0065)
    g.rod(p-radial*.121-X*.015,p-radial*.121+X*.012,.007,'Chrome',16)
    for t in circle(92):
        v=circular(0,1,t)
        p=mouth(1.284,1.482,t)
        g.rod(p+v*.003,p-v*.002,.0072,'Titanium',9)
    yield '01  Intake • anti-ice lip and acoustic panels',g
    g=Parts()
    for x0,x1,k in [(1.63,3.81,'Porcelain'),(3.81,5.83,'Porcelain'),(5.83,6.182,'Pearl')]:
        g.turn([(x,_cowl(x)) for x in span(x0,x1,30)],k,192,mouth)
    g.turn([(6.182,_cowl(6.182)),(6.197,1.595),(6.205,1.585),(6.204,1.571),(6.198,1.565),(6.17,1.56)],'Titanium',192,mouth)
    for x in [1.63,3.81,5.83]:
        g.ring(x,_cowl(x)-.0007,.0053 if x<5 else .0033,'Joint',192,8,mouth)
    for a in (pi/2,1.5*pi):
        for delta in (-.023,.023):
            g.hose([skin(x,a+delta) for x in span(1.63,6.18,45)],.004,'Joint',8,0)
    for x in (1.72,2.1,2.56,3.08,3.62,3.94,4.35,5.14,5.67,6.0):
        g.box(skin(x,-pi/2,.006),(.086,.145,.022),'Titanium',edge=.008)
        g.box(skin(x,-pi/2,.018),(.055,.108,.012),'Seal',edge=.004)
        g.box(skin(x,-pi/2,.024),(.038,.081,.009),'Primer')
    yield '02  Fan cowls • seams and latch set',g
    g=Parts()
    passage=[(6.17,1.56),(6.0,1.551),(5.82,1.545),(5.2,1.537),(4.6,1.542),(3.82,1.55),(3.27,1.55)]
    if refit:passage.extend([(3.126,1.530),(2.895,1.509)])
    else:passage.extend([(2.51,1.51),(2.0,1.486),(1.32,1.483)])
    g.turn(passage,['Titanium','Jet','Jet','Stator','Stator','Acoustic','Acoustic','Stator','Rotor'][:len(passage)-1],144,mouth)
    for a in circle(24):
        g.hose([mouth(x,r-.002,a) for x,r in ((3.82,1.55),(4.6,1.542),(5.2,1.537),(5.82,1.545),(6.15,1.56))],.004,'Jet',7,0)
    for x,r in [(2.50,1.51),(3.82,1.55),(5.82,1.545),(6.04,1.553)]:
        if not refit or x>2.9:g.ring(x,r,.006,'Seal',144,7,mouth)
    yield '03  Bypass duct • thrust links',g

def markings():
    g,t=Parts(),Parts()
    for s in (-1,1):
        a0=pi if s<0 else 0
        def pos(x,h,d=0):return skin(x,a0+s*h,d)
        def label(name,x,h,w,l,d=.003):
            t.patch(name,lambda u,v: pos(x-s*(u-.5)*w,h+(v-.5)*l/_cowl(x),d))
        # Narrow intake danger stripe, mirrored arrows, cowl access panels and fasteners.
        for lo,hi in ((-.95,-.64),(-.58,.26)):
            g.rows([[pos(x,h,.0017) for h in span(lo,hi,66)] for x in (1.415,1.435)],'Red',False,rev=s<0)
        label('danger' if s<0 else 'danger-right',1.154,-.292,.404,.119)
        label('warning',1.425,-.61,.222,.074)
        label('service',2.296,-.766,.151,.041)
        for x,h,w,l,n in [(2.67,.17,.48,.45,'oil'),(2.62,-.51,.255,.164,'open'),(4.86,-.173,.276,.218,'hyd'),(3.42,-.97,.298,.137,'lock')]:
            scallop(g,x,a0+s*h,w,l,'Joint',.0009,.003,s)
            label(n,x,h,w*.66,w*.171)
            for i in (-1,1):
                for j in (-1,1):
                    p=pos(x+i*w*.397,h+j*l*.192,.0018);d=pos(x,h,.1)-pos(x,h)
                    g.rod(p-d*.02,p+d*.022,.006,'Titanium',8)
            p=pos(x+.139*w,h-.147*l,.005)
            g.rod(p,p+(p-pos(x+.139*w,h-.147*l,-.01))*.2,.018,'Seal',16)
        for h in (1.135,-1.15):
            g.hose([pos(x,h,.0008) for x in span(.455,1.63,22)],.0024,'Joint',6,0)
        for x in (.47,1.58,3.876,5.79):
            for h in span(-1.37,1.36,44):
                p=pos(x,h,.001);q=pos(x,h,.0026)
                g.rod(p,q,.005,'Steel',8)
        a=a0-s*.99
        for i in range(7):
            x=3.112+.04*i; g.hose([skin(x,a-.063,.003),skin(x+.018,a+.063,.003)],.014,'Seal',10,0)
        for a in [a0-.76,a0+.73]:
            g.hose([mouth(x,r,a) for x,r in [(.316,1.539),(.258,1.55),(.191,1.585),(.166,1.634),(.174,1.689),(.192,1.729),(.245,1.763),(.37,1.80),(.44,_cowl(.44)+.001)]],.0023,'Joint',6,2)
    for i in range(5):
        a=1.5*pi+(i-2)*.054
        g.rod(skin(.544,a),skin(.544,a,.005),.026,'Void',12)
    g.rows([[skin(x,a,.0016) for a in span(1.5*pi-.294,1.5*pi+.294,22)] for x in span(.465,1.618,20)],'Primer',False)
    yield '04  Latches • drains • NACA vents',g
    yield '05  Danger lines • servicing legends',t

def stage(g,x,r0,r1,count,dx,arc,k,phase=0,fan=False):
    # Each airfoil has a pressure and suction surface, rounded nose and fine
    # trailing edge. Stagger, axial sweep and circumferential sweep vary along span.
    length=28 if fan else 4
    samples=16 if fan else 4
    fr=[.5-.5*cos(pi*i/samples) for i in range(samples+1)]
    chordwise=[(u,1) for u in fr]+[(u,-1) for u in fr[-2:0:-1]]
    for i in range(count):
        a0=tau*i/count+phase
        rings=[]
        for j in range(length+1):
            t=j/length;r=mix(r0,r1,t)
            if fan:
                le=x+.085*sin(pi*t)-.047*sin(2*pi*t)+.024*t
                axial=dx*(1-.39*t+.097*sin(pi*t))
                twist=.257+.081*t+.029*sin(pi*t)
                shift=.046+.052*sin(t*2.18*pi)-.051*t+.038*t**3
                thick=.022*(1-.67*t); bow=.056*(1-.35*t)
            else:
                le=x+dx*.27*t*t; axial=dx; twist=arc*tau/count;shift=twist*(t-.5)*.23
                thick=min(dx*.1,(r0+r1)*.27/count);bow=twist*.19
            pts=[]
            for u,side in chordwise:
                f=4*sqrt(max(0,u))*(1-u)*.65
                offset=side*thick*f
                a=a0+shift+twist*u+bow*sin(pi*u)+offset/r
                pts.append(circular(le+axial*u-offset*twist*r/max(.025,axial),r,a))
            rings.append(pts)
        if fan:
            faces=['Wear' if u<.003 or (u<.01 and side<0) else k for u,side in chordwise]
            for j,row in enumerate(rings):
                row=g.row(row)
                if j:
                    for m,mat in enumerate(faces):
                        h=(m+1)%len(row);g.face((prev[m],prev[h],row[h],row[m]),mat)
                else:g.face(row[::-1],k,False)
                prev=row
            g.face(row,'Wear',False)
        else:g.rows(rings,k,cap=True)
def fan_parts():
    g=Parts()
    stage(g,1.433,.403,1.475,24,.495,1,'Rotor',fan=True)
    yield '06  LP fan • 24 swept titanium airfoils • Ø 2950',g
    g=Parts()
    g.turn([(1.28,.362),(1.37,.406),(1.45,.426),(1.67,.441),(1.96,.415),(2.09,.361)],'Silver',120)
    for a in circle(24):
        g.hose([circular(1.367,.406,a),circular(1.454,.426,a+.025),circular(1.66,.443,a+.14)],.0023,'Seal',6,2)
    profile=interpolate([(.641,.013),(.661,.035),(.745,.079),(.93,.18),(1.118,.278),(1.26,.345),(1.307,.366),(1.368,.387)])
    g.turn([(x,profile(x)) for x in span(.641,1.368,45)],'Spinner',144)
    g.turn([(.634,.0002),(.636,.01),(.642,.016),(.671,.041),(.718,.066)],'Titanium',72)
    g.ring(1.258,.345,.0035,'Seal',120)
    # White helical paint on the cone, adjusted for projected stripe width.
    g.rows([[circular(x,profile(x)+.0016,pi*.21+t*tau*1.72) for x in [mix(.731,1.20,t)-.028,mix(.731,1.20,t)+.028]] for t in span(0,1,240)],'Spiral',False,rev=True)
    for a in circle(8):
        v=circular(0,1,a)
        p=circular(1.315,.371,a);d=(v-X*.47).normalized()
        g.rod(p-d*.007,p+d*.003,.027,'Titanium',16)
        g.bolt(p+d*.002,d,.011,'Silver',False)
    yield '07  Spinner • lightning cap and helical paint',g
    g=Parts()
    stage(g,2.095,.61,1.515,46,.265,-.71,'Stator')
    stage(g,2.48,.72,1.513,12,.442,.17,'Rotor')
    g.turn([(2.038,.68),(2.045,.662),(2.106,.655),(2.29,.666),(2.53,.70),(2.72,.736)],'Stator',96,rev=True)
    yield '08  Outlet guide vanes and twelve structural struts',g

def exhaust(refit=False):
    g=Parts()
    # Splitter, bypass fairing and insulated hot nozzle; clear annulus down
    # to the LP turbine, not a closed disk behind the cone.
    tail=[(3.55,.877),(4.33,.89),(4.95,.927),(5.38,1.003),(5.78,1.045),(6.12,1.035),(6.36,.986),(6.54,.934)]
    if refit:
        g.turn([(2.994,.786),(3.073,.817),(3.214,.842)]+tail,['Rotor']*3+['Stator']*3+['Jet']*4,144)
    else:
        g.turn([(2.08,.647),(2.037,.651),(2.016,.662),(2.025,.678),(2.076,.699),(2.32,.741),(2.54,.793),(2.93,.84)]+tail,['Titanium']*5+['Rotor']*3+['Stator']*3+['Jet']*4,144)
    for x,r in [(2.36,.755),(3.35,.862 if refit else .869),(4.43,.897),(5.88,1.046),(6.29,1.004)]:
        if not refit or x>3.:g.ring(x,r,.008,'Hot section',128)
    g.turn([(6.34,.97),(6.448,.967),(6.55,.944),(6.57,.932),(6.575,.881),(6.614,.891),(6.87,.823),(6.94,.803),(6.949,.792),(6.947,.771),(6.903,.776),(6.71,.784),(6.46,.799),(6.18 if refit else 6.12,.813),(6.1195,.808) if refit else (5.83,.819)],
           ['Inconel','Inconel','Bronze','Hot section','Jet','Bronze','Inconel','Titanium','Bronze','Hot section','Jet','Jet','Jet','Jet'],144)
    for x,r in [(6.468,.965),(6.606,.889),(6.88,.821),(6.935,.804)]:
        g.ring(x,r,.006,'Hot section',144)
    for a in circle(48):
        g.bolt(circular(6.574,.904,a),X,.009,'Inconel',False)
        if int(round(a/tau*48))%4==0:
            g.hose([circular(6.617,.891,a),circular(6.869,.823,a)],.0035,'Hot section',6,0)
    yield '09  Core fairing and primary nozzle',g
    g=Parts()
    collar=[(6.1195,.197),(6.1195,.244),(6.144,.277),(6.121,.427),(6.123,.443),(6.27,.546)] if refit else [(5.40,.305),(5.87,.39),(6.08,.454),(6.27,.546)]
    g.turn(collar+[(6.53,.586),(6.76,.604),(6.948,.592),(7.043,.568),(7.582,.364),(8.335,.073),(8.376,.057),(8.383,.046),(8.38,.038),(8.323,.039),(8.32,.001)],['Jet']*len(collar)+['Hot section','Jet','Hot section','Jet','Jet','Hot section','Inconel','Hot section','Void','Void'],144)
    for x,r in [(6.77,.605),(7.04,.57),(7.58,.364),(8.32,.079)]:g.ring(x,r,.004,'Hot section',144)
    for a in circle(16):
        g.hose([circular(x,r,a) for x,r in [(7.04,.57),(7.58,.365),(8.335,.073)]],.0018,'Hot section',6,0)
    yield '10  Exhaust plug • tapered tail cone',g
    g=Parts()
    for a in circle(11):
        u=circular(0,1,a)
        g.rod(X*6.113+u*.425,X*6.212+u*.822,.036,'Hot section',10,.024)
    yield '09  Rear bearing supports',g

def powerplant():
    g=Parts()
    for a,b,r,k in [(1.48,5.89,.081,'Steel'),(1.86,5.19,.114,'Inconel'),(2.95,4.81,.145,'Bronze')]:
        g.rod(X*a,X*b,r,k,64,edge=.008)
    g.turn([(1.86,.367),(2.0,.366),(2.31,.298),(2.96,.354),(3.13,.37),(3.31,.314),(3.8,.296),(4.12,.29),(4.55,.26),(4.76,.252),(5.22,.294),(5.84,.351)],'Titanium',80)
    for a in circle(20):
        u=circular(0,1,a)
        g.rod(X*4.01+u*.343,X*4.19+u*.395,.047,'Inconel',14,.095)
        g.rod(X*4.19+u*.395,X*4.555+u*.362,.095,'Bronze',14,.06)
        g.rod(X*4.04+u*.351,X*4.008+u*.468,.019,'Steel',10)
    for x,r in [(4.131,.458),(4.244,.49),(4.44,.45)]:
        g.ring(x,r,.014,'Inconel',80,6)
    for a in circle(20):
        u=circular(0,1,a)
        g.rod(u*.348+X*3.97,u*.458+X*4.186,.017,'Bronze',10)
        g.bolt(u*.448+X*4.237,u,.017,'Inconel')
    yield '11  Three concentric spools • annular combustor',g
    for name,start,end,n,ri,rj,ro,rp,direction,count in [
            ('12  IP compressor • eight stages',2.30,3.15,8,.296,.351,.652,.513,1,28),
            ('13  HP compressor • six stages',3.29,3.945,6,.30,.286,.478,.428,-1,36),
            ('14  HP turbine',4.634,4.77,1,.25,.25,.45,.45,-1,39),
            ('15  IP turbine',4.827,4.969,1,.25,.27,.54,.56,1,40),
            ('16  LP turbine • five stages',5.04,5.93,5,.254,.339,.602,.841,1,46)]:
        g=Parts()
        for i in range(n):
            t=i/max(1,n-1);x=mix(start,end,i/n);r=mix(ri,rj,t);R=mix(ro,rp,t);length=(end-start)/n
            g.ring(x,r,.012,'Bronze',64,6)
            stage(g,x,r,R,count+i,length*.40,direction*.9,'Titanium',.14*i)
            stage(g,x+length*.53,r+.005,R,count+i+5,length*.34,-direction*.85,'Inconel',.3*i)
        yield name,g
    g=Parts()
    for x,r in [(2.63,1.562),(2.79,1.563),(3.48,1.593),(3.62,1.593)]:
        g.ring(x,r,.022,'Steel',96)
    for i in range(18):
        a=i*tau/18;u=circular(0,1,a)
        rot=Matrix.Rotation(a,3,'X')
        g.box(u*1.642+X*(2.88+.12*sin(2*a)),(.33,.145,.29),'Steel' if i%4 else 'Bronze',rot,.021)
        g.rod(u*1.69+X*3.145,u*1.69+X*3.49,.072,'Titanium',16,edge=.01)
        for j in range(2):
            g.hose([circular(2.44,1.59,a+j*.038),circular(2.61,1.74,a+j*.038),circular(2.75,1.731,a+.076+j*.038),circular(3.06,1.73,a+.076+j*.038),circular(3.27,1.68,a+.16+j*.038),circular(3.57,1.625,a+.25+j*.038)],.009,'Braid' if j else 'Bronze',8,3)
    g.box((2.933,0,-1.746),(.74,.864,.196),'Steel',edge=.062)
    for y in (-.24,0,.24):g.rod((2.526,y,-1.701),(2.33,y,-1.698),.109,'Titanium',16,edge=.015)
    yield '17  Accessory drive • fan case equipment and harnesses',g
    g=Parts()
    shell=[(2.26,.682),(2.62,.633),(3.01,.57),(3.20,.558),(3.39,.517),(3.91,.488),(4.55,.516),(4.75,.565),(5.03,.638),(5.25,.737),(5.62,.851),(5.85,.873)]
    g.turn(shell,'Hot section',96)
    for x,r in shell:
        g.ring(x,r,.016,'Inconel',80,6)
    for a in circle(14):
        g.hose([circular(x,r+.021,a+.091*sin(2*x)) for x,r in shell],.014,'Bronze',8,3)
    g.turn([(1.31,1.515),(1.45,1.533),(1.935,1.535),(2.115,1.557),(2.84,1.584),(3.674,1.617)],'Rotor',128)
    for x,r in [(1.37,1.527),(1.97,1.535),(2.12,1.56),(2.83,1.583),(3.53,1.61)]:
        g.ring(x,r,.027,'Silver',96,7)
    for a in circle(36):
        for x,r in [(1.371,1.54),(2.123,1.572),(3.532,1.631)]:
            g.bolt(circular(x,r,a),circular(0,1,a),.012,'Steel',False)
    yield '19  Fan containment • core casings, flanges and manifolds',g

def reverser():
    g=Parts()
    # Stowed translating sleeve. Cascade packs sit between the two duct walls.
    for a0 in circle(20):
        if abs(cos(a0))<.13:continue
        arcs=span(a0-.141,a0+.141,10)
        for j in range(10):
            x=3.925+j*.082
            g.rows([[circular(u,r,a) for a in arcs] for u,r in [(x,1.595),(x+.018,1.669),(x-.025,1.778)]],'Steel',False)
        for a in arcs[::5]:
            g.rod(circular(3.84,1.69,a),circular(4.745,1.69,a),.022,'Titanium',8)
        g.rod(circular(4.72,1.7,a0),circular(5.346,1.639,a0),.044,'Steel',14)
        g.rod(circular(5.345,1.639,a0),circular(5.61,1.585,a0),.023,'Chrome',14)
    for x in (4.021,4.114):
        g.ring(x,_cowl(x),.0035,'Joint',192,7,mouth)
    yield '18  Inboard only • reverser cascades and ram tracks',g

def strake(side):
    g=Parts()
    a=pi-.64 if side==1 else .64
    rows=[]
    for t in span(0,1,24):
        x=2.19+.954*t
        p=skin(x,a,-.013)+Z*(.083*t);u=circular(0,1,a)
        tip=p+u*(.025+.32*t**.68)-X*.029*t
        v=V((0,-sin(a),cos(a)))
        rows.append([p-v*.016,tip-v*.006,tip+v*.006,p+v*.016])
    g.rows(rows,'Porcelain',s=False,cap=True)
    return g

def fairing(y,outer):
    g=Parts();metal=Parts()
    sign=1 if y>0 else -1
    lead=chord(y)[0]; aft=4.37 if outer else 5.86
    # Lower keel rises behind the hot end, with nozzle-side thermal protection.
    top0=wing(lead,y)
    zoff=1.155 if outer else 0
    nose=-(3.26 if outer else 2.98)
    lower=interpolate([(nose,4.77),(-2.01,4.535),(-1.11,4.01),(-.28,3.825),(.32,3.82),(1.05,3.771),(1.8,3.868),(2.66,4.18),(aft-.84,4.66),(aft,wing(lead+aft,y)-zoff-.03)])
    upper=interpolate([(nose,5.021+zoff),(-2.77 if not outer else -3.05,5.16+zoff),(-2.,5.434+zoff),(-1.02,top0-.17),(-.22,top0-.035),(.12,top0+.006),(.4,wing(lead+.4,y)+.176),(1.38,wing(lead+1.38,y)+.158),(aft,wing(lead+aft,y)+.10)])
    width=interpolate([(nose,.032),(nose+.16,.223),(-2.21,.303),(-1.46,.325),(-.58,.385),(-.08,.424),(.36,.43),(.837,.411),(1.97,.341),(aft-.85,.174),(aft,.032)])
    def p(q,a,bias=0):
        w=width(q);x=lead+q;v=(1+copysign(abs(sin(a))**.595,sin(a)))/2
        u=copysign(abs(cos(a))**.615,cos(a))
        s=trans(nose,-.35,q)
        yy=y+sign*((q-.05)*(.043 if outer else .027)*(1-s)+u*(w*(.74+.26*v)+bias))
        xx=x+(chord(yy)[0]-lead)*trans(-2.33,-.28,q)*(1-trans(.35,2.1,q))*v
        top=upper(q)+(wing(chord(yy)[0],yy)-top0)*s*(1-trans(.4,1.25,q))
        if q>.08:top=mix(top,wing(xx,yy)+.131,trans(.08,.83,q))
        bottom=lower(q)+zoff
        if q>aft-.83:bottom=mix(bottom,wing(xx,yy)-.018,trans(aft-.83,aft,q))
        return V((xx,yy,mix(bottom,top,v)))
    qs=sorted(set(span(nose,aft,112)+[nose+.035,nose+.08,-.27,-.12,.03,.09,.16,aft-.06]))
    for i in range(48):
        a=tau*i/48
        g.rows([[p(q,a),p(q,a+tau/48)] for q in qs],['Inconel' if sin(a+.06)<-.81 and -.21<q<2.82 else 'Titanium' if (sin(a+.06)<-.73 and q>-.34) or (q>-.58 and sin(a)<.16 and q<1.6) else 'Pearl' if q>1.5 else 'Porcelain' for q in qs[:-1]],False,rev=sign<0)
    # Weld the repeated longitudinal rail vertices into one smooth loft.
    for q in (nose,aft):
        g.face(g.row([p(q,a) for a in circle(48)]),'Pearl',False)
    for q in (-2.244,-.915,-.251,.34,1.56,2.76,aft-.68):
        metal.hose([p(q,a,.001) for a in circle(60)],.0042,'Joint',7,0,True)
    for side in (-1,1):
        for a in ([0.,-.64] if side==1 else [pi,pi+.64]):
            metal.hose([p(q,a) for q in span(-.18,aft-.2,60)],.004,'Joint',7,0)
        for q in (.41,1.46,2.68):
            for a in span(-.94,.96,13):
                if side<0:a=pi-a
                metal.rod(p(q,a,-.002),p(q,a,.005),.007,'Steel',8)
        for q in span(-2.38,-.54,5):
            c=p(q,0 if side>0 else pi)
            c.z=(5.07 if not outer else 6.18)-.138*(q+2.35)
            metal.box(c+Z*.019,(.185,.123,.119),'Primer',edge=.022)
            metal.box(c-Z*.004,(.184,.139,.069),'Titanium',edge=.015)
            metal.rod(c-X*.132,c+X*.132,.041,'Silver',16,edge=.008)
            for k in (-1,1):metal.bolt(c+X*.132*k,X*k,.016,'Steel',False)
    return g,metal

ENGINES=[(1,29.94,-25.43,4.504,2.40,-2.36),(2,22.23,-14.625,3.231,1.01,-1.47),
         (3,22.23,14.625,3.231,1.01,1.47),(4,29.94,25.43,4.504,2.40,2.36)]
def engines(root):
    store=[]
    for gen,offset,onlyinner in [(nacelle,0,False),(markings,0,False),(fan_parts,-.038,False),(exhaust,-.038,False),(powerplant,-.038,False),(reverser,0,True)]:
        for name,g in gen():store.append((name,g.mesh('Trent 970 • '+name),offset,onlyinner))
    fins={s:strake(s).mesh('Inboard chine '+str(s)) for s in (-1,1)}
    for number,x,y,z,pitch,yaw in ENGINES:
        side=1 if y>0 else -1; outer=number in (1,4)
        prefix='E'+str(number)+'  '
        eng=collection(prefix+'Rolls-Royce Trent 970 • '+('outboard' if outer else 'inboard'),root)
        cow=collection(prefix+'Nacelle',eng);fan=collection(prefix+'Fan module',eng)
        hot=collection(prefix+'Nozzle and bypass',eng);core=collection(prefix+'Core • three shafts',eng);pyl=collection(prefix+'Pylon',eng)
        rotation=Matrix.Rotation(radians(yaw),3,'Z')@Matrix.Rotation(radians(pitch),3,'Y')
        centre=V((x,y,z))
        for name,data,offset,onlyinner in store:
            if outer and onlyinner:continue
            i=int(name[:2])
            c=cow if i in (1,2,4,5,18) else fan if i in (6,7,8) else hot if i in (3,9,10) else core
            instance(data,prefix+name,c,centre+rotation@(Z*offset),rotation)
        instance(fins[side],prefix+'Inboard vortex chine',cow,centre,rotation)
        g,trim=fairing(side*(25.7 if outer else 14.8),outer)
        data=g.mesh(prefix+'Strut fairing')
        import bmesh
        bm=bmesh.new();bm.from_mesh(data);bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.0001)
        bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(data);bm.free();data.update()
        instance(data,prefix+'Wing junction fairing and thermal shield',pyl)
        instance(trim.mesh(prefix+'Pylon trim'),prefix+'Fasteners, hinges and joints',pyl)

# Loaded tyre profiles. The narrow circumferential rain channels are cut into
# the revolved cross-section, then the contact patch is compressed at Z = 0.
def wheelpoint(y,r,a):return V((r*cos(a),y,-r*sin(a)))
def tyre(nose,height):
    r=.635 if nose else .7;w=.2275 if nose else .265;bead=.302 if nose else .32
    def loaded(y,rad,a):
        q=wheelpoint(y,rad,a);z=q.z+height
        if z<.28:
            q.y*=1+.044*trans(.28,.023,z)
            # Compress the crown as a whole. Moving each groove point down to the
            # contact plane separately would flatten its bottom into the tread.
            depth=abs(y)/w
            ref=height-crown(depth)*sin(a)
            def compression(h):
                return max(0,h+.043)**2/.172-h if h<.043 else 0
            # Preserve a little of the radial depth at the shoulder too.
            # The raised moulding rings should stay round at the contact patch.
            lift=mix(compression(ref),compression(z),.932*trans(.715,.938,depth))
            q.z+=lift
        return q
    def crown(u):return r-.019*(u/.71)**2
    g,t=Parts(),Parts()
    side=[(.65,bead-.021),(.73,bead+.002),(.805,bead+.03),(.88,bead+.061),
          (.951,r-.189),(.985,r-.146),(1,r-.112),(.995,r-.09),(.962,r-.064),(.877,r-.041),(.80,r-.027),(.715,crown(.715))]
    section=[(-u*w,d) for u,d in side];mats=['Tyre']*(len(side)-1)
    def add(u,h,mat):
        section.append((u*w,crown(u)+h));mats.append(mat)
    for u in (-.523,-.177,.177,.523):
        for d,h,k in [(-.141,0,'Tread'),(-.051,0,'Tread'),(-.045,-.002,'Tread'),(-.031,-.018,'Rubber'),(-.022,-.021,'Rubber'),(.022,-.021,'Rubber'),(.031,-.018,'Rubber'),(.045,-.002,'Rubber'),(.051,0,'Tread'),(.14,0,'Tread')]:add(u+d,h,k)
    section.extend((u*w,d) for u,d in side[::-1]);mats.extend(['Tread']+['Tyre']*(len(side)-1))
    section.append(section[0]);mats.append('Rubber')
    g.turn(section,mats,144,loaded)
    for s in (-1,1):
        for u,rad in [(.808,bead+.031),(.878,bead+.061),(.932,r-.201),(.962,r-.179),(.997,r-.102),(.948,r-.06)]:
            g.ring(s*u*w,rad,.00235,'Rubber',120,5,loaded)
        def facepos(a,rad):
            # Piecewise-linear interpolation follows the tessellated sidewall.
            for (u,r0),(v,r1) in zip(side,side[1:]):
                if r0<=rad<=r1:return loaded(s*(mix(u,v,(rad-r0)/(r1-r0))*w+.0012),rad,a)
            return loaded(s*w,rad,a)
        for a,label,sweep,h in [(-pi/2,'brand',1.06,.049),(pi/2,'nose' if nose else 'main',.865,.033),(.038,'air',.433,.034),(pi,'radial',.798,.027)]:
            t.patch(label,lambda u,v:facepos(a-s*(u-.5)*sweep,r-.146+(v-.5)*h),30,8)
        for i in range(52):
            a=tau*i/52
            if abs(sin(a))<.47 or abs(sin(a))>.827:continue
            g.hose([facepos(a,r-.179),facepos(a+.013,r-.105)],.00125,'Graphite',5,0)
    return g,t

def hub(nose,braked=False):
    g=Parts();R=.302 if nose else .32
    rim=[(-.182,R-.029),(-.21,R-.011),(-.214,R+.003),(-.211,R+.013),(-.2,R+.019),(-.18,R+.019),(-.164,R-.002),(.164,R-.002),(.18,R+.019),(.2,R+.019),(.211,R+.013),(.214,R+.003),(.21,R-.011),(.194,R-.017),(.142,R-.025),(.101,R-.041),(.052,R-.067),(-.16,R-.067),(-.182,R-.029)]
    g.turn(rim,'Wheel',96,wheelpoint)
    for y,r,t,k in [(.196,R-.004,.003,'Titanium'),(.181,R-.019,.005,'Primer'),(.146,R-.025,.004,'Steel'),(.083,R-.063,.006,'Wheel'),(.163,.088,.006,'Casting')]:
        g.ring(y,r,t,k,80,7,wheelpoint)
    # Dished split wheel, countersunk pockets and through bolts.
    g.turn([(-.032,.071),(-.039,.247),(.053,.259),(.084,.246),(.095,.218),(.117,.162),(.137,.128),(.154,.114),(.166,.094),(.17,.067),(.16,.049),(.067,.043),(-.032,.071)],['Steel','Brake','Casting','Casting','Wheel','Wheel','Casting','Wheel','Silver','Silver','Steel','Steel'],96,wheelpoint)
    holes=10 if nose else (14 if braked else 16)
    for i,a in enumerate(circle(holes)):
        c=wheelpoint(.106,.195,a)
        # Countersunk cooling/lightening apertures and internal brake shadows.
        scale=.76 if not nose else .94
        g.rod(c-Y*.018,c+Y*.006,.039*scale,'Steel',18,.045*scale,edge=.003)
        g.rod(c+Y*.004,c+Y*.009,.036*scale,'Seal',18,.038*scale)
        g.rod(c+Y*.008,c+Y*.011,.029*scale,'Brake' if nose else 'Void',16)
        p=wheelpoint(.107,.223,a+pi/holes)
        g.rod(p-Y*.027,p+Y*.015,.0235,'Wheel',14,.021,edge=.0035)
        g.bolt(p+Y*.013,Y,.014,'Steel')
        p=wheelpoint(.141,.122,a)
        g.bolt(p,Y,.009,'Zinc')
    g.rod(Y*.15,Y*.202,.078,'Steel',36,.07,.008)
    g.rod(Y*.20,Y*.214,.067,'Wheel' if nose else 'Silver',36,.066,.005)
    g.rod(Y*.211,Y*.22,.027,'Titanium',28,.023,.002)
    for a in circle(6):g.bolt(wheelpoint(.214,.045,a),Y,.006,'Steel',False)
    if braked:
        # Ventilated carbon-brake carrier. The rear steerable pair has no brakes.
        g.turn([(.091,.243),(.115,.245),(.127,.223),(.138,.201),(.151,.167),(.163,.132),(.201,.114),(.23,.095),(.232,.003)],['Brake','Inconel','Brake','Steel','Brake','Titanium','Steel','Jet'],96,wheelpoint)
        for rad,y,t in [(.227,.124,.004),(.144,.16,.006),(.111,.207,.007),(.086,.231,.005)]:
            g.ring(y,rad,t,'Silver',84,6,wheelpoint)
        for a in circle(14):
            q=wheelpoint(.155,.172,a)
            g.rod(q-Y*.015,q+Y*.002,.020,'Graphite',14,.025)
            g.rod(q+Y*.001,q+Y*.003,.018,'Void',12)
            g.bolt(wheelpoint(.133,.217,a+pi/14),Y,.012,'Zinc')
            g.bolt(wheelpoint(.201,.119,a),Y,.009,'Steel',False)
        for a in circle(8):
            g.bolt(wheelpoint(.231,.078,a),Y,.008,'Silver',False)
        g.rod(Y*.23,Y*.241,.062,'Seal',28,edge=.003)
        g.rod(Y*.24,Y*.247,.034,'Inconel',24,edge=.002)
    elif not nose:
        g.rod(Y*.136,Y*.225,.116,'Casting',36,.098,.006)
        g.rod(Y*.222,Y*.236,.088,'Wheel',36,edge=.004)
        for a in circle(8):g.bolt(wheelpoint(.229,.095,a),Y,.006,'Steel',False)
    p=wheelpoint(.148,R-.034,2.1)
    g.rod(p,p+Y*.069,.011,'Zinc',12);g.rod(p+Y*.05,p+Y*.077,.013,'Seal',12)
    g.hose([p+Y*.053,p+Y*.062-X*.031,p+Y*.025-X*.052,p-X*.041],.0035,'Hose',6,4)
    for a in (-.41,2.05):
        p=wheelpoint(.211,R+.007,a);v=wheelpoint(0,1,a)
        g.rod(p-v*.014,p+v*.028,.005,'Red',8)
    return g
def brakes():
    g=Parts()
    g.rod(-Y*.34,Y*.018,.137,'Brake',48,edge=.009)
    for j in range(8):
        y=-.256+.026*j
        g.rod(Y*y,Y*(y+.017),.241,'Graphite',48,.241,.0015)
        g.rod(Y*(y+.017),Y*(y+.026),.226,'Hot section',48)
    g.rod(-Y*.289,-Y*.255,.221,'Brake',48,edge=.007)
    for a in circle(12):
        v=wheelpoint(0,.179,a)
        g.rod(v-Y*.354,v-Y*.267,.036,'Steel',12,.044,.005)
        g.bolt(v-Y*.352,-Y,.014,'Bronze')
        g.rod(v*1.308-Y*.26,v*1.308-Y*.054,.017,'Steel',8)
    g.ring(-.351,.176,.007,'Bronze',64,7,wheelpoint)
    return g
def wheel_library():
    lib={}
    for kind,h in [('NLG',.572),('WLG',.5913),('BLG',.6048)]:
        g,t=tyre(kind=='NLG',h)
        lib[kind]=[g.mesh(kind+' • radial casing and grooves'),t.mesh(kind+' • sidewall moulds')]
    lib['hub']=[hub(k).mesh(('Nose' if k else 'Main')+' • wheel and axle cap') for k in (False,True)]
    lib['carrier']=hub(False,True).mesh('Main • ventilated hub')
    lib['brake']=brakes().mesh('Brake pack • rotors and piston housings')
    return lib
def add_wheel(lib,parent,kind,x,y,h,s,j):
    name=parent.name.split(' ')[0]+' '+str(j).zfill(2)+(' L' if s<0 else ' R')
    c=collection(name+' • wheel',parent);p=V((x,y,h))
    rot=Matrix.Rotation(pi if s<0 else 0,3,'Z')
    braked=kind!='NLG' and (kind!='BLG' or j<3)
    hubdata=lib['carrier'] if braked else lib['hub'][int(kind=='NLG')]
    for data,desc in zip(lib[kind]+[hubdata],('Tyre • loaded','Moulded legends','Split rim • flange and filler')):
        if 'Split rim' in desc:rot=rot@Matrix.Rotation((j*.98+x*.42)*s,3,'Y')
        instance(data,name+'  '+desc,c,p,rot)
    if braked:instance(lib['brake'],name+'  Carbon discs',c,p,rot)

def pin(g,p,d,width,r):
    p=V(p);d=V(d).normalized();g.rod(p-d*width,p+d*width,r,'Casting',24,edge=.006)
    for s in (-1,1):
        a=p+d*width*s
        g.rod(a,a+d*.012*s,r*.8,'Titanium',20,edge=.003)
        g.bolt(a+d*.012*s,d*s,r*.45,'Steel',False)
def actuator(g,a,b,r=.06):
    a=V(a);b=V(b);d=b-a
    g.rod(a,a+.648*d,r,'Casting',24,r*.91,.005)
    g.rod(a+.64*d,b,r*.63,'Chrome',24)
    for t,k in [(.096,'Titanium'),(.55,'Steel'),(.641,'Titanium'),(.913,'Casting')]:
        g.rod(a+d*t,a+d*t+d.normalized()*.027,r*(1.09 if t<.7 else .77),k,20,edge=.003)
def link(g,p,q,w,h,axis=Y,k='Casting'):
    p,q=V(p),V(q);d=q-p;u=axis.normalized();v=d.normalized().cross(u).normalized()
    g.rows([[p+d*t+u*a*w*m+v*b*h*m for a,b in [(1,.7),(.72,1),(-.72,1),(-1,.7),(-1,-.7),(-.72,-1),(.72,-1),(1,-.7)]] for t,m in [(0,1),(.14,.94),(.33,.72),(.72,.77),(.9,.95),(1,1)]],k,s=False,cap=True)
    for s in (-1,1):g.rod(p+.08*d+s*v*h*.75,p+.92*d+s*v*h*.75,w*.31,k,9)
def scissors(g,start,elbow,end,width,scale=1):
    for p,w in [(start,1),(elbow,.94),(end,.97)]:pin(g,p,Y,width*w,.071*scale)
    for s in (-1,1):
        a=V(start)+s*Y*width*.77;b=V(elbow)+s*Y*width*.55;c=V(end)+s*Y*width*.69
        link(g,a,b,.032*scale,.067*scale);link(g,b,c,.036*scale,.068*scale)
    g.rod(V(elbow)*.6+V(end)*.4-Y*width*.51,V(elbow)*.6+V(end)*.4+Y*width*.51,.033*scale,'Primer',12)
def barrel(g,x,y,h,top,nose=False):
    r=.117 if nose else .176
    z=.852 if nose else 1.09
    p=V((x,y,0))
    def ring(a,b,rad,k,rd=None):
        g.rod(p+Z*a,p+Z*b,r*rad,k,48,r*rd if rd else None,.006)
    ring(h,z,1.,'Casting',.81)
    ring(z-.12,1.435 if nose else 1.414,.86,'Chrome')
    low=1.338 if nose else 1.36
    ring(low,top,1.154,'Casting',1.025)
    ring(low-.055,low+.09,1.305,'Steel')
    ring(low-.066,low-.04,1.095,'Seal')
    ring(low+.071,low+.154,1.3,'Casting')
    for a,b,k in [(low+.019,.015,'Chrome'),(low+.168,.019,'Zinc'),(top-.28,.068,'Casting'),(top-.11,.048,'Steel')]:ring(a,a+b,1.22,k)
    for i,a in enumerate(circle(14)):
        d=V((cos(a),sin(a),0))
        g.bolt(p+d*r*1.18+Z*(low+.075),Z,.012,'Steel',False)
        if i%2==0:g.rod(p+d*r*1.091+Z*(low+.171),p+d*r*1.05+Z*(top-.131),.013,'Primer',10)
    for zz in [low+.225,top-.187]:
        for s in (-1,1):
            q=p+Y*r*s+Z*zz
            g.rod(q,q+Y*.08*s,.024,'Zinc',6)
            g.rod(q+Y*.068*s,q+Y*.096*s,.022,'Yellow' if zz<1.8 else 'Red',12)
def lamp(g,p,d,r):
    d=V(d).normalized();p=V(p);u,v=basis(d)
    g.rod(p-d*r*1.18,p,r*.72,'Joint',32,r*1.095,.008)
    g.rod(p-d*.016,p+d*.02,r*1.115,'Steel',36,edge=.005)
    g.rod(p+d*.019,p+d*.024,r*1.016,'Seal',36)
    def proj(x,rad,a):return p+d*x+(u*cos(a)+v*sin(a))*rad
    g.turn([(.023,.982*r),(.032,.953*r),(.043,.712*r),(.045,.416*r),(.048,.002)],'Glass',48,proj)
    g.ring(.031,r*.92,r*.035,'Chrome',40,6,proj)
    g.rod(p+d*.044,p+d*.051,r*.263,'Bulb',24,edge=.003)
    for a in circle(8):
        g.bolt(proj(.019,r*1.044,a),d,.0045,'Silver',False)
    for j in (-3,-2,-1,1,2,3):
        t=j*.222
        g.hose([p+d*(.047-.014*(t*t+h*h))+r*(u*t+v*h) for h in span(-sqrt(.8-t*t),sqrt(.8-t*t),8)],.0012,'Chrome',6,0)

def nosegear(root,lib):
    x=4.972;h=.572;leg=collection('NLG  •  steerable nose gear',root)
    for s in (-1,1):add_wheel(lib,leg,'NLG',x,s*.525,h,s,1)
    g=Parts();d=Parts();labels=Parts();w=Parts();l=Parts()
    barrel(g,x,0,h,2.38,True)
    p=V((x,0,h))
    g.rod(p-Y*.694,p+Y*.694,.104,'Steel',40)
    for s in (-1,1):
        g.rod(p,p+Y*s*.3,.144,'Casting',32,.104,.01)
        g.rod(p+Y*s*.242,p+Y*s*.285,.127,'Silver',20,edge=.005)
    pin(g,(x-.1,0,h-.021),Y,.195,.055)
    # Tow fork; transverse steering rams and aft scissors.
    for s in (-1,1):
        g.rod((x-.04,.121*s,.61),(x-.283,.121*s,.535),.055,'Casting',16,.045)
        g.bolt((x-.193,.166*s,.564),Y*s,.016)
    pin(g,(x-.285,0,.532),Y,.167,.041)
    g.rod((x,0,.466),(x,0,.352),.053,'Casting',24,.072)
    scissors(g,(x+.092,0,.739),(x+.415,0,1.121),(x+.141,0,1.565),.14,.83)
    for z,r,k in [(1.48,.174,'Casting'),(1.554,.181,'Steel'),(1.628,.209,'Casting'),(1.734,.166,'Titanium'),(1.803,.192,'Primer')]:
        g.rod((x,0,z),(x,0,z+.079),r,k,36,edge=.005)
    for s in (-1,1):
        actuator(g,(x-.334,.184*s,1.723),(x+.181,.254*s,1.645),.056)
        pin(g,(x+.157,.254*s,1.645),Z,.075,.04)
        g.box((x-.176,s*.251,1.81),(.237,.083,.167),'Joint',edge=.014)
        g.box((x-.176,s*.3,1.81),(.218,.02,.144),'Casting',edge=.007)
        for i in range(3):
            p=V((x-.246+.067*i,s*.312,1.796))
            g.rod(p,p+s*Y*.016,.021,'Red' if i==0 else 'Seal',14)
            g.bolt(p+s*Y*.015,s*Y,.008,'Silver',False)
        labels.patch('tow',lambda u,v:(x-.177-s*(u-.5)*.136,.313*s,1.848+(v-.5)*.029),2,2)
    pin(g,(x+.257,0,2.991),Y,.555,.108)
    for s in (-1,1):
        link(g,(x,s*.064,2.067),(x+.257,s*.427,2.99),.069,.115)
        link(g,(x-.17,s*.079,2.267),(x-1.189,s*.473,3.126),.054,.084)
        pin(g,(x-1.193,s*.451,3.136),Y,.107,.079)
        actuator(g,(x+.24,s*.33,2.925),(x+.13,s*.125,2.17),.058)
    link(g,(x-.154,0,2.296),(x,0,1.97),.108,.071)
    pin(g,(x-.194,0,2.284),Y,.198,.068)
    for s in (-1,1):
        for j in range(3):
            y=(.127+.025*j)*s
            w.hose([(x+.19,y,.65),(x+.299,y,.712),(x+.423,y,1.065),(x+.404,y,1.238),(x+.217,y,1.461),(x+.203,y,1.652),(x+.237,y,1.77),(x+.174,y,2.019),(x+.203,y,2.52)],.009 if j else .012,'Hose' if j!=1 else 'Braid',8)
            w.hose([(x-.282,y+.031*s,1.687),(x-.328,y+.12*s,1.75+j*.018),(x-.302,y+.134*s,1.916+j*.018),(x-.17,y+.092*s,2.077),(x-.125,y,2.428),(x-.18,y,2.83)],.008,'Hose' if j else 'Steel',8)
        for z,dx in [(.944,.378),(1.428,.235),(1.871,.211)]:
            w.box((x+dx,.151*s,z),(.031,.079,.023),'Titanium')
        w.hose([(x-.252,.321*s,1.76),(x-.175,.362*s,1.713),(x+.036,.347*s,1.713),(x+.075,.273*s,1.84),(x+.117,.17*s,1.985)],.013,'Hose',10)
    # Forward doors are shut in service. Trace their joints on the actual nose.
    def belly(x,y):return V((x,y,surface(x,y,False)-.004))
    for s in (-1,1):
        for y in [0,.715*s]:
            d.hose([belly(i,y*min(1,(i-1.16)*1.25)) for i in span(1.41,4.158,55)],.004,'Joint',7,0)
        for xx,yend in [(1.41,.222),(4.158,.715)]:
            d.hose([belly(xx,y*s) for y in span(0,yend,18)],.004,'Joint',7,0)
        # Curved aft doors: hinge follows body, local thickness includes the
        # inner stiffening ribs. Red reflector at aft end of each panel.
        def door(u,v,b=0):
            xx=4.166+1.709*u+.044*(1-v)
            z=surface(xx,.72,False)+.039
            return V((xx,s*(.727-.217*(1-v)+.054*sin(pi*v)+b),z-.744*(1-v)))
        for b,k in [(0,'Porcelain'),(-.045,'Primer')]:
            d.rows([[door(u,v,b) for u in span(0,1,25)] for v in span(0,1,16)],k,False,rev=(s>0)^(b!=0))
        for a,b in [(0,0),(0,1),(1,0),(1,1)]:
            pts=[(t,b) if a==0 else (b,t) for t in span(0,1,30)]
            d.rows([[door(u,v,h) for u,v in pts] for h in (0,-.045)],'Joint',False)
            d.hose([door(u,v,.001) for u,v in pts],.009,'Seal',7,0)
        labels.patch('MK',lambda u,v:door(.194-s*(u-.5)*.248,.52+(v-.5)*.396,.003),14,12)
        d.rows([[door(u,v,.002) for u in span(.591,.994,16)] for v in span(.02,.426,10)],'Red',False,rev=s>0)
        for u in (.099,.453,.872):
            d.hose([door(u,t,-.053) for t in span(.07,.96,12)],.022,'Casting',8,0)
            pin(d,door(u,.905,-.072),X,.073,.03)
        for v in (.11,.83):
            d.hose([door(u,v,-.059) for u in span(.03,.98,26)],.021,'Casting',8,0)
        for u in span(.04,.96,15):
            for v in (.076,.941):
                p=door(u,v,.001);d.rod(p,p+.002*s*Y,.005,'Steel',8)
        actuator(d,door(.565,.243,-.064),(5.117,.349*s,2.768),.026)
    # Nose steering lamps and turnoff pair. Aircraft parked, lamps unlit.
    l.box((x-.224,0,1.817),(.199,.759,.175),'Casting',edge=.033)
    for s in (-1,1):
        lamp(l,(x-.34,s*.103,1.865),(-1,.03*s,-.073),.091)
        lamp(l,(x-.299,s*.332,1.816),(-.74,.673*s,-.153),.079)
        l.rod((x,.124*s,1.708),(x-.226,.344*s,1.778),.031,'Steel',14)
        w.hose([(x-.2,.331*s,1.81),(x-.177,.399*s,1.85),(x-.083,.346*s,1.959),(x-.046,.177*s,2.14)],.011,'Hose')
    for name,obj in [('Axle, oleo and folding drag stay',g),('MK • curved aft doors, latches and rams',d),('Steering power and instrument harness',w),('Takeoff and turnoff lamps',l),('Registration and panel data',labels)]:
        instance(obj.mesh('NLG  '+name),'NLG  '+name,leg)

def wlg_door(g,x,y,s):
    # The narrow hinged panel sits just outside the larger articulated shield.
    def cover(poly,delta,k):
        def at(a,z,t=0):
            return V((x+a,y+s*(.408+delta+.058*(z-2.33)+.025*a+t),z))
        g.rows([[at(a,z,b) for a,z in poly] for b in (-.048,0)],k,s=False,cap=True,rev=s>0)
        g.hose([at(a,z,.001) for a,z in poly],.006,'Joint',7,0,True)
        for a,z in poly:
            p=at(a+(0.036 if a<0 else -.043),z+(.044 if z<2.1 else -.046))
            g.rod(p-Y*s*.003,p+Y*s*.003,.006,'Titanium',8)
        return at
    at=cover([(-1.345,2.911),(-1.371,2.085),(-1.355,1.98),(-1.296,1.913),(-1.194,1.871),(-.855,1.871),(-.749,1.825),(-.551,1.555),(.645,1.972),(.721,2.919)],0,'Porcelain')
    for dx in (-.642,-.056):
        p=at(dx,2.427,.001)
        g.hose([at(dx+.076*cos(a),2.427+.076*sin(a),.002) for a in circle(36)],.0035,'Joint',6,0,True)
        g.rod(p,p+Y*s*.004,.007,'Joint',10)
    for dx in (-1.18,-.71,-.202,.398):
        g.rod(at(dx,2.049,-.068),at(dx,2.824,-.068),.027,'Casting',10)
    cover([(-1.29,2.8),(.522,2.8),(.521,3.717),(.232,3.717),(.111,3.585),(-.533,3.603),(-.623,3.72),(-1.072,3.70),(-1.251,3.201)],.057,'Pearl')
    for zz,dx in [(2.273,-.903),(2.632,.416),(3.113,-.277)]:
        q=at(dx,zz,-.084);p=V((x,y+.16*s,zz+.031))
        link(g,p,q,.025,.048,Z)
        pin(g,q,Z,.062,.032)
    for dx in (-1,-.28,.306):
        pin(g,at(dx,2.83,.012),X,.099,.034)
    # A thin dark rim around the shock strut at the wing surface.
    def joint(a):
        xx=x-.34+1.179*copysign(abs(cos(a))**.35,cos(a))
        yy=y-s*.41+.896*copysign(abs(sin(a))**.35,sin(a))
        return xx,yy,wing(xx,yy)-.006
    g.hose([joint(a) for a in circle(80)],.009,'Joint',8,0,True)
def stays(g,x,y,s,body):
    p=V((x,y,0))
    if body:
        pin(g,p+Z*2.08,Y,.491,.143)
        for a in (-1,1):
            link(g,p+V((-.04,.137*a,1.535)),p+V((-.582,.353*a,2.015)),.07,.119)
            link(g,p+V((0,.14*a,1.741)),p+V((.669,.311*a,2.137)),.064,.099)
            actuator(g,p+V((.156,.116*a,1.452)),p+V((1.398,.134*a,.817)),.055)
            link(g,p+V((.145,.124*a,1.457)),p+V((.867,.206*a,1.595)),.059,.077)
        pin(g,p+V((.852,0,1.603)),Y,.275,.093)
        pin(g,p+V((1.398,0,.817)),Y,.21,.076)
        link(g,p+V((.852,0,1.603)),p+V((1.927,0,2.37)),.091,.108)
        actuator(g,p+V((-.25,.114*s,1.755)),p+V((-.85,-.394*s,2.221)),.083)
        actuator(g,p+V((1.37,-.301,.826)),p+V((1.661,.246,.638)),.055)
    else:
        pin(g,p+Z*3.59,X,.562,.15)
        for a in (-1,1):link(g,p+Z*2.96,p+V((a*.433,0,3.599)),.094,.109)
        for j,q in enumerate([(.01,-.169,1.869),(-.114,-1.053,2.396),(-.33,-2.066,2.919)]):
            a=p+V((q[0],s*q[1],q[2]));pin(g,a,X,.178,.099)
            if j:
                for t in (-1,1):link(g,prev+X*.078*t,a+X*.078*t,.035,.092,X)
            prev=a
        link(g,p+V((-.114,-1.053*s,2.396)),p+V((-.066,-.15*s,2.607)),.064,.062,X)
        actuator(g,p+V((-.233,-.306*s,2.568)),p+V((-.411,-.512*s,3.443)),.058)
        for t in (-1,1):
            a=p+V((-.134+t*.111,-1.087*s,2.508));b=p+V((-.246+t*.111,-1.646*s,2.901))
            g.rod(a,b,.016,'Steel',14)
            u,v=basis(b-a)
            g.hose([a+(b-a)*t+.038*(u*cos(t*tau*18)+v*sin(t*tau*18)) for t in span(.11,.84,145)],.0072,'Titanium',6,0)
def mainleg(root,lib,body,s):
    x,y,h,off,axles,kind=(36.854,s*2.632,.6048,.765,(-1.7,0,1.7),'BLG') if body else (33.578,s*6.228,.5913,.675,(-.85,.85),'WLG')
    name=kind+('–L' if s<0 else '–R')
    leg=collection(name+'  •  '+('body truck' if body else 'wing truck'),root)
    beam=Parts();g=Parts();w=Parts();doors=Parts();p=V((x,y,h))
    top=2.19 if body else wing(x,y)+.291
    barrel(g,x,y,h+.121,top)
    pin(beam,p+Z*.164,Y,.247,.152)
    beam.rod(p+axles[0]*X,p+axles[-1]*X,.158,'Casting',28,edge=.011)
    for a in (-1,1):
        link(beam,p+Y*(.096*a)+X*axles[0],p+Y*(.104*a)+X*axles[-1],.049,.137)
    for j,dx in enumerate(axles,1):
        q=p+X*dx
        beam.rod(q-Y*(off+.096),q+Y*(off+.096),.112,'Steel',36)
        beam.rod(q-Y*.245,q+Y*.245,.155,'Casting',32,.155,.014)
        for a in (-1,1):
            add_wheel(lib,leg,kind,x+dx,y+a*off,h,a,j)
            for u,r,k in [(.191,.168,'Casting'),(.263,.136,'Titanium'),(.304,.13,'Steel'),(.35,.149,'Casting')]:
                beam.rod(q+a*Y*u,q+a*Y*(u+.059),r,k,24,edge=.007)
            if not (body and j==3):
                b=q+a*(off-.312)*Y-Z*.112
                link(beam,b,p+a*Y*.228+Z*.046,.036,.044,Y,'Steel')
                pin(beam,b,Y,.044,.053)
        if dx:
            d=copysign(1,dx);c=q+X*.123*d
            beam.rod(c,c+X*d*.087,.129,'Silver',32,.113,.006)
            beam.rod(c+X*d*.084,c+X*d*.102,.083,'Steel',32,.077,.006)
            for a in circle(10):beam.bolt(c+X*d*.086+circular(0,.096,a),X*d,.009,'Zinc',False)
            beam.rod(q-Z*.129,q-Z*.214,.05,'Steel',16,.062)
    scissors(g,(x+.155,y,.818),(x+.444,y,1.158),(x+.153,y,1.523),.175)
    scissors(g,(x-.118,y,.926),(x-.356,y,1.247),(x-.171,y,1.551),.153,.81)
    if not body:actuator(g,(x-.727,y,.719),(x-.194,y,1.49),.069)
    stays(g,x,y,s,body)
    # Protected hydraulic bundles down the strut and individual flex loops
    # to each braked axle. The steering axle on the six-wheel truck is free.
    for a in (-1,1):
        for j in range(4):
            dx=-.122+j*.05;yo=a*(.183+.017*sin(j))
            w.hose([(x+dx-.06,y+yo,top-.091),(x+dx-.084,y+yo,top-.264),
                    (x+dx-.096,y+yo*1.22,1.709),(x+dx-.064,y+yo*1.34,1.483),
                    (x+dx-.043,y+yo*1.376,1.374),(x+dx+.065,y+yo*1.45,1.174),
                    (x+dx+.015,y+yo*1.51,.973),(x+dx-.074,y+yo*1.35,.888)],
                   .011 if j<2 else .009,'Hose' if j in (0,3) else 'Steel',9,5)
        for z,xx,yy in [(1.512,-.083,.252),(1.344,-.043,.252),(.978,-.024,.282),(top-.289,-.132,.19)]:
            w.box((x+xx,y+a*yy,z),(.216,.042,.032),'Steel',edge=.007)
        for dx in axles:
            v=copysign(1,dx)
            for j in range(2):
                yy=a*(.216+j*.04)
                w.hose([(x+.014,y+yy,.843),(x+dx*.273,y+yy,.87+j*.031),
                        (x+dx*.818,y+yy*1.17,.837+j*.032),(x+dx+.11*v,y+yy*1.21,.893+j*.03),
                        (x+dx+.22*v,y+yy*1.32,.805+j*.046),(x+dx+.172*v,y+a*(off-.347),.681+j*.038)],
                       .014 if not j else .011,'Hose' if not j else 'Braid',9,5)
        if body:
            w.hose([(x+.092,y+a*.179,1.48),(x+.473,y+a*.231,1.58),(x+1.188,y+a*.227,1.515),(x+1.565,y+a*.209,1.37),(x+1.482,y+a*.21,1.1),(x+1.545,y+a*.307,.768)],.021,'Hose',10)
    from belly import keel
    if body:
        # Still-closed leaves sit flush on the belly fairing. The narrow
        # centre collar around the deployed jack projects below the seal.
        z=keel(x,y)-.046
        doors.box((x-.066,y,z),(.96,.945,.149),'Primer',edge=.039)
        for a in (-1,1):
            q=y+a*.465;zz=keel(x,q)-.047
            doors.box((x-.073,q,zz),(1.079,.106,.133),'Pearl',edge=.029)
            for d in (-.302,.189):pin(doors,(x+d,q,zz-.054),X,.096,.033)
    else:wlg_door(doors,x,y,s)
    def seal(u,v,h=.008):return (u,v*s,keel(u,v)-h)
    xa,xb,ya,yb,split=(35.67,40.84,.93,3.911,2.25) if body else (30.91,34.86,1.71,3.928,None)
    for yy in ([ya,yb,split] if split else [ya,yb]):
        doors.hose([seal(xx,yy) for xx in span(xa,xb,70)],.0056,'Joint',7,0)
    for xx in [xa,xb]:
        doors.hose([seal(xx,yy) for yy in span(ya,yb,56)],.0058,'Joint',7,0)
    for xx in span(xa+.11,xb-.1,36):
        for yy in (ya+.04,yb-.055):
            doors.rod(seal(xx,yy,.003),seal(xx,yy,.009),.007,'Titanium',8)
    for label,parts in [('Bogie beam, axle assemblies and brake rods',beam),('Oleo • stays, scissors and trim',g),('Brake lines and harnesses',w),('Parked gear doors',doors)]:
        instance(parts.mesh(name+' '+label),name+'  '+label,leg)

def gear(root):
    lib=wheel_library()
    nosegear(root,lib)
    for s in (-1,1):
        mainleg(root,lib,False,s);mainleg(root,lib,True,s)
def build(wing_lights=True):
    MATS.clear()
    engines(collection('Engines'))
    landing=collection('Landing gear')
    gear(landing)
    if wing_lights:landing_lights(landing)

def landing_lights(root):
    """Fixed lights at each wing root. Fit the droop-nose surface in place."""
    group=collection('Landing and taxi lights • wing roots',root)
    for s in (-1,1):
        g=Parts()
        def pt(v,t,h):
            y=(5.755+v)*s;lead=chord(y)[0];x=lead+t*t
            z=wing(x,y,t>=0)
            ang=atan2(1.75*t,1.)
            return V((x-h*cos(ang),y,z+h*sin(ang)))
        def loop(v,t):
            return [pt(v*copysign(abs(cos(a))**.21,cos(a)),t*copysign(abs(sin(a))**.21,sin(a))-.061,.008) for a in circle(76)]
        for w,h,r,k in [(.151,.372,.008,'Joint'),(.139,.359,.006,'Silver')]:
            g.hose(loop(w,h),r,k,6,0,True)
        g.rows([[pt(u,t,.0067) for u in span(-.136,.136,16)] for t in span(-.411,.289,48)],'Stator',False,rev=s>0)
        for t in [-.297,-.072,.152]:
            def proj(x,r,a):return pt(r*cos(a),t+r*sin(a)*1.12,x)
            g.turn([(.007,.100),(.014,.099),(.016,.095),(.015,.086),(.016,.081),(.02,.076),(.026,.05),(.027,.027),(.029,.022),(.03,.001)],['Steel','Silver','Silver','Seal','Chrome','Glass','Glass','Chrome','Bulb'],48,proj,rev=s<0)
            for a in circle(6):
                q=proj(.017,.091,a);g.rod(q,q-X*.002,.004,'Steel',8)
        name=('Port' if s<0 else 'Starboard')+' • fixed HID light cluster'
        instance(g.mesh(name),name,group)
