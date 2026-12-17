"""Lufthansa classic upper-deck sleep positions for the linked companion.

The upright mesh supplies every visible chair surface, material and inlay.
A translating carriage carries the recliner, pan, calf bolster and lumbar
pillow. Travel is fitted to the *modelled* shells and bulkhead monuments.
These are visual poses, not dimensions or mechanisms for a real seat.
"""
from functools import lru_cache
from math import atan, sin, cos, exp, pi
import bpy
import numpy as np
import seats
from mathutils.bvhtree import BVHTree
from studio import collection

FIRST='First beds'
BUSINESS='Business beds'


def install(prop):
    prop(FIRST,0,1,'Lower the aisle arms, raise privacy screens and recline all eight First seats. The final fifth adds bedding.')
    prop(BUSINESS,0,1,'Recline the 78 Business seats and raise the calf rests. The final fifth adds bedding.')


@lru_cache(None)
def layout():
    return {n:(k,e,v) for n,k,loc,yaw,p,e,v in seats.layout() if k in 'FC'}


def replace(name):
    return name in layout()


class Sections(seats.Parts):
    """Locate original seams without changing the generators of the master."""
    def __init__(self):
        super().__init__()
        self.cuts=[(0,'Shell')]

    def cut(self,key):
        self.cuts.append((len(self.v),key))

    def box(self,m,c,*args,**kw):
        x,y,z=c
        if x==-.248 and z==.239:self.cut('Calf rest')
        elif (x,z) in ((.33,.856),(.287,.825)):self.cut('Backrest')
        elif (x,z) in ((-.46,.061),(.135,.598),(-1.384,.585)):self.cut('Shell')
        elif x==.005 and z==.339:self.cut('Arm sleeve')
        elif x==-.005 and z==.643:self.cut('Arm cap')
        elif x==-.316 and z==.497:self.cut('Keypad')
        super().box(m,c,*args,**kw)

    def surface(self,m,fn,nu=1,nv=1,**kw):
        if m in ('C','F'):
            if (nu,nv)==(20,16):self.cut('Seat pan')
            elif (nu,nv)==(24,24):self.cut('Backrest')
        elif m=='belt' and self.cuts[-1][1]!='Lap belt':self.cut('Lap belt')
        elif m=='pillow':self.cut('Pillow')
        return super().surface(m,fn,nu,nv,**kw)


def mesh(g,name,materials):
    data=bpy.data.meshes.new(name)
    data.from_pydata(g.v,[],g.f)
    for m in g.mats:data.materials.append(materials[m])
    data.polygons.foreach_set('use_smooth',np.ones(len(g.f),dtype=bool))
    data.polygons.foreach_set('material_index',np.asarray(g.mi,dtype=np.int32))
    if g.uv:
        layer=data.uv_layers.new(name='Inlay')
        layer.data.foreach_set('uv',np.asarray([g.uv.get(i,(0,0)) for f in g.f for i in f],dtype=np.float32).ravel())
    data.update()
    return data


# Seat coordinates at the upright stop. The back and calf assemblies have
# their own raked axes so changing length keeps the upholstered face level.
RAKE=atan(.166)
CALF=atan(.22)


