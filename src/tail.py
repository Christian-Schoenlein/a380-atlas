"""Empennage and terminal cone, in aircraft coordinates."""
from studio import *
from section import *
from skin import fus_mark
import joints

def interp(data):
    cols=list(zip(*data));fns=[Spline(cols[0],arr) for arr in cols[1:]]
    return lru_cache(1024)(lambda t:tuple(f(t) for f in fns))

# Vertical fin silhouette, trailing rudder hinge, maximum half-thickness.
vertical=interp([(9.38,57.44,62.01,65.94,.671),(9.942,54.44,62.067,66.201,.673),
    (10.62,53.35,62.498,66.51,.638),(10.78,53.622,62.59,66.588,.611),
    (10.9,54.369,62.67,66.643,.606),(11.02,54.866,62.746,66.699,.602),
    (11.25,55.458,62.893,66.805,.593),(11.40,55.716,62.988,66.874,.587),
    (11.65,56.014,63.148,66.989,.578),(12.37,56.709,63.607,67.321,.551),
    (14,58.282,64.646,68.072,.489),(15.923,60.138,65.872,68.959,.417),
    (18,62.143,67.196,69.917,.367),(20,64.073,68.471,70.839,.32),
    (21,65.039,69.108,71.30,.296),(22,66.004,69.746,71.761,.272),
    (23,66.969,70.383,72.222,.249),(23.5,67.451,70.702,72.452,.237),
    (23.7,67.698,70.829,72.544,.232),(23.88,68.136,70.944,72.627,.228),
    (24,68.665,70.969,72.683,.183),(24.07,69.248,70.969,72.715,.098),
    (24.09,69.598,70.969,72.724,.032),(24.10,69.875,70.969,72.73,.005)])
horizontal=interp([(0,57.028,67.06,7.138,8.34),(2.3,58.78,67.901,7.275,8.329),
    (2.75,59.222,68.064,7.323,8.318),(3,59.526,68.155,7.392,8.32),
    (4,60.331,68.517,7.522,8.324),(6,61.85,69.242,7.783,8.484),
    (8,63.376,69.966,8.044,8.672),(10,64.899,70.691,8.306,8.861),
    (12,66.422,71.416,8.567,9.05),(13,67.187,71.778,8.697,9.14),
    (14,68.333,72.141,8.822,9.189),(14.5,69.347,72.322,8.898,9.186),
    (15,71.522,72.503,9.005,9.1),(15.175,72.508,72.566,9.05,9.055),(15.185,72.562,72.57,9.052,9.053)])

def thick(t):
    t=clamp(t)
    return 10*(.2969*sqrt(t)-.126*t-.3516*t*t+.2843*t**3-.1015*t**4)
def vpoint(x,z,s,o=0):
    le,hinge,te,r=vertical(z)
    return x,s*(thick((x-le)/(te-le))*r+o),z
def hpoint(t,y,up=True,o=0):
    x0,x1,lo,hi=horizontal(abs(y))
    return mix(x0,x1,t),y,(hi+lo)/2+(thick(t)*.5*(hi-lo)+o)*(1 if up else -1)

