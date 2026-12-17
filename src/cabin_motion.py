"""Fittings in the companion aircraft. Metres in each chair's local axes.

The passenger-seat meshes are split on the original generator's part boundaries.
No material, stitching or number plate is redrawn for the animated assembly.
"""
import bpy,math,os,re
import numpy as np
from mathutils import Vector
from math import pi,atan2
from functools import lru_cache
from studio import Batch,collection,mat,P
import seats,ceiling,skin
from section import angle
from outlines import windows

def install(prop):
    for d in ('Main','Upper'):
        prop(d+' bins',0,1,'Raise the hinged overhead locker lids on the '+d.lower()+' deck.')
        prop(d+' shades',0,1,'Lower the window shades on the '+d.lower()+' deck.')
    prop('Economy trays',0,1,'Turn each latch and swing down the usable Economy tables on the two decks.')
    prop('Premium trays',0,1,'Raise the padded covers, draw the folded tables from the armrests, then unfold them.')

@lru_cache(None)
def tables():
    records={r[0]:r[1:] for r in seats.layout() if r[1] in 'YW'}
    out={}
    for key,(k,(x,y,z),yaw,p,e,v) in records.items():
        follower=''
        if k=='Y':
            after=[(abs(y-yy),n) for n,(c,(xx,yy,zz),*_) in records.items()
                if c=='Y' and .68<xx-x<.9 and zz==z and abs(y-yy)<.267]
            if not after:continue
            follower=min(after)[1]
            if int(key[:-1])==98:
                if key[-1]=='F':continue
                follower='99'+key[-1]
        inward=1 if k=='Y' or key[-1] in 'ADFH' else -1
        out[key]=(k,p,e,v,inward,follower)
    return out

def replace(n):
    return n in tables() or ' • Shade pulls' in n or ' • Stay arms & carry-ons' in n

def empty(name,col,par=None,pt=(0,0,0)):
    o=bpy.data.objects.new(name,None)
    col.objects.link(o)
    o.parent=par
    o.empty_display_size=.012
    o.location=pt
    return o

def part(name,col,mesh,par=None,pt=(0,0,0),control=None):
    o=bpy.data.objects.new(name,mesh)
    col.objects.link(o)
    o.parent=par
    o.location=pt
    if control:o['Cabin control']=control
    return o

def segment(name,col,mesh,a,b,control):
    o=part(name,col,mesh,a,control=control)
    c=o.constraints.new('STRETCH_TO')
    c.target=b;c.rest_length=1.;c.keep_axis='PLANE_X';c.volume='NO_VOLUME'
    return o

def split(o,k,p,e,v,inward):
    g=seats.Parts()
    seats.coach(g,k,p,e,v,inward)
    m=o.data
    assert len(g.v)==len(m.vertices) and len(g.f)==len(m.polygons),(o.name,len(m.vertices),len(g.v))
    # Keep the actual positions, including strut adjustments at the rear.
    a=np.zeros(len(g.v)*3,dtype=np.float32)
    m.vertices.foreach_get('co',a)
    a=a.reshape((-1,3))
    subset=[None]*len(g.v)
    for name,(u,z) in g.sections.items():subset[u:z]=[name]*(z-u)
    segments={}
    for key in [None,*g.sections]:
        f=seats.Parts()
        lookup={}
        for i,owner in enumerate(subset):
            if owner==key:lookup[i]=f.point(a[i],g.uv.get(i))
        for loop,idx in zip(g.f,g.mi):
            if subset[loop[0]]==key:
                f.f.append([lookup[i] for i in loop])
                f.mi.append(idx)
        mesh=bpy.data.meshes.new(m.name+' / '+(key or 'upholstery'))
        mesh.from_pydata(f.v,[],f.f)
        for material in m.materials:mesh.materials.append(material)
        mesh.polygons.foreach_set('use_smooth',[True]*len(f.f))
        mesh.polygons.foreach_set('material_index',f.mi)
        if f.uv:
            lay=mesh.uv_layers.new(name='Inlay')
            lay.data.foreach_set('uv',[x for poly in f.f for i in poly for x in f.uv.get(i,(0,0))])
        mesh.update()
        segments[key]=mesh
    assert sum(len(piece.polygons) for piece in segments.values())==len(m.polygons)
    return segments