def split(data,k,e,v):
    g=Sections()
    f=k=='F'
    (seats.first if f else seats.business)(g,e,v)
    assert len(g.v)==len(data.vertices) and len(g.f)==len(data.polygons),data.name
    mats={m:data.materials[i] for m,i in g.mats.items()}
    coords=np.empty((len(g.v),3),np.float32)
    data.vertices.foreach_get('co',coords.ravel())
    th=0. if f else .132*(v or e)
    ox,oy=(0,-.048*e) if f else (.005,0)
    x0,z0=(.177,.493) if f else (.145,.47)
    cx=-.048 if f else -.056
    # Bind in the tilted carriage's coordinates, including the small fitting
    # adjustments made to the outermost seats in the two window banks.
    local=(coords-(ox,oy,0))@np.array(((cos(th),-sin(th),0),(sin(th),cos(th),0),(0,0,1)))
    bind={'Backrest':(x0,z0,RAKE),'Pillow':(x0,z0,RAKE),
          'Seat pan':(cx,z0,0),'Lap belt':(cx,z0,0),'Calf rest':(-.279,.344,CALF)}
    parts={}
    owner=[None]*len(g.v)
    verts=[None]*len(g.v)
    for (a,key),(b,_) in zip(g.cuts,g.cuts[1:]+[(len(g.v),None)]):
        p=parts.setdefault(key,seats.Parts())
        points=coords[a:b]
        if key in bind:
            x,z,q=bind[key]
            points=(local[a:b]-(x,0,z))@np.array(((cos(q),0,sin(q)),(0,1,0),(-sin(q),0,cos(q))))
        for i,pt in enumerate(points,a):
            owner[i]=key
            verts[i]=p.point(pt,g.uv.get(i))
    names=list(g.mats)
    for face,idx in zip(g.f,g.mi):
        p=parts[owner[face[0]]]
        assert all(owner[n]==owner[face[0]] for n in face)
        p.face([verts[n] for n in face],names[idx])
    assert sum(len(p.f) for p in parts.values())==len(g.f)
    return {key:mesh(p,data.name+' / '+key,mats) for key,p in parts.items()},mats


def screen(mats):
    # A thin cream rising privacy blind inside the aisle arm. The sheen on the
    # alloy end stiles and the cylindrical handrail follows the fixed trim.
    g=seats.Parts()
    g.box('pearl',(-.022,0,.369),(.588,.017,.737),.027,.005,1,n=7)
    for x in (-.314,.27):
        g.box('trim',(x,0,.367),(.02,.025,.738),.009,.003,n=5)
        g.box('taupe',(x-.004,0,.367),(.004,.0255,.709),.002,.001)
    g.tube('trim',[(-.336,0,.739),(-.326,0,.739),(.289,0,.739),(.300,0,.739)],
           [.008,.017,.017,.009],18)
    return mesh(g,'First / sliding privacy screen',mats)


def divider(mats):
    g=seats.Parts()
    g.box('pearl',(-.467,0,.285),(1.602,.015,.57),.048,.005,1,n=7)
    for x in (-1.267,.333):
        g.box('trim',(x,0,.28),(.017,.018,.558),.005,.002,n=5)
    g.tube('trim',[(-1.28,0,.564),(-1.277,0,.564),(.34,0,.564),(.344,0,.564)],
           [.007,.010,.010,.007],14)
    return mesh(g,'First / double seat divider',mats)


def slide(k,stage,mats):
    """Nested alloy runners between the pedestal and travelling seat pan."""
    g=seats.Parts()
    first=k=='F'
    y0=.169 if first else .135
    z=.300 if first else .279
    for side in (-1,1):
        y=y0*side
        if stage==1:
            g.box('pewter',(-.015,y,z),(.315,.041,.070),.015,.004,1,n=5)
            g.box('black',(-.019,y+side*.020,z),(.276,.007,.049),.011,.003,1,n=5)
            g.box('trim',(-.021,y+side*.024,z),(.254,.004,.014),.006,.001,1,n=4)
        else:
            g.box('dark',(-.026,y+side*.033,z),(.293,.019,.053),.012,.004,1,n=4)
            for x in (-.128,.066):
                g.box('pewter',(x,y+side*.033,z+.043),(.049,.024,.113),.012,.006,1,n=5)
                for r,ma,w in ((.015,'trim',.017),(.007,'dark',.019)):
                    g.tube(ma,[(x,y+side*.033,z),(x,y+side*(.033+w),z)],r,14)
            g.box('dark',(-.026,y+side*.033,z+.082),(.283,.044,.032),.009,.004,1,n=3)
    if stage==2:g.tube('pewter',[(-.128,-y0-.028,z),(-.128,y0+.028,z)],.017,12)
    return mesh(g,seats.CLASSES[k]+' / slide '+str(stage),mats)