def fin(c):
    # Separate lower and upper rudders sit in rebates in the fin.
    lo,split,hi=9.38,15.923,24.10
    for where,a,b1,tail in [('Vertical stabiliser',lo,hi,False),('Lower rudder',lo,split-.008,True),('Upper rudder',split+.008,hi,True)]:
        b=Batch()
        zz=sorted(set(list(np.linspace(a,b1,ceil((b1-a)/.119)+1))+[z for z in np.arange(23.45,24.098,.013) if a<z<b1]+[z for z in np.arange(10.49,11.58,.025) if a<z<b1]))
        halves=[]
        for s in (-1,1):
            rows=[]
            for z in zz:
                le,h,te,r=vertical(z)
                x0,x1=(h+.004,te) if tail else (le,h-.004)
                xx=[mix(x0,x1,(.5-.5*cos(k*pi/68)) if not tail else k/28) for k in range(29 if tail else 69)]
                rows.append([vpoint(x,z,s) for x in xx])
            b.grid(rows,lambda j,k:P.nickel if k<=4 and not tail and zz[j]>11.18 else P.blue,rev=s>0)
            halves.append(rows)
        A,B=halves
        if tail:b.grid([[row[0] for row in A],[row[0] for row in B]],P.dark,s=False)
        b.grid([[row[-1] for row in A],[row[-1] for row in B]],P.bluelight,s=False,rev=True)
        for k in (0,-1):b.grid([A[k],B[k]],P.blue,s=False,rev=(k==0))
        joints.trim(b,joints.dorsal)
        b.finish(where,c)
    detailing=Batch()
    for s in (-1,1):
        fus_mark('Crane • '+('LH' if s<0 else 'RH'),c,'crane',lambda a,b:vpoint(63.52+a*1.14,14.564+b*1.14,s,.006),P.white,rev=s>0)
        # Panel lines on the stabilizer, segmented along the two rudders.
        zz=np.linspace(10.12,23.91,180)
        for u in [.145,.39,.62,1.0]:
            arr=[vpoint(mix(vertical(z)[0],vertical(z)[1],u),z,s,.003) for z in zz]
            detailing.tube(arr,.0026 if u!=1. else .0082,P.bluelight if u!=1. else P.dark,7)
        for z in [10.64,11.361,12.67,14.44,15.923,17.425,18.947,20.475,22.0,23.47,23.886]:
            le,h,te,r=vertical(z)
            arr=[vpoint(x,z,s,.004) for x in np.linspace(le+.08,te-.019,71)]
            detailing.tube(arr,.006 if z==15.923 else .00246,P.dark if z==15.923 else P.bluelight,6)
            for x in np.arange(le+.34,h-.059,.194):detailing.ball(vpoint(x,z,s,.006),(.005,.0046,.005),P.trim,6,3)
        for z in [12.4,13.69,15.51,16.33,18.95,21.37,22.89]:
            h=vertical(z)[1]
            detailing.tube([vpoint(h+u,z+.634*u,s,.009) for u in np.linspace(-.11,.11,7)],.019,P.bluelight,7)
    for z in [15.611,17.03,19.03,21.12,22.87,23.41]:
        x=vertical(z)[2]
        detailing.cylinder((x-.01,0,z),(x+.174,0,z+.045),.004,P.dark,8,.0021)
    detailing.ball((69.33,0,24.036),(.173,.113,.054),P.al,20,10)
    detailing.ball((69.367,0,24.067),(.097,.066,.032),P.lamp,20,10)
    joints.trim(detailing,joints.dorsal)
    detailing.finish('Vertical • bonding joints, beacon & static wicks',c)
    # Dorsal fairing over the fin root.
    b=Batch()
    for s in [-1,1]:
        rows=[]
        for x in np.linspace(53.4,66.58,142):
            y=(.11+.796*trans(53.4,58.77,x))*(1-.82*trans(59.3,66.61,x))
            z=section(x)[2]
            zl=z+.092+min(.48,max(0,(x-54)*.146))
            row=[]
            for j in range(22):
                u=j/21
                d=y*(1-.78*u)
                zw=surface(x,d)
                h=mix(zw-.003,zl,u*u*u)
                if x<55.52:h=mix(zw-.003,h,trans(53.41,55.64,x))
                row.append((x,d*s,h))
            rows.append(row)
        b.grid(rows,P.blue,rev=s<0)
    b.finish('Dorsal fillet • fin root',c)

