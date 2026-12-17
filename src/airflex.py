"""Couple the flying wing to moving surfaces with native shape keys.

The section datum and lifted pose match the airborne study. Bending the skin
alone would leave the structure, hydraulic lines, fasteners, flap carriages
and lettering behind. Instead every such mesh receives the same displacement
field in world coordinates. Displacement differences are also stored on the
existing assembly shape keys so a moving flap is bent at its current position.
"""
import numpy as np
import math
import airborne as wing

STATIONS=((1/3,'4.5*f*(3*f-2)*(f-1)'),(2/3,'-4.5*f*(3*f-1)*(f-1)'),(1.,'.5*f*(3*f-1)*(3*f-2)'))

def shorten(y):
    d=.083*wing.rise(y)
    return d,np.abs(y)-wing.position(y)-d

def bend(points,f):
    """Apply a fraction f of the nominal aerodynamic displacement."""
    v=points.copy()
    y=points[:,1];dz=points[:,2]-wing.neutral(y)
    r=wing.rise(y)
    slope=wing.gradient(y)*f
    c=1./np.sqrt(1.+slope*slope)
    d1=.083*r
    d2=np.abs(y)-wing.position(y)-d1
    v[:,1]-=np.sign(y)*(f*(d1+f*d2)+dz*(slope*c))
    v[:,2]+=r*f+dz*(c-1.)
    return v

def unbend(points):
    """Restore the shape before lift while preserving trims made in flight."""
    v=points.copy()
    y=points[:,1].copy()
    for _ in range(10):
        slope=wing.gradient(y)
        vertical=points[:,2]-wing.neutral(y)-wing.rise(y)
        y=points[:,1]+np.sign(y)*(np.abs(y)-wing.position(y)+vertical*slope)
    v[:,1]=y
    v[:,2]=wing.neutral(y)+(points[:,2]-wing.neutral(y)-wing.rise(y))*np.sqrt(1.+wing.gradient(y)**2)
    assert np.abs(wing.lift(v)-points).max()<2e-7
    return v

def coords(vertices):
    a=np.empty((len(vertices),3),'f')
    vertices.foreach_get('co',a.ravel())
    return a.astype('d')

def displacements(v,xf):
    p=v@xf[:3,:3].T+xf[:3,3]
    inv=np.linalg.inv(xf[:3,:3]).T
    return [(bend(p,f)-p)@inv for f,_ in STATIONS]

def keys(ob,driver,original):
    """original is a list of (shape, property, expression) triples.

    All keys are relative to the neutral source. In each polynomial, the
    mixed coefficient subtracts the bend of the neutral vertex, so the end
    configuration cannot count a displacement twice.
    """
    me=ob.data
    xform=np.array(ob.matrix_world,dtype='d')
    base=coords(me.vertices)
    offsets=displacements(base,xform)
    if np.max(np.abs(offsets[-1]))<1e-6:return 0
    if not me.shape_keys:ob.shape_key_add(name='Neutral',from_mix=False)
    ref=me.shape_keys.key_blocks[0]
    count=0
    def add(i,delta,prop=None,expr=None,tag=''):
        nonlocal count
        if np.max(np.abs(delta))<1e-6:return
        key=ob.shape_key_add(name='Bend '+str(i+1)+' / 3'+tag,from_mix=False)
        key.relative_key=ref
        key.slider_min=-2.;key.slider_max=2.
        key.data.foreach_set('co',np.ascontiguousarray(base+delta,dtype='f').ravel())
        scale=STATIONS[i][1]
        if prop:scale='('+expr+')*('+scale+')'
        driver(key,'value',None,prop,scale)
        count+=1
    for i,offset in enumerate(offsets):add(i,offset)
    for block,prop,expr in original:
        deformed=displacements(coords(block.data),xform)
        for i,offset in enumerate(deformed):
            add(i,offset-offsets[i],prop,expr,' • '+block.name)
    return count

def pivot(driver,ob,y):
    # The nacelle uses one tangent frame so the fan axes stay concentric.
    h=float(wing.neutral(y))
    d,e=shorten(y)
    sign=math.copysign(1.,y)
    driver(ob,'location',1,None,f'{y:.9f}-({sign*d:.10f}+f*({sign*e:.10f}))*f')
    driver(ob,'location',2,None,f'{h:.10f}+f*{wing.rise(y):.10f}')
    driver(ob,'rotation_euler',0,None,f'atan(f*({sign*wing.gradient(y):.12f}))')
    return (0.,y,h)