def pillow_form(o,ctrl,drive):
    if o.data.shape_keys:return
    o.shape_key_add(name='Upright')
    key=o.shape_key_add(name='Head pillow',from_mix=False)
    # Relax the lumbar rake and redistribute the stuffing on the sewn edge.
    for pt in key.data:
        x,y,z=pt.co
        pt.co.x-=.271*(z-.165)
    drive(key,'value',None,ctrl,'min(1,1.8*u)')


def drape(belt,sheet,ctrl,drive,first):
    """Shape the webbing over the actual folds, retaining hard buckles."""
    if belt.data.shape_keys:return
    belt.shape_key_add(name='Upright')
    rest=belt.shape_key_add(name='Draped',from_mix=False)
    data=sheet.data
    tree=BVHTree.FromPolygons([p.co for p in data.vertices],[p.vertices[:] for p in data.polygons])
    p,h,x,_,foot=travel('1A' if first else '11A')
    sx=(p+.038-x)/(.594 if first else .52)
    sy=.883 if first else .917
    stretch=(p+h-foot)/(1.63 if first else 1.37)
    def height(a,b):
        q=((x+p+.038)*.5+a*sx-foot)/stretch
        result=tree.ray_cast((q,sy*b,1),(0,0,-1))[0]
        return result.z if result is not None else .045
    for atom in rest.data:
        x1,y1,z1=atom.co
        z=height(x1,y1)
        atom.co.z+=z+.003
    drive(rest,'value',None,ctrl,'min(1,max(0,25*u-20.6))')


def bedding(k,side,mats):
    """Pressed ticking, pinched corners, duvet turn-back and soft creases.

    The foot of the bed is the local origin. The fitted sheet follows the
    raised head pad. Higher-frequency gathers die away from the seam.
    """
    g=seats.Parts()
    first=k=='F'
    length=1.63 if first else 1.37
    width=.627 if first else .454
    def folds(x,y):
        a,b=x*length,y*width
        z=.0045*sin(18*a+5*b)*cos(24*b+2*sin(7*a))
        if first:
            z+=.0046*cos(39*b+7*a+2*cos(16*a))+.003*sin(33*b-14*a)
            z+=.004*sin(55*a-29*b+sin(11*a)+cos(7*b))
            for j in range(5):
                c=y-(.61*cos(j*2.7))-.26*sin(5*x+j)
                z+=.009*exp(-245*c*c)*exp(-17*(x-.173*j)**2)
        z+=.0025*sin(33*b-9*a+sin(25*a))+.0022*sin(42*a+16*b+1.6*cos(10*b))
        for j in range(10):
            edge=1 if (j%2) else -1
            r=x-(.053+j*.093)-(.29*cos(j*4.4))*(1-y*edge)
            z+=exp(-3.3*(1-y*edge))*(.012*exp(-800*r*r)-.008*exp(-2400*(r+.027)**2))
        return z
    def top(x,y):
        return .056+.065*min(1.,max(0.,(x-.73)*7))-.014*y**8+.003*cos(8*y+5*x)
    def fitted(u,v,t):
        x=(u+1)*.5
        a=.032*(t/.057-.5)**2
        return (length*x-u*a,v*(width*.5-a),top(x,v)+.45*folds(x,v)-t)
    seats.pad(g,'linen',fitted,length,width,.049,.057,54,24,'thread')
    # In First, a turned over triangular corner exposes the inner face of
    # the down duvet. In Business, a navy blanket is folded back at the foot.
    end=.748 if first else .255
    cloth='linen' if first else 'navy'
    def duvet(u,v,t):
        x=.006+(u+1)*.5*end
        y=v*side
        boundary=1-(1.26*max(0,x-.425) if first else 0)
        if first:
            y=-1+(y+1)*(boundary+1)*.5
        else:
            x+=.014*sin(3*v+1)+.007*cos(6*v+u)
        ripple=folds(x,y)
        puff=(max(0,1-u*u)*max(0,1-v*v))**.35
        z=top(x,y)+.015+(.045 if first else .019)*puff+.004*sin(12*y+6*x)+(1.53 if first else .91)*ripple
        return (x*length+.0025*cos(17*v),y*(width*.5+.011)*side+.003*sin(5*u+y),
                z-t*(.22+.78*puff))
    seats.pad(g,cloth,duvet,length*end,width,.04,.055 if first else .032,76,42,'thread' if first else 'welt')
    def fold(u,v,t):
        if first:
            x=.425+(u+1)*.5*(end-.43)
            y=(1-1.26*(x-.425))-(1-v*side)*.5*(1.09*(x-.425)+.045)
            x1=2*(x-.006)/end-1
            a,b,z=duvet(x1,side*(2*(y+1)/(2-1.26*(x-.425))-1),0)
        else:
            a,b,z=duvet(.82+.16*u,v,0)
        return a,b,z+.027+.006*cos(13*v+6*u)+.007*sin(5*u+4*v)-t
    seats.pad(g,cloth,fold,length*.45 if first else .11,width*.2 if first else width,.021,.022,40,14,'thread' if first else 'welt')
    if not first:
        for i in (.52,.615):
            g.tube('thread',[fold(i,v,-.0012) for v in seats.line(-.94,.94,36)],.00125,6)
    return mesh(g,seats.CLASSES[k]+' / turndown '+str(side),mats)


