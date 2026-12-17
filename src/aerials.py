"""Fuselage aerials, low-profile antenna fairings, beacons and external lights."""
from studio import *
from section import *
import joints
def build():
    c=collection('06   Aerials & exterior lighting')
    b=Batch()
    def pad(x,y,r,d,h,m=P,up=True,slope=0):
        s=1 if up else -1
        z0=surface(x,y,up)
        if not up and 18<x<46:
            from belly import keel
            z0=keel(x,y)
        ring=[]
        for t,k in [(-.022,1),(.025,1),(.084,.966),(.245,.85),(.44,.699),(.627,.566),(.785,.432),(.91,.303),(.99,.118),(.999,.024)]:
            row=[]
            for a,l in circle(52):
                x0=x+a*k*r+t*slope;y0=y+d*l*k
                base=surface(x0,y0,up) if up or x<17 or x>46 else z0
                row.append((x0,y0,mix(base,z0,t)+s*h*t))
            ring.append(row)
        b.grid(ring,P.white if m==P else m,True,rev=s<0)
        b.poly(ring[-1],P.white if m==P else m,rev=s<0)
        b.tube(ring[1],.0053,P.seam,6,True)
        return z0
    def blade(x,y,h,w,rake,up=True):
        s=1 if up else -1
        z0=pad(x,y,.72*w,.074,.042,P.al,up)
        rows=[]
        for a,k in [(0,1),(.061,.95),(.18,.868),(.827,.591),(.938,.542),(.987,.459),(1,.315)]:
            rows.append([(x+w*.5*u*k+rake*a,y+.032*v*k,z0+s*(.021+a*h)) for u,v in circle(24)])
        b.grid(rows,P.white,True,rev=not up,cap=True)
        b.tube(rows[-3],.0035,P.seam,6,True)
    # Airbus AC 2-11-0 and visible antenna fits. Fairings vary in service.
    for x,y,h,w,rake,up in [(15.567,0,.603,.364,.36,True),(31.427,0,.593,.368,.329,True),(52.565,0,.387,.284,.16,True),(55.306,0,.781,.38,.84,True),(16.52,0,.564,.34,.284,False),(12.177,-.273,.238,.238,.175,False),(13.77,.27,.249,.246,.149,False)]:
        blade(x,y,h,w,rake,up)
    pad(17.943,0,.916,.566,.303,P.white,True,.111)
    pad(47.78,0,1.485,.836,.401,P.white,True,.078)
    for x,y in [(9.215,.39),(9.624,-.27),(11.541,0),(13.692,0),(28.583,.273),(30.21,.26)]:
        pad(x,y,.163,.136,.065,P.white2)
    for x,y in [(7.992,0),(9.314,-.113),(46.708,.306),(47.352,-.173),(48.542,.304),(49.068,-.173),(49.85,.29),(50.5,-.17)]:
        pad(x,y,.153,.127,.039,P.al,False)
    glow=mat('Beacon • vermilion','fe1420',.18,.27,emit=1.84,coat=.66)
    for x,y,up in [(24.558,-.242,True),(25.107,.204,True),(23.553,0,False)]:
        z=pad(x,y,.175,.136,.046,P.nickel,up)
        b.ball((x,y,z+(.061 if up else -.061)),(.099,.088,.059),glow,22,10)
    for s in [-1,1]:
        for x,z in [(17.509,5.082),(7.62,4.592),(43.67,4.812)]:
            y=s*half(x,z)
            b.ball((x,y,z),(.096,.031,.072),P.al,20,10)
            b.ball((x-.006,y+s*.017,z),(.073,.022,.054),P.gloss,20,10)
            b.ball((x+.014,y+s*.033,z),(.027,.011,.029),P.lamp,16,8)
        for x in [9.47,45.942]:
            z=4.985
            p=at_z(x,z,s,.017)
            b.box(p,(.222,.063,.072),P.al,.022,(s*.337,0,0))
            b.box((x,p[1]+s*.03,z-.013),(.143,.018,.036),P.gloss,.006,(s*.337,0,0))
    joints.trim(b,lambda x,y,z:joints.dorsal(x,y,z) if z>7 else joints.ventral(x,y,z))
    b.finish('Blade aerials, SATCOM, Wi-Fi fairing, strobes & sensors',c)

