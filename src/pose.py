"""Native Blender shape keys for painted surfaces, hinges and associated controls.
Vertices are projected onto the measured span stations before shaping. Applying
the two trigonometric terms separately makes the deflection continuous, including
the moving paint, rods, seals, local ribs and flight-deck controls.
"""
from studio import *
from functools import lru_cache

def smooth(a,b,x):
    k=np.clip((x-a)/(b-a),0.,1.)
    return k*k*(3-2*k)

def selection(n):
    if (n in ('Upper rudder','Lower rudder') or n.startswith(('Crane • ','Vertical • bonding joints','Fin • Upper rudder','Fin • Lower rudder'))):return 'Rudder'
    if n.startswith(('Port • ','Starboard • ')) and (' elevator' in n or 'Hinge detailing' in n):return 'Elevator'
    if (' • Aileron ' in n or 'Flap and aileron skeletons' in n or 'Field, seams, tank lids' in n or (' • Movement caution.' in n and n.endswith(('006','007','008')))):return 'Ailerons'
    if n.startswith('FD · '):
        if 'CAPT • priority sidestick' in n:return 'Sidestick'
        if ' • pedal ' in n:return 'Pedals'
        if ' • steering tiller' in n:return 'Tiller'
        if 'Thrust lever' in n:return 'Thrust'
        if 'Flap gate' in n:return 'Flap lever'
        if 'Speedbrake gate' in n:return 'Spoiler lever'
    if n.startswith('NLG  ') and ('Axle,' in n or 'Steering power' in n):return 'Steering'
    if n.startswith('NLG 01 '):return 'Nose wheels'
    return None

@lru_cache(maxsize=3)
def columns(kind):
    from tail import horizontal,vertical
    from foils import chord,foil
    from wings import trailing
    rows=[]
    if kind=='Rudder':
        for z in np.linspace(9.23,24.20,1510):rows.append((z,vertical(z)[1],0))
    if kind=='Elevator':
        for y in np.linspace(0,15.2,1521):
            a,b,l,h=horizontal(y)
            rows.append((y,a+.72*(b-a),(l+h)/2))
    if kind=='Ailerons':
        for y in np.linspace(25.15,35.65,1051):
            a,c=chord(y);f=trailing(y)
            rows.append((y,a+f*c,(foil(f,y,True)+foil(f,y))/2))
    return np.array(rows).T

def sculpt(ob,kind,driver,original_name=None):
    from lift_cycle import positions
    n=original_name or ob.name
    p=positions(ob).astype('d')
    x,y,z=p.T
    mat=ob.matrix_world.inverted_safe()
    result=0
    def add(key,prop,expr,local):
        nonlocal result
        if np.max(np.abs(local))<.000001:return
        if result==0:
            ob.data=ob.data.copy()
            ob.shape_key_add(name='Neutral',from_mix=False)
        coords=(p+local)@np.asarray(mat)[:3,:3].T+np.asarray(mat)[:3,3]
        shp=ob.shape_key_add(name=key,from_mix=False)
        shp.slider_min=-1.;shp.slider_max=1.
        shp.data.foreach_set('co',np.ascontiguousarray(coords,dtype='f').ravel())
        driver(shp,'value',None,prop,expr)
        result+=1
    def rotate(prop,weight,pivot,axis,angle):
        arm=(p-pivot)*np.asarray(weight).reshape((-1,1))
        a=np.cross(np.asarray(axis),arm)
        b=np.cross(np.asarray(axis),a)
        add(prop+' • tangent',prop,'sin('+str(round(radians(angle),8))+'*u)',a)
        add(prop+' • arc',prop,'1-cos('+str(round(radians(angle),8))+'*u)',b)
    if kind in ('Rudder','Elevator','Ailerons'):
        stations,hinges,center=columns(kind)
        span=z if kind=='Rudder' else np.abs(y)
        h=np.interp(span,stations,hinges)
        h2=np.interp(span,stations,center)
        # Recessed roots, keep the short elastic seals in the hinge gap.
        r=smooth(-.004,.166 if kind!='Rudder' else .217,x-h)
        if kind=='Rudder':
            r*=smooth(9.772,10.06,z)
            rotate(kind,r,np.stack([h,h2,z],1),(0,0,1),14.)
        elif kind=='Elevator':
            r*=((span>1.675)&(span<14.706))
            rotate(kind,r,np.stack([h,y,h2],1),(0,1,0),-12.)
        else:
            r*=((span>25.592)&(span<35.281))
            rotate(kind,r,np.stack([h,y,h2],1),(0,1,0),-14.*np.sign(y.mean()))
    elif kind=='Sidestick':
        low=smooth(6.395,6.432,z)
        rotate('Ailerons',low,(2.949,-1.052,6.422),(1,0,0),-11.)
        rotate('Elevator',low,(2.949,-1.052,6.422),(0,1,0),11.)
    elif kind=='Tiller':
        side=-1 if 'CAPT' in n else 1
        rotate('Steering',smooth(6.402,6.413,z),(2.915,1.257*side,6.392),(0,0,1),-26.)
    elif kind=='Pedals':
        # The toe rests and rod ends work as a pair. Leave the floor plates fixed.
        dir=1 if n.endswith(' R') else -1
        rotate('Rudder',smooth(5.93,6.002,z),(2.25,0.,6.172),(0,1,0),11.*dir)
    elif kind=='Thrust':
        rotate('Thrust',1.,(2.889,0.,6.173),(0,1,0),-16.2)
    elif kind.endswith('lever'):
        flap=kind.startswith('Flap')
        y0=.165 if flap else -.165
        # Select the linked grip and stem by connectivity, not a crop through
        # the stem. The gate labels and all five detents stay in the pedestal.
        selection=(z>6.315)&(np.abs(y-y0)<.034)
        me=ob.data
        edges=np.empty((len(me.edges),2),'i4')
        me.edges.foreach_get('vertices',edges.ravel())
        while True:
            l,r=edges[(selection[edges[:,0]]!=selection[edges[:,1]])].T
            if len(l)==0:break
            selection[l]=True;selection[r]=True
        assert np.mean(selection)<.57
        add(kind,'High lift' if flap else 'Spoilers','u',selection[:,None]*np.array([.060,0,0]))
    elif kind in ('Nose wheels','Steering'):
        f=1. if kind=='Nose wheels' else 1.-smooth(1.476,1.72,z)
        rotate('Steering',f,(4.972,0.,0.),(0,0,1),-21.)
    return result