def travel(n):
    """Hinge x, head extension, front pan x, toe x, end of bedding."""
    if layout()[n][0]=='F':return -.394,.835,-.724,-.846,-1.195
    row=int(n[:-1])
    center=n[-1] in 'DG'
    if row==21 and not center:return -.16,.524,-.427,-.535,-.532
    if row==21:return -.208,.572,-.561,-.704,-.699
    if row==10 and center:return -.233,.597,-.585,-.752,-.746
    if row==10:return -.244,.608,-.61,-.779,-.773
    return -.337,.701,-.769,-1.010,-1.007


def build(source,parent,drive):
    cols={k:collection(seats.CLASSES[k]+' • Recliners',parent) for k in 'FC'}
    shared={}
    extras={}
    for n,(k,e,v) in layout().items():
        src=source[n]
        if src.data not in shared:shared[src.data]=split(src.data,k,e,v)
        parts,mats=shared[src.data]
        first=k=='F'
        ctrl=FIRST if first else BUSINESS
        def add(key,holder=None,geometry=None):
            data=parts.get(key) if geometry is None else geometry
            o=bpy.data.objects.new(n if key=='Shell' else key+' • '+n,data)
            cols[k].objects.link(o)
            if holder is not None:
                o.parent=holder
                o['Cabin station']=n
                if data:o['Cabin control']=ctrl
                else:o.empty_display_size=.01
            return o
        def at(o,i,expr):drive(o,'location',i,ctrl,expr)
        def size(o,i,expr):drive(o,'scale',i,ctrl,expr)
        def angle(o,i,expr):drive(o,'rotation_euler',i,ctrl,expr)
        def show(o,threshold):
            for prop in ('hide_render','hide_viewport'):drive(o,prop,None,ctrl,'u<'+str(threshold))
        def lerp(a,b,p):
            return f'{a:.7f}+({b-a:.7f})*({p})'
        # Front-load the translation to clear the rear shell as the crown
        # swings back. At 80% the seat has reached its level stop.
        t='min(1,1.25*u)'
        carriage='1-pow(1-min(1,1.25*u),2.4)'
        linen='max(0,5*u-4)'
        shell=add('Shell')
        shell.matrix_world=src.matrix_world
        for key in ('travel_class','seat_id'):shell[key]=src[key]
        shell['Source object']=n
        x0,z0=(.177,.493) if first else (.145,.47)
        cx=-.048 if first else -.056
        theta=0 if first else .132*(v or e)
        ox,oy=(0,-.048*e) if first else (.005,0)
        pivot,span,front,toe,foot=travel(n)
        rail=add('Carriage',shell)
        at(rail,0,lerp(ox+x0*cos(theta),pivot,carriage))
        at(rail,1,lerp(oy+x0*sin(theta),oy,carriage))
        at(rail,2,lerp(z0,z0+.005,carriage))
        if theta:angle(rail,2,lerp(theta,0,'min(1,4*u)'))
        back=add('Backrest',rail)
        angle(back,1,lerp(RAKE,pi/2,t))
        size(back,0,lerp(1,.625,carriage))
        size(back,1,lerp(1,.95 if first else .903,'min(1,5*u)'))
        size(back,2,lerp(1,span/(.844 if first else .793),carriage))
        pillow=add('Pillow',back)
        # The loose lumbar pillow shifts up the back before the bed is made.
        pillow_form(pillow,ctrl,drive)
        at(pillow,0,'.058*min(1,9*u)-.122*min(1,max(0,5*u-2.25))-.04*min(1,max(0,12*u-10.9))')
        at(pillow,1,lerp(0,.053 if (not v if first else e>0) else -.046,t))
        at(pillow,2,lerp(0,.47 if first else .458,t))
        size(pillow,1,lerp(1,1.285 if first else 1.12,t))
        pan=add('Seat pan',rail)
        depth=.594 if first else .52
        tail=pivot+.038
        at(pan,0,lerp(cx-x0,(front+tail)*.5-pivot,carriage))
        size(pan,0,lerp(1,(tail-front)/depth,carriage))
        size(pan,1,lerp(1,.883 if first else .917,'min(1,5*u)'))
        belt=add('Lap belt',pan)
        if not first and int(n[:-1]) in (10,21):
            # Keep the belt and buckle on the fitted sheet, clear of the
            # folded throw, even at the short bulkhead positions.
            p,h,x,_,a=travel('11A')
            ratio=(pivot+span-foot)/(p+h-a)
            center=foot+((p+.038+x)*.5-a)*ratio
            slide_x=(center-(tail+front)*.5)*depth/(tail-front)
            at(belt,0,lerp(0,slide_x,'min(1,max(0,25*u-20.6))'))
            size(belt,0,lerp(1,ratio*(p+.038-x)/(tail-front),'min(1,max(0,25*u-20.6))'))
        for stage in (1,2):
            token=(k,'slide',stage)
            if token not in extras:extras[token]=slide(k,stage,mats)
            runner=add('Recliner slide '+str(stage),shell,extras[token])
            runner.location.y=oy
            at(runner,0,lerp(0,(front+.215)*stage*.5,carriage))
            show(runner,.002)
        leg=add('Calf rest',rail)
        at(leg,0,lerp(-.279-x0,front+.011-pivot,carriage))
        at(leg,2,lerp(.344-z0,-.034,t))
        angle(leg,1,lerp(CALF,pi/2,t))
        size(leg,2,lerp(1,(front+.011-toe)/.222,carriage))
        size(leg,1,lerp(1,.91 if first else .87,'min(1,5*u)'))
        if first:
            lower=add('Arm sleeve',shell)
            size(lower,2,lerp(1,.716,t))
            at(lower,2,lerp(0,.0115,t))
            cap=add('Arm cap',shell)
            at(cap,2,lerp(0,-.17,t))
            keys=add('Keypad',shell)
            at(keys,2,lerp(0,.09,t))
            size(keys,2,lerp(1,.624,t))
            if n[-1]=='D':
                if 'divider' not in extras:extras['divider']=divider(mats)
                partition=add('Double divider',shell,extras['divider'])
                partition.location=(0,.51,.707)
                size(partition,2,'max(.0001,min(1,1.25*u))')
                show(partition,.001)
            if 'screen' not in extras:extras['screen']=screen(mats)
            blind=add('Privacy blind',shell,extras['screen'])
            blind.location.y=-.407*e
            at(blind,2,lerp(.696,.524,t))
            size(blind,2,'max(.0001,min(1,1.25*u))')
            show(blind,.001)
        variant=(k,e if first else 0)
        if variant not in extras:extras[variant]=bedding(k,e,mats)
        sheet=add('Turndown',shell,extras[variant])
        sheet.location=(foot,oy,z0+.003)
        size(sheet,0,lerp(.001,(pivot+span-foot)/(1.63 if first else 1.37),linen))
        size(sheet,2,'max(.002,min(1,21*u-16.8))')
        show(sheet,.801)
        drape(belt,sheet,ctrl,drive,first)
    print('Lie-flat positions',len(layout()),'seat units,',len(shared),'linked patterns',flush=True)
