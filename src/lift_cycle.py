"""Additional kinematic stations for the optional moving exhibit.
All functions share the end points and the spanwise stations in deployed.py.
In-between sections illustrate travel along the tracks. The retracted and
extended surfaces of the study remain available in the original master.
"""
from studio import *
from foils import *
from wings import leading,trailing,spoiler

def contours(t):
    import deployed as d
    if t>=1:return d.slat,d.droop,d.lip,d.flap,d.raised
    # Keep both the nose seam and the folded rear spar of the skin on their
    # original contact lines. Run the exposed track forward on a slight arc.
    def nose(fn,y,u,v,s):
        x,z=fn(y,u,v)
        a,c=chord(y)
        f=u*(leading(y)-.0055/c)
        z0=mix(foil(f,y,False),foil(f,y,True),v)
        return mix(a+c*f,x,t)-s*t*(1-t)*.166,mix(z0,z,t)+s*t*(1-t)*.095
    def slat(y,u,v):return nose(d.slat,y,u,v,1.)
    def droop(y,u,v):return nose(d.droop,y,u,v,.156)
    def lip(y,u,v):
        # The lip becomes visible as the cove opens. At the retracted end it
        # sits just inside the leading edge. The overlap stays inside the wing.
        x,z=d.lip(y,u,v)
        a,c=chord(y);r=leading(y)
        k=t*.962+.038
        return mix(a+c*r,x,k),mix(mix(foil(r,y),foil(r,y,True),.457),z,k)
    def flap(y,u,v):
        x,z=d.flap(y,u,v)
        a,c=chord(y);f=trailing(y);length=(1-f)*c
        j=mix(f+.0055/c,1.,u)
        # Revolve the chord about the nose. A cubic fairing blends into the
        # two different airfoil sections at either end of the travel.
        start=d.flap(y,0,.473);end=d.flap(y,1,.473)
        at0=mix(foil(f,y),foil(f,y,True),.473)
        at1=mix(foil(1.,y),foil(1.,y,True),.473)
        phi0=atan2(at1-at0,length-.0055)
        phi1=atan2(end[1]-start[1],end[0]-start[0])
        phi=mix(phi0,phi1,t)
        r=mix(hypot(length-.0055,at1-at0),hypot(end[0]-start[0],end[1]-start[1]),t)
        # A small root relief avoids a spike at the first return.
        h=mix(foil(j,y),foil(j,y,True),.473+(v-.473)*trans(0,.039,u))
        arc=h-mix(at0,at1,u)
        bent=z-mix(start[1],end[1],u)
        x=mix(a+c*f+.0055,start[0],t)+r*u*cos(phi)+.05*sin(pi*t)
        z=mix(at0,start[1],t)+r*u*sin(phi)+mix(arc,bent,t)-.062*sin(pi*t)
        return x,z
    def raised(y,u,v):
        a,c=chord(y)
        f=spoiler(y);x=a+f*c;z=foil(f,y,True)
        length=c*(trailing(y)-f)
        tilt=radians(45.2-6.7*trans(24,33,y))*t
        H=(v-1)*mix(.036,.054-.031*u*u,t)
        x+=mix(.0055,.009,t)+(length-mix(.011,.025,t))*u*cos(tilt)-H*sin(tilt)
        z+=mix(.006,.054,t)+(length-.025)*u*sin(tilt)+H*cos(tilt)
        z+=(1-t)*(foil(f+(length*u+.0055-.011*u)/c,y,True)-foil(f,y,True))
        return x,z
    return slat,droop,lip,flap,raised

def part_type(name):
    if 'Ground spoilers' in name or 'Spoiler rods' in name:return 'Spoilers'
    return 'High lift'

def build_sample(source,t):
    """Same loft and hardware at each sample, including moving pin centres."""
    import exhibition,deployed
    from types import SimpleNamespace
    buffers={}
    def alloc(label):
        if label not in buffers:buffers[label]=bpy.data.collections.new('_sample '+label)
        return buffers[label]
    v=SimpleNamespace(library=alloc)
    e=SimpleNamespace(attached=source,clip=exhibition.clip)
    for s,k,side in [(-1,'L','Port'),(1,'R','Starboard')]:
        deployed.fore(v,s,k,side,t)
        deployed.rear(v,s,k,side,t)
        deployed.tracks(e,v,s,k,side,t)
    return buffers

def positions(ob):
    arr=np.empty(len(ob.data.vertices)*3,np.float32)
    ob.data.vertices.foreach_get('co',arr)
    m=np.asarray(ob.matrix_world,dtype='f')
    return arr.reshape((-1,3))@m[:3,:3].T+m[:3,3]

def bake(source,parent,driver,visibility,samples=6):
    """Make native shape keys and ordinary drivers. No scripts needed on load."""
    base=build_sample(source,1.)
    records={}
    for label,group in base.items():
        group.name='Moving • '+label
        parent.children.link(group)
        prop=part_type(label)
        records[label]=[]
        for ob in group.objects:
            visibility(ob,prop,True)
            if ob.matrix_world!=Matrix.Identity(4):
                ob.data.transform(ob.matrix_world)
                ob.matrix_world=Matrix.Identity(4)
                ob.data.update()
            records[label].append((ob,positions(ob)))
    keys=0
    for j in range(samples):
        t=max(.0005,j/samples)
        pose=build_sample(source,t)
        for label,group in pose.items():
            prop=part_type(label)
            assert len(group.objects)==len(records[label])
            for i,probe in enumerate(list(group.objects)):
                ob,base_co=records[label][i]
                coords=positions(probe)
                data=probe.data
                bpy.data.objects.remove(probe,do_unlink=True)
                if data.users==0:bpy.data.meshes.remove(data)
                assert coords.shape==base_co.shape,(ob.name,coords.shape,base_co.shape)
                if np.max(np.abs(coords-base_co))<1.e-6:continue
                if ob.data.shape_keys is None:ob.shape_key_add(name='Extended',from_mix=False)
                sample=ob.shape_key_add(name='Travel %02d   /   %02d'%(j,samples),from_mix=False)
                sample.data.foreach_set('co',coords.ravel())
                driver(sample,'value',None,prop,'max(0,1-abs('+str(samples)+'*u-'+str(j)+'))')
                keys+=1
            bpy.data.collections.remove(group)
        print('Wing sample',j+1,'of',samples,keys,'shape keys',flush=True)
    return [ob for entries in records.values() for ob,_ in entries]