def stabiliser(c,s):
    where='Port' if s<0 else 'Starboard'
    for name,y0,y1,ta,tb in [('Fixed tailplane',.66,14.7,0,.717),('Inner elevator',1.68,6.34,.72,1),('Outer elevator',6.35,14.7,.72,1),('Outboard cap',14.7,15.185,0,1)]:
        b=Batch()
        yy=np.linspace(y0,y1,ceil((y1-y0)/(.0125 if y0>14 else .123))+1)
        halves=[]
        for up in (True,False):
            rows=[]
            for y in yy:
                rows.append([hpoint(mix(ta,tb,(.5-.5*cos(k*pi/45))),s*y,up) for k in range(46)])
            b.grid(rows,lambda i,j:P.nickel if ta==0 and j<6 else (P.wing if ta==0 else P.wing3),rev=(s<0)==up)
            halves.append(rows)
        a,d=halves
        if ta!=0:b.grid([[r[0] for r in a],[r[0] for r in d]],P.trim,s=False,rev=s<0)
        b.grid([[r[-1] for r in a],[r[-1] for r in d]],P.trim,s=False,rev=s>0)
        for j in (0,-1):b.grid([a[j],d[j]],P.al,s=False,rev=(s>0)==(j==0))
        b.finish(where+' • '+name,c)
    b=Batch()
    for up in [True,False]:
        for t in [.026,.089,.235,.59,.718]:
            b.tube([hpoint(t,y*s,up,.003) for y in np.linspace(1.6,14.72,141)],.0066 if t==.718 else .0033,P.trim if t==.718 else P.seam,6)
        for y in [2.251,3.966,6.34,8.458,10.45,12.412,13.693,14.716]:
            b.tube([hpoint(t,y*s,up,.004) for t in np.linspace(.035,.997,62)],.0042,P.seam,7)
    for y in [8.569,10.4,12.375,13.738,14.475]:
        a=Vector(hpoint(.991,s*y,False))
        b.cylinder(a,a+Vector((.306,0,-.013)),.007,P.gloss,8,.003)
    x,y,z=hpoint(.568,s*6.92,True,.024)
    b.ball((x,y,z),(.235,.105,.068),P.al,18,8)
    b.ball((x-.051,y,z+.04),(.13,.088,.046),P.gloss,18,8)
    b.ball((x-.094,y,z+.065),(.068,.063,.024),P.lamp,18,8)
    # Tail plane-to-fuselage joint cover.
    contour=[]
    for j in range(73):
        t=.5-.5*cos(2*pi*j/73)
        x=58.15+9.92*t
        z=7.878+.125*t+(.706-.182*t)*sin(2*pi*j/73)
        contour.append(at_z(x,z,s,.022))
    b.tube(contour,.026,P.seam,9,True)
    b.finish(where+' • Hinge detailing & logo lamp',c)

def apu(c):
    b=Batch()
    def ring(x,w,h,zh,n=80):
        return [(x,w*u,zh+h*v) for u,v in circle(n)]
    b.grid([ring(70.348,.467,.798,8.365),ring(70.365,.454,.79,8.366),ring(70.405,.443,.761,8.363),ring(70.417,.431,.74,8.361)],P.al,True)
    b.grid([ring(70.417,.431,.74,8.361),ring(70.42,.372,.61,8.305),ring(70.434,.328,.333,8.219)],P.trim,True)
    b.grid([ring(70.41,.331,.337,8.222),ring(70.475,.326,.319,8.22),ring(70.488,.309,.303,8.22),ring(70.45,.296,.294,8.22),ring(69.54,.288,.281,8.22)],P.nickel,True)
    b.grid([ring(70.361,.298,.296,8.22),ring(69.461,.281,.279,8.22)],P.dark,True,rev=True)
    b.cylinder((69.46,0,8.22),(69.464,0,8.22),.286,P.dark,60)
    b.cylinder((69.454,0,8.22),(69.84,0,8.22),.138,P.trim,48,.067)
    b.ball((70.441,0,8.847),(.106,.133,.107),P.gloss)
    b.ball((70.499,0,8.847),(.085,.091,.08),P.lamp)
    # Side exhaust/vent, rear access fasteners and the tail cone parting lines.
    for s in [-1,1]:
        x,z=69.356,8.64
        p=[at_z(x+.154*a,z+.151*d,s,.013) for a,d in circle(36)]
        b.poly(p,P.dark,rev=s>0)
        b.tube(p,.014,P.al,8,True)
        for x in [65.719,67.338,68.244,69.81,70.239]:
            b.tube([point(x,t,s) for t in np.linspace(-pi/2,pi/2,85)],.005,P.seam,7)
        for z in [7.771,8.908]:
            b.tube([at_z(x,z,s,.003) for x in np.linspace(66.74,70.221,92)],.004,P.seam,7)
        for a,b0 in circle(18):b.ball((70.422,.394*a,8.335+.666*b0),(.012,.012,.012),P.al,8,4)
        for j in range(14):
            x=66.38+j*.079;z=7.487+j*.016
            b.tube([at_z(x,z+u,s,.008) for u in np.linspace(-.125,.125,7)],.018,P.trim,8)
    b.finish('Tailcone • APU tailpipe and position light',c)

def build():
    c=collection('05   Empennage')
    fin(collection('Fin & split rudder',c))
    for s,name in [(-1,'Port'),(1,'Starboard')]:stabiliser(collection(name+' • Horizontal stabiliser',c),s)
    apu(collection('Tailcone • APU',c))