def rod(kind):
    b=Batch()
    if kind=='Table':
        for y,z,r,m in [(0,.69,.012,P.trim),(.08,.14,.0129,P.nickel),(.68,.728,.013,P.gloss),(.715,1,.008,P.nickel)]:
            b.cylinder((0,y,0),(0,z,0),r,m,12)
        for y in (.018,.974):
            b.cylinder((0,y,-.018),(0,y,.018),.012,P.trim,12)
            b.cylinder((0,y,-.019),(0,y,.019),.007,P.nickel,10)
    else:
        for y,z,r,m in [(0,.58,.008,P.trim),(.12,.49,.0085,P.al),(.57,.60,.009,P.dark),(.588,1,.0055,P.nickel)]:
            b.cylinder((0,y,0),(0,z,0),r,m,10)
        for y in (.029,.979):
            b.cylinder((-.008,y,0),(.008,y,0),.009,P.al,10)
            b.cylinder((-.01,y,0),(.01,y,0),.0055,P.trim,9)
    m=bpy.data.meshes.new('Cabin joint • '+kind)
    m.from_pydata(b.v,[],b.f)
    for ma in b.mats:m.materials.append(ma)
    m.polygons.foreach_set('use_smooth',b.s)
    m.polygons.foreach_set('material_index',b.i)
    m.update()
    return m

def trays(source,parent,drive):
    cols={k:collection(k+' fittings',parent) for k in ('Economy','Premium')}
    cache={};shared={}
    strut=rod('Table')
    for key,(k,p,e,v,inward,follower) in tables().items():
        src=source[key]
        if src.data not in cache:cache[src.data]=split(src,k,p,e,v,inward)
        sections=cache[src.data]
        label='Economy' if k=='Y' else 'Premium'
        ctrl=label+' trays'
        c=cols[label]
        anchor=part(key,c,sections[None])
        anchor.matrix_world=src.matrix_world.copy()
        anchor['Source object']=key
        anchor['seat_id']=key
        anchor['travel_class']=src['travel_class']
        def portion(name,desc,par,pivot):
            mark=(k,p if k=='W' else 0,e if k=='W' else 0,inward,name)
            data=shared.setdefault(mark,sections[name])
            o=part(desc+' • '+key,c,data,par,-Vector(pivot),ctrl)
            o['Cabin station']=key
            o['Serves']=follower or key
            return o
        def tween(a,b):return f'min(1.0,max(0.0,(u-{a})/{b-a:.6f}))'
        if k=='Y':
            z=.949-.239
            pivot=(.272+.165*(z-.5)+.013,0,z)
            hinge=empty('Lower rail • '+key,c,anchor,pivot)
            drive(hinge,'rotation_euler',1,ctrl,f'{atan2(1.,.165)}*'+tween(.205,.96))
            portion('tray','Seatback tray',hinge,pivot)
            latch=(.272+.165*.464+.034,0,.964)
            arm=empty('Release • '+key,c,anchor,latch)
            drive(arm,'rotation_euler',0,ctrl,'1.570796327*'+tween(.0,.19))
            portion('catch','Tray latch',arm,latch)
        else:
            y=-inward*(p*.5-(.038 if not e else .011))
            # The lid can close behind the raised table. The four stages
            # reverse in the opposite order when the slider is lowered.
            lid=(0,y-inward*.035,.672)
            cap=empty('Arm pad • '+key,c,anchor,lid)
            drive(cap,'rotation_euler',0,ctrl,str(inward*1.564)+'*('+tween(0,.162)+'-'+tween(.736,.935)+')')
            portion('cover','Table well cover',cap,lid)
            pivot=(-.047,y,.3875)
            carriage=empty('Rising joint • '+key,c,anchor,pivot)
            drive(carriage,'location',2,ctrl,'.3875+.397*'+tween(.17,.48))
            drive(carriage,'location',0,ctrl,'-.047-.264*'+tween(.463,.736))
            drive(carriage,'rotation_euler',0,ctrl,str(-inward*pi*.5)+'*'+tween(.524,.762))
            portion('leaf0','Inner leaf',carriage,pivot)
            mid=empty('Folding hinge • '+key,c,carriage,(0,0,.211))
            drive(mid,'rotation_euler',0,ctrl,str(-inward*pi)+'*'+tween(.757,1.))
            portion('leaf1','Outer leaf',mid,(-.047,y,.5985))
            base=empty('Console pin • '+key,c,anchor,(-.237,y,.46))
            upper=empty('Extending table pin • '+key,c,carriage,(-.159,inward*.014,-.001))
            support=segment('Table pedestal • '+key,c,strut,base,upper,ctrl)
            support['Cabin station']=key
    print('Armrests',sum(t[0]=='W' for t in tables().values()),'Seatback tables',sum(t[0]=='Y' for t in tables().values()),'linked sets',len(cache),flush=True)


