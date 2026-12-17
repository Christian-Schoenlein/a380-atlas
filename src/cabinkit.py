"""Shared trim, woven surfaces, placards and fitted cabin light sources."""
from studio import *
from section import *
from outlines import *
import json
from types import SimpleNamespace
C=SimpleNamespace()
ART=ASSET/'interior'
UV=json.loads((ART/'cabin.json').read_text())
M=5.15
U=7.90
def upholstery(label,image,code,freq,rough=.75,sheen=.16,bump=.00042):
    m=mat('Cabin • '+label,code,rough,sheen=sheen,coat=.19 if sheen==0 else .015)
    nt=m.node_tree;link=nt.links.new
    tc=nt.nodes.new('ShaderNodeTexCoord');tc.location=(-1150,80)
    size=nt.nodes.new("ShaderNodeVectorMath");size.operation='MULTIPLY';size.location=(-905,80)
    size.inputs[1].default_value=(freq,freq,freq)
    link(tc.outputs['Object'],size.inputs[0])
    tx=nt.nodes.new('ShaderNodeTexImage');tx.location=(-675,135)
    tx.image=bpy.data.images.load(str(ART/(image+'.jpg')),check_existing=True)
    tx.projection="BOX";tx.projection_blend=.1
    link(size.outputs[0],tx.inputs['Vector'])
    bs=nt.nodes.get("Principled BSDF");link(tx.outputs[0],bs.inputs['Base Color'])
    n=nt.nodes.new('ShaderNodeBump');n.location=(-276,-108)
    n.inputs['Distance'].default_value=bump;n.inputs['Strength'].default_value=.32
    link(tx.outputs[0],n.inputs['Height']);link(n.outputs[0],bs.inputs['Normal'])
    return m

def fit():
    if hasattr(C,'map') and bpy.data.materials.get('Cabin • Atlas'):return
    C.map=imgmat('Cabin • Atlas',ART/'cabin.png','dad8cc',.43,.04)
    C.luminous=imgmat('Cabin • Lightboxes',ART/'cabin.png','fffce9',.31,.0,1.63)
    C.seating=upholstery('Wool • Atlantic','blue','252e42',1.14)
    C.lux=upholstery('Wool • Truffle','first','6c5a51',1.24)
    C.heather=upholstery('Wool • Heather','business','414149',1.19)
    C.wood=upholstery('Ash veneer','ash','a57450',1.15,.297,0,.000078)
    C.work=mat('Cabin • Embossed galley foil','686c73',.54,.18,noise=(327,.28,.0015,.27))
    C.shell=mat('Cabin • Injection moulding','e2e0d9',.324,.03,coat=.16,noise=(156,.031,.00014))
    C.pearl=mat('Cabin • Mother of pearl','ebe3ce',.284,.09,coat=.22)
    C.dark=mat('Cabin • Dark smoke','303342',.44,.15)
    C.valance=mat('Cabin • Cove light diffuser','fff2e1',.34,.04,emit=4.23)
    C.kick=mat('Cabin • Sill lighting','e6f4ff',.23,.07,emit=1.5)
    C.flax=mat('Cabin • Linen partitions','b7b2a8',.52,.055,noise=(440,.33,.0016,.178))
    C.taupe=mat('Cabin • Sepia felt','645953',.58,.075,noise=(343,.36,.0018,.16),sheen=.149)
    C.mid=mat('Cabin • Brushed rail','7a7f84',.32,.56)
    C.steel=mat('Cabin • Polished handrail','d0cfc8',.174,.82,coat=.157)
    C.olive=mat('Cabin • Photoluminescent track','f9eabb',.36,.1,emit=.278)
    C.red=mat('Cabin • Upholstery cord','82544f',.674,noise=(380,.2,.0014))
    C.gilt=mat('Cabin • Champagne alloy','ddc28f',.271,.63,coat=.167)
    C.sign=mat('Cabin • Backlit crane','ffd778',.294,.456,emit=1.42)
    C.blue=mat('Cabin • Midnight panel','102345',.307,.104,coat=.4)
    C.grip=mat('Cabin • Handrail grip','4a4543',.37,.07,noise=(277,.19,.0009))
    C.curtain=mat('Cabin • Blackout curtain','1c2541',.61,noise=(425,.277,.0004,.214),sheen=.164)
    C.leather=mat('Cabin • Graphite leather','48515e',.379,.065,noise=(267,.35,.00068,.116))
    C.amber=mat('Cabin • Step LEDs','ffc35e',.28,.05,emit=6.7)
    C.accent=mat('Cabin • Fresh blue','4285b4',.371,.08,emit=.11)
    C.corner=mat('Cabin • Panel moulding joint','838588',.46,.11)
    C.grey=mat('Cabin • Backlit cabinet','a3a1a0',.41,.03)
    C.plain=mat('Cabin • Ceiling satin','efeee8',.414,.01,coat=.082)
    C.buckle=mat('Cabin • White alloy','bac1c8',.261,.54)
    C.trim=mat('Cabin • Nickel line','a8a6a0',.31,.54)

def decal(b,key,p,n,w,h=None,up=(0,0,1),ma=None):
    a,d,c,e=UV[key]
    if h is None:h=(e-d)*w/(2*(c-a))
    x,y,z=frame(n,up);u=x*w*.5;v=y*h*.5;p=Vector(p)
    b.poly([p-u-v,p+u-v,p+u+v,p-u+v],ma or C.map,uv=[(a,d),(c,d),(c,e),(a,e)])

@lru_cache(maxsize=32)
def relief_file(key):
    shape=np.load((ASSET/'formed' if key in ['crane','titles','lufthansa'] else ART)/(key+'.npz'))
    v=shape['v'];t=shape['f'];scale=np.ptp(v[:,0])
    edges=set()
    for a,h,c in t:
        for i,j in [(a,h),(h,c),(c,a)]:
            if (j,i) in edges:edges.remove((j,i))
            else:edges.add((i,j))
    return (v/scale).tolist(),t.tolist(),list(edges)
def relief(b,key,p,n,w,th,ma,up=(0,0,1),side=None):
    a,h,d=frame(n,up);q=Vector(p)
    arr,tri,edges=relief_file(key)
    start=len(b.v);offset=start+len(arr)
    b.v.extend(tuple(q+(a*x+h*y)*w) for x,y in arr)
    b.v.extend(tuple(q+(a*x+h*y)*w+d*th) for x,y in arr)
    for face in tri:
        b.face([offset+i for i in face],ma)
    if th:
        for i,j in edges:b.face((i+start,j+start,j+offset,i+offset),side or ma)
def rib(b,rows,m,rev=False,s=False):
    b.grid(rows,m,True,s=s,rev=rev,cap=True)
def side(d):return ('L' if d<0 else 'R')
def label(z):return 'M' if z==M else 'U'
def samples(a,b,step=.125):
    return [float(x) for x in np.linspace(a,b,max(2,1+ceil((b-a)/step)))]
def soft(name,p,aim,l,power,col,w=.28,tone=(1.,.876,.716),axis=(1,0,0)):
    lamp=area(name,p,aim,l,power,col,tone,w)
    a=unit(Vector(p)-Vector(aim));h=a.cross(Vector(axis)).normalized()
    if h.length>.01:lamp.rotation_euler=Matrix([h.cross(a),h,a]).transposed().to_euler()
    lamp.data.specular_factor=.23
    lamp.data.spread=radians(151)
    return lamp

