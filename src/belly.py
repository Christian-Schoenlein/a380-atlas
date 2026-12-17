"""Broad fuselage-to-wing canoe, chine panels, overwing fillet and pack vents."""
from studio import *
from section import *
import joints
from foils import wing,chord
from outlines import box_contour

# X / projected beam / keel / upper lip / waterline of max breadth.
_ST=[(15.27,1.77,2.553,3.54,3.18),(15.6,2.12,2.49,3.79,3.40),(16.4,2.56,2.439,4.27,3.62),
(17.2,2.87,2.406,4.66,3.82),(18.3,3.19,2.393,4.97,3.91),(19.6,3.385,2.27,5.08,4.0),
(21.3,3.47,2.109,5.215,4.03),(23.1,3.535,1.95,5.281,3.95),(25.3,3.596,1.827,5.255,3.833),
(27.75,3.743,1.724,5.17,3.642),(29.74,3.893,1.691,5.087,3.608),(31.842,4.029,1.665,5.071,3.565),
(34.15,4.186,1.675,5.016,3.52),(35.9,4.255,1.706,4.948,3.48),(37.38,4.307,1.755,4.756,3.399),
(38.91,4.231,1.82,4.823,3.40),(40.53,4.002,1.908,4.954,3.492),(42.17,3.715,2.019,5.027,3.58),
(43.93,3.461,2.163,4.811,3.551),(45,3.201,2.25,4.499,3.431),(46.1,2.776,2.277,4.06,3.264),
(46.97,2.143,2.367,3.625,3.0),(47.37,1.678,2.454,3.31,2.844),(47.84,.99,2.657,3.065,2.842)]
_vals=list(zip(*_ST))
_curves=[Spline(_vals[0],y) for y in _vals[1:]]
@lru_cache(maxsize=16384)
def info(x):return [f(x) for f in _curves]
def canoe(x,t,s):
    w,lo,hi,z0=info(x)
    yf=half(x,hi)-.035
    if t<0:
        u=-t
        k=.36+.39*(1-trans(17,35,x)*trans(46,37,x))
        y=w*(1-u**1.95)**.48
        y*=1-.011*u
        # Flat keel and radiused lower chine.
        z=lo+(z0-lo)*(1-u**k)**1.37
    else:
        z=mix(z0,hi,1-(1-t)**1.42)
        y=w+(yf-w)*t**1.6
    return (x,y*s,z)
@lru_cache(maxsize=32768)
def keel(x,y):
    # Invert the inboard half of the section for conformal hatches.
    w,lo,hi,z0=info(x)
    a=0.;b=1.
    for _ in range(13):
        t=(a+b)*.5
        if w*(1-t**1.95)**.48*(1-.011*t)>abs(y):a=t
        else:b=t
    return canoe(x,-t,1)[2]

def build():
    c=collection('04   Wing root & fairing')
    for s,where in [(-1,'Port'),(1,'Starboard')]:
        col=collection(where+' • Canoe',c)
        b=Batch()
        ts=[-cos(u*pi/2)**3.6 for u in np.linspace(0,1,71)[:-1]]+list(np.linspace(0,1,33))
        # Sample bottom to top along each side.
        rows=[[canoe(x,t,s) for t in ts] for x in np.linspace(15.27,47.84,245)]
        b.grid(rows,P.white2,rev=s<0)
        joints.trim(b,joints.ventral)
        b.finish(where+' • Belly fairing',col)
        j=Batch()
        for x in [17.02,18.64,20.15,21.82,23.5,25.39,27.56,28.81,30.18,31.54,33.68,35.54,36.98,39.46,41.13,42.68,44.22,45.77]:
            j.tube([canoe(x,t,s) for t in ts],.0053,P.seam,6)
        for t in [-.991,-.722,-.173,.58,.905]:
            j.tube([canoe(x,t,s) for x in np.linspace(16.1,47.15,168)],.0046,P.subtle,6)
        # Aerodynamic saddle between the wing upper surface and the fuselage.
        def fillet(x,u):
            a=chord(3.43)[0];b=sum(chord(3.43))
            fade=trans(17.65,22,x)*trans(39.2,35.3,x)
            zhi=wing(x,3.5,True)+.39*fade
            if x<a:zhi=mix(4.44,zhi,trans(17.65,a,x))
            if x>b:zhi=mix(zhi,4.63,trans(b,39.2,x))
            y0=half(x,zhi)-.023
            y1=y0+1.23*fade+.09
            y=mix(y0,y1,u*u*.73+.27*u)
            z=wing(x,y,True)+(zhi-wing(x,y0,True))*(1-u)**2-.032*u
            if x<chord(y)[0]:z=mix(z,zhi-.21*u,trans(chord(y)[0],chord(y)[0]-.7,x))
            return x,s*y,z
        xx=np.linspace(18.86,36.676,151)
        rows=[[fillet(x,u) for u in np.linspace(0,1,15)] for x in xx]
        j.grid(rows,P.white,rev=s>0)
        for endrow in (rows[0],rows[-1]):
            j.poly(endrow+[(endrow[-1][0],endrow[-1][1],endrow[-1][2]-.15),(endrow[0][0],endrow[0][1],endrow[0][2]-.24)],P.white2,True)
        j.tube([fillet(x,.77) for x in xx],.006,P.seam,6)
        # Outflow grilles and paired scoops. Long axis is chordwise.
        for x0,y0,l,w in [(19.82,1.57,1.18,.52),(21.64,2.29,1.23,.53),(23.91,1.6,1.34,.687),(41.55,.97,1.044,.44),(43.24,2.11,1.17,.54)]:
            p=box_contour(x0,y0*s,l,w,.068,n=6,pitch=.072)
            convert=lambda x,y,o:(x,y,keel(x,y)-o)
            j.tube([convert(x,y,.012) for x,y in p],.018,P.al,7,True)
            xx=np.linspace(x0-l*.464,x0+l*.464,15);yy=np.linspace(y0-w*.45,y0+w*.45,9)
            j.grid([[convert(x,s*y,.013) for y in yy] for x in xx],P.dark,rev=s<0)
            for x in xx:
                j.grid([[convert(x+dx,s*y,d) for y in yy] for dx,d in [(-.02,.022),(.0,.046),(.034,.042)]],P.al,rev=s<0)
        for x0,y0 in [(27,.922),(29.7,1.48),(31.5,1.43),(39.5,1.16),(43.74,.827)]:
            p=box_contour(x0,y0*s,.92,.674,.099,n=7)
            j.tube([(x,y,keel(x,y)-.003) for x,y in p],.006,P.trim,6,True)
            for x,y in p[::5]:j.ball((x,y,keel(x,y)-.007),(.013,.013,.005),P.rivet,8,4)
        joints.trim(j,joints.ventral)
        j.finish(where+' • Pack outlets, saddle & door lines',col)

