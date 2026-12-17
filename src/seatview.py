"""Eye positions in seat-local metres, composed with actual assembly transforms.
The eye height is an assumed seated adult viewpoint. It does not specify a real
passenger's stature. Azimuth eases toward the window on the outermost seats.
"""
from math import sin,cos,radians

def eye(ident,cabin,xf):
    letter=ident[-1]
    y=0.
    extra=0.
    x,z={'Economy':(-.057,1.170),'Premium Economy':(-.060,1.193),
         'First':(-.026,1.216),'Business':(-.048,1.195)}[cabin]
    if cabin=='First':
        y=.048 if letter in 'AG' else -.048
    if cabin=='Business':
        extra=-.132 if letter in 'ACD' else .132
        x,y=.005+x*cos(extra),x*sin(extra)
    position=[float(xf[k][0]*x+xf[k][1]*y+xf[k][2]*z+xf[k][3]) for k in range(3)]
    window=letter in 'AK'
    tilt=radians(-9 if cabin in ('Economy','Premium Economy') else -7)
    inward=1 if letter in 'ADHJ' else -1
    # In aircraft axes the line of sight is forward (-X). Positive yaw
    # rotates that line to port, negative yaw to starboard.
    yaw=extra+(radians(24.5 if cabin!='First' else 18.) if window else radians(5.5))*inward
    forward=(-cos(yaw)*cos(tilt),-sin(yaw)*cos(tilt),sin(tilt))
    direction=[float(sum(xf[k][j]*forward[j] for j in range(3))) for k in range(3)]
    # People in the first row of each bank face a bulkhead rather than
    # a seat back. Centre the initial look on its screen, or turn towards
    # the aisle from the centre blocks. Position remains fixed in the chair.
    n=int(ident[:-1])
    sign=-1. if position[1]<0 else 1.
    lens=16.95 if window else 17.65
    def look(x,y,z):
        delta=[a-b for a,b in zip((x,y,z),position)]
        d=sum(t*t for t in delta)**.5
        return [v/d for v in delta]
    if n in (10,21):
        # The paired consoles near the door stations use individual screens.
        if letter in 'DG':
            target=(23.869 if n==10 else 42.787,.331)
        else:
            target=(24.342 if n==10 else 42.4585,2.271 if window else 1.739)
        direction=look(target[0],sign*target[1],8.94)
        lens=17.4 if n==10 or letter in 'DG' else 15.75
    elif n in (50,60,88) and letter in 'ABCHJK':
        x,y,z={50:(7.832,2.24,6.469),60:(19.821,2.346,6.469),88:(47.088,2.375,6.469)}[n]
        direction=look(x,y*sign,z-.033)
        lens=15.8
    elif n==76 and letter in 'DEFG':
        # The forward view is the face of the mid-cabin washrooms. Look
        # across the aisle, or at the illuminated crane above the centre.
        outer=letter in 'DG'
        az,el,lens=(78.,-3.,17.2) if outer else (45.,42.,16.3)
        a,e=radians(az),radians(el)
        direction=[-cos(a)*cos(e),(sign if outer else -sign)*sin(a)*cos(e),sin(e)]
    elif n in (52,61,88,95) and letter in 'DEFG':
        if letter in 'DG':
            direction=look(position[0]-.67,sign*(1.343 if n==95 else 1.53),position[2]+.051)
        else:
            direction=look(position[0]-.475,0.,position[2]+.245)
        lens=15.9
    return dict(eye=position,direction=direction,lens=lens,
                deck='Main' if position[2]<7.9 else 'Upper',cabin=cabin)