def bins(source,parent,joints,drive):
    col=collection('Overhead lockers',parent)
    stays=rod('Locker')
    count=0
    bags=Batch()
    ceiling.C.dark=P.dark
    ceiling.C.grip=P.gasket
    for name,lid in source.items():
        if 'pose_delta' not in lid:continue
        deck=ceiling.M if name[0]=='M' else ceiling.U
        side=-1 if name[1]=='L' else 1
        outer=name[2]=='O'
        station=lid.location.x
        opened=name.endswith(' • open')
        ctrl=('Main' if deck==ceiling.M else 'Upper')+' bins'
        # Mesh origins already sit on the shared hinge line. A display lid
        # on the parked model has its open rotation in its vertex positions.
        ob=lid.copy()
        ob.name=name
        joints.objects.link(ob)
        ob['Source object']=name
        ob['Cabin control']=ctrl
        rise=(-side if outer else side)*abs(lid['pose_delta'])
        drive(ob,'rotation_euler',0,ctrl,f'{rise}*u'+(f'+({lid["pose_delta"]})' if opened else ''))
        count+=1
        if opened:
            ceiling.showcase(bags,station,side*2.445,deck+2.015,side)
        # One telescoping damper on each rib, with its own local anchor
        # under the lid. Transform back through the baked open angle once.
        from mathutils import Matrix
        unbake=Matrix.Rotation(-lid['pose_delta'] if opened else 0.,3,'X')
        for s in (-1,1):
            x=station+s*(lid.dimensions.x*.5-.021)
            start=ceiling.atbin(x,.274,2.053,outer,deck,side)
            tip=ceiling.atbin(x,.621,2.153,outer,deck,side)
            a=empty('Barrel • '+name,col,None,start)
            b=empty('Upper lug • '+name,col,ob,unbake@(Vector(tip)-lid.location))
            segment('Bin stay • '+name,col,stays,a,b,ctrl)
    bags.finish('Carry-ons • Row 71',col)
    assert count==182,count
    print('Hinged bins',count,flush=True)

def shades(source,parent,drive):
    col=collection('Window blinds',parent)
    count=0
    textile=mat('Cabin • Fluted blind','e5e3db',.48,.01,noise=(385,.09,.00025))
    for deck in ('M','U'):
        level=6.187 if deck=='M' else 8.951
        half=(.395 if deck=='M' else .369)/2
        ctrl=('Main' if deck=='M' else 'Upper')+' shades'
        for side in (-1,1):
            xs=[x for x in windows(deck) if not skin.plugged(deck,x)]
            count+=len(xs)
            for i in range(0,len(xs),10):
                # Lay the shade between the reveal and the pressure pane.
                # Three intermediate surface samples keep the lower pull on
                # the tapering cabin wall, even at the forward windows.
                def rows(f):
                    g=Batch()
                    for x in xs[i:i+10]:
                        top=level+half*.996
                        tip=level+half*(.868-1.812*f)
                        def at(q,h,d):
                            t=angle(x+q,h)
                            return skin.lpos(x+q,t,side,d)
                        contour=[(-.148,.099),(-.137,.101),(-.112,.101),(-.056,.101),
                                 (0,.101),(.056,.101),(.112,.101),(.137,.101),(.148,.099)]
                        rings=[]
                        for h in np.linspace(tip,top,9):
                            # Cache the horizontal rails for both faces.
                            rail=[at(q,h,d) for q,d in contour]
                            rings.append(rail+[(px,py+side*.003,pz) for px,py,pz in reversed(rail)])
                        g.grid(rings,textile,True,rev=side>0,cap=True)
                        for dz,r,ma in [(.005,.0046,P.sill),(.01,.003,P.liner),(.017,.00085,P.white2)]:
                            g.tube([at(q,tip+dz,.105) for q,d in contour],r,ma,8)
                        # A scooped central lock and two aluminium pins.
                        y=at(0,tip,.131)[1]
                        g.box((x,y,tip+.005),(.098,.053,.017),P.wall,.006,seg=2)
                        g.box((x,y-side*.021,tip+.001),(.064,.021,.014),P.satin,.005,seg=1)
                        for q in (-.037,.037):
                            g.cylinder((x+q,y-side*.025,tip+.005),(x+q,y-side*.027,tip+.005),.0032,P.trim,8)
                    return g
                label=deck+('L' if side<0 else 'R')+' • Shades '+str(i+1).zfill(2)
                b=rows(0.)
                obj=b.finish(label,col)
                obj['Window count']=len(xs[i:i+10])
                obj.shape_key_add(name='Raised')
                for t in range(1,5):
                    key=obj.shape_key_add(name='Height / '+str(t*25),from_mix=False)
                    key.data.foreach_set('co',np.asarray(rows(t*.25).v,dtype=np.float32).ravel())
                    drive(key,'value',None,ctrl,'max(0.,1.-abs(4.*u-'+str(t)+'.))')
    assert count==202,count
    print('Window shades',count,flush=True)

def build(source,parent,joints,drive):
    parent.color_tag='COLOR_04'
    trays(source,parent,drive)
    bins(source,parent,joints,drive)
    shades(source,parent,drive)

