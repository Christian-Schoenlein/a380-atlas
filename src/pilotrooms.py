"""Forward rest compartments, flight crew washroom and upper electronics shelf.
Airbus AC 10-0-0 p5 and FAA DOT/FAA/TC-20/19 Fig 90 give the arrangement.
Subpart dimensions are fitted visual estimates. Datum in metres.
"""
from cabinkit import *
import joints,holds,lavatories as lav,equipment
from random import Random
Z=Vector((0,0,1)); X=Vector((1,0,0)); Y=Vector((0,1,0))

def envelope(x,y,z):
    return min(surface(x,abs(y)+.177)-z,half(x,z)-abs(y)-.18) if abs(y)>1.18 or z>7.81 else 1.

def room_skin(col):
    # Taper the end walls beneath the crown on both levels.
    b=Batch()
    for s in (-1,1):
        for x in [4.472,5.397]:
            k=x<5
            width=.452
            # The side of the door returns into the shoulder.
            rows=[]
            for z in np.linspace(5.916,7.914,44):
                a=half(x-.014,z)-.192
                if a<width:continue
                rows.append([(x-.012,s*width,z),(x-.012,s*a,z),(x+.012,s*a,z),(x+.012,s*width,z)])
            b.grid(rows,C.shell,True,rev=s>0,cap=True)
        ts=np.linspace(4.485,5.387,28)
        cap=[]
        for x in ts:
            cap.append([at_z(x,z,s,-.192) for z in np.linspace(5.905,7.923,56)])
        b.grid(cap,C.plain,rev=s<0)
        for z in [6.472,7.031,7.693]:
            b.tube([at_z(x,z,s,-.196) for x in ts],.003,C.corner,7)
        b.grid([[(x,s*y,z) for y,z in [(1.817,5.868),(half(x,5.89)-.203,5.868),(half(x,5.89)-.203,5.902),(1.817,5.902)]] for x in ts],C.heather,True,s=False,rev=s>0,cap=True)
        b.box((4.903,s*.454,6.908),(.843,.043,2.004),P.liner,.012)
        for x in [4.495,5.288]:
            b.box((x,s*.431,6.915),(.044,.023,1.98),C.grey,.007)
        for z in [5.934,7.874]:
            b.box((4.899,s*.43,z),(.791,.023,.044),C.grey,.007)
        for j in range(2):
            b.box((4.696+j*.39,s*.428,6.904),(.385,.017,1.911),C.shell,.007)
        b.box((4.855,s*.407,6.852),(.046,.025,.173),C.mid,.009)
        b.box((4.854,s*.394,6.859),(.025,.013,.105),P.dark,.005)
        decal(b,'crewonly',(4.874,s*.417,7.39),(0,-s,0),.34,.119)
    b.box((4.919,0,7.824),(.849,.855,.041),P.liner,.015)
    b.box((4.935,0,7.8),(.46,.057,.015),C.kick,.006)
    soft('Rest passage • downlight',(4.954,0,7.778),(4.87,0,6.065),.435,1.43,col,.22)
    b.finish('Pilot rooms • passage, doors and shoulder lining',col)
    b=Batch()
    # The upper module extends across the centre line over the entry door.
    ts=np.linspace(-pi/2,pi/2,101)
    def rim(x,t):
        y=(half(x,7.931)-.216)*sin(t)
        return (x,y,min(9.077,surface(x,abs(y)+.147)-.175))
    for xp in [4.466,5.422]:
        if xp>5:
            b.grid([[(xp,p[1],7.924),p] for p in [rim(xp,t) for t in ts]],C.shell)
        else:
            u=asin(.342/(half(xp,7.931)-.216))
            for a,c,base in ((-pi/2,-u,7.924),(-u,u,8.558),(u,pi/2,7.924)):
                b.grid([[(xp,p[1],base),p] for p in [rim(xp,t) for t in np.linspace(a,c,32)]],C.shell,rev=True)
    b.grid([[rim(x,t) for t in ts] for x in np.linspace(4.466,5.422,29)],C.shell,rev=True)
    b.box((4.932,.114,7.943),(.931,2.115,.041),P.liner,.009)
    b.box((4.934,-1.167,7.806),(.935,.412,.037),C.heather,.012)
    b.box((4.937,.137,8.782),(.824,.936,.033),P.wall,.014)
    for x in [4.552,5.292]:
        b.box((x,.128,8.748),(.033,.858,.021),C.valance,.009)
    for j in range(2):
        for y in np.linspace(-.528,.538,17):
            b.box((4.735+j*.41,y,8.756),(.16,.008,.009),P.sill,.004)
    b.finish('Pilot rooms • crown vault and high shelf',col)
    b=Batch()
    # Removable hatch, hand holds and telescoping stair shown stowed.
    b.box((4.452,0,8.239),(.027,.713,.657),P.sill,.012)
    b.box((4.433,0,8.239),(.018,.647,.603),C.shell,.008)
    for s in (-1,1):
        y=.277*s
        b.box((4.403,y,8.159),(.034,.025,.418),C.mid,.009)
        for x in (4.39,4.412):
            b.cylinder((x,s*.296,8.336),(x,s*.256,8.336),.024,C.steel,14)
        b.tube([(4.423,y,8.508),(4.378,y,8.506),(4.361,y,8.488),(4.361,y,8.412),(4.384,y,8.401),(4.423,y,8.401)],.011,C.steel,10)
    for j in range(7):
        z=7.961+.0482*j
        b.box((4.394,0,z),(.066,.521,.026),C.steel,.007)
        for k in (-1,1):
            b.box((4.361,k*.117,z),(.009,.203,.016),C.grip,.003)
            y=k*(.262-.002*j)
            b.cylinder((4.399,y,z-.013),(4.399,y,z+.035),.018-.0008*j,P.al,14)
    b.box((4.419,0,8.423),(.014,.178,.076),C.mid,.006)
    b.box((4.405,0,8.424),(.034,.125,.024),P.nickel,.005)
    b.finish('Crown access • hinged hatch and telescoping steps',col)

def fittings(col,upper):
    label='High' if upper else 'Low'
    # Low berth is offset from the landing, high berth spans the crown.
    b=Batch()
    holds.bedding(b,4 if upper else 2)
    if upper:b.v=[(5.383-(y-.035)*1.107,-.015+.983*x,7.939+z*.914) for x,y,z in b.v]
    else:b.v=[(5.397-(y-.047)*.921,1.412+.91*x,5.936+z*.914) for x,y,z in b.v]
    # The foot end follows the nose wall.
    b.v=[(x,min(y,half(x,z)-.207),z) for x,y,z in b.v]
    ob=b.finish('FCRC • '+label+' • mattress, belt and bedding',col)
    ob['compartment']='Flight crew rest';ob['berth']=label
    b=Batch()
    if upper:
        b.box((4.937,1.073,8.14),(.825,.047,.367),C.shell,.017)
        b.box((4.925,-.292,7.963),(.877,1.418,.018),C.plain,.008)
        b.box((4.923,1.052,8.165),(.681,.022,.233),C.flax,.008)
        b.box((4.933,-1.019,7.949),(.91,.033,.081),P.sill,.012)
    else:
        b.box((5.036,1.383,5.927),(.682,1.836,.052),C.shell,.019)
        for x in (4.71,5.373):
            b.box((x,1.42,5.975),(.023,1.85,.114),P.liner,.011)
        b.box((5.015,1.026,7.792),(.732,.992,.068),P.liner,.019)
        b.box((5.031,1.039,7.743),(.656,.892,.038),C.shell,.016)
        b.box((4.715,1.06,7.718),(.027,.781,.013),C.valance,.005)
        b.box((4.776,1.167,7.7),(.035,.636,.085),P.sill,.009)
        for t in [-1,1]:
            for y in np.linspace(.92,1.42,24):
                b.box((4.841+.213*t,y,7.712),(.091,.009,.012),C.corner,.004)
    z=8.385 if upper else 6.633
    y0=-.456 if upper else .925
    for j in [0,1]:
        x=4.496 if j==0 else 5.366;d=(1,-1)[j]
        b.box((x,y0+.385,z),(.021,.969,.447),P.wall,.009)
        b.box((x+d*.015,y0+.385,z),(.012,.943,.409),C.flax,.005)
        b.box((x+d*.024,y0+.014,z+.038),(.018,.19,.1),P.liner,.008)
        b.box((x+d*.041,y0+.014,z+.037),(.019,.151,.078),C.mid,.008)
        for k in range(3):
            y=y0-.037+.047*k
            b.cylinder((x+.05*d,y,z+.04),(x+.059*d,y,z+.04),.0157,P.dark,18)
            b.cylinder((x+.059*d,y,z+.04),(x+.062*d,y,z+.04),.0091,C.accent if k!=2 else C.amber,12)
        if j==0:
            b.box((x+d*.031,y0+.617,z-.023),(.012,.391,.181),C.dark,.005)
            for k in range(14):
                a=y0+.436+k*.023
                for l in [-1,1]:
                    b.tube([(x+d*.039,a+.021*l,z-.104),(x+d*.043,a-.021*l,z+.053)],.0024,C.trim,6)
            b.box((x+.038,y0+.599,z+.067),(.012,.387,.019),C.grip,.004)
        else:
            p=Vector((x+d*.056,y0-.003,z+.168))
            b.cylinder(p,p+X*d*.051,.048,C.mid,24)
            b.cylinder(p+X*d*.048,p+X*d*.053,.034,C.valance,24)
    if not upper:
        b.box((4.57,1.566,6.359),(.154,.38,.55),C.shell,.035)
        b.box((4.655,1.562,6.37),(.028,.342,.462),P.liner,.013)
        b.box((4.671,1.56,6.317),(.013,.083,.045),C.mid,.004)
        b.box((4.691,1.56,6.316),(.033,.058,.013),P.satin,.004)
        b.box((4.674,1.645,6.516),(.009,.058,.077),C.red,.004)
        b.cylinder((4.622,.707,6.136),(4.622,.707,6.323),.017,C.amber,14)
        b.cylinder((4.622,.707,6.322),(4.622,.707,6.356),.024,C.dark,14)
        for z1 in (6.172,6.282):b.box((4.584,.708,z1),(.083,.053,.025),C.mid,.006)
        # Foldaway resting chair and stowage on the exposed inboard face.
        b.box((4.594,1.034,6.732),(.096,.429,.775),C.leather,.042)
        b.box((4.633,1.034,6.963),(.102,.417,.228),C.heather,.047)
        b.box((4.651,1.034,6.486),(.103,.408,.407),C.leather,.046)
        for y in [.826,1.242]:
            b.box((4.63,y,6.6),(.097,.024,.483),C.mid,.01)
            b.cylinder((4.657,y-.022,6.321),(4.657,y+.022,6.321),.033,P.nickel,16)
    else:
        b.box((5.197,-1.173,7.947),(.335,.286,.167),C.leather,.048)
        b.box((5.319,-1.147,8.141),(.085,.344,.373),C.leather,.039)
    ob=b.finish('FCRC • '+label+' • reading lamp, call strip, seat and rack',col)
    if upper:soft('Pilot • upper bunk',(4.878,.075,8.692),(4.966,.375,8.028),.426,2.62,col,.411)
    else:soft('Pilot • lower bunk',(5.045,.975,7.52),(5.052,1.17,6.21),.414,5.83,col,.434)


def wc(col):
    if not hasattr(lav,'M'):lav.finishes()
    b=Batch()
    lav.toilet(b)
    b.v=[(4.99-x,-1.899-y,5.92+z) for x,y,z in b.v]
    b.finish('Pilot lavatory • vacuum unit',col)
    b=Batch()
    lav.vanity(b,.818,1.77)
    b.v=[(4.494-y,-.933+x,5.92+z) for x,y,z in b.v]
    b.finish('Pilot lavatory • basin, towel bin and mirror',col)
    b=Batch()
    b.box((4.934,-1.25,5.91),(.89,1.49,.018),C.work,.007)
    b.box((4.93,-1.994,6.186),(.884,.172,.56),C.shell,.024)
    b.box((4.936,-1.88,6.49),(.861,.304,.081),P.liner,.032)
    b.box((4.93,-1.825,6.649),(.891,.066,.329),C.shell,.024)
    b.box((4.974,-1.787,6.635),(.32,.021,.141),P.liner,.008)
    b.cylinder((5.06,-1.779,6.626),(5.06,-1.753,6.626),.032,C.steel,24)
    b.cylinder((5.06,-1.753,6.626),(5.06,-1.748,6.626),.021,C.accent,24)
    for x in [4.526,5.314]:
        b.box((x,-1.477,6.55),(.072,.148,.154),P.liner,.024)
        b.tube([(x,-1.405,6.552),(x+(4.914-x)*.15,-1.399,6.488),(x+(4.914-x)*.15,-1.397,6.776),
                (x,-1.454,6.794)],.011,C.steel,10)
    b.box((4.933,-.986,7.743),(.86,.917,.058),C.shell,.022)
    b.box((4.937,-.944,7.703),(.433,.435,.028),C.kick,.012)
    b.finish('Pilot lavatory • return and lockers',col)
    soft('Pilot lavatory light',(4.937,-.946,7.664),(4.953,-1.281,6.354),.315,6.721,col,.33,(1,.952,.876))

def high_bay(root):
    # The upper deck does not run as far forward as the main entry. A small
    # equipment attic between the pilot rooms and the grand stair fills this gap.
    p=equipment.finishes();g=collection('Forward • overhead equipment bay',root)
    b=Batch();tags=Batch();rng=Random(41)
    left,right=5.665,6.795
    b.box((6.232,0,8.351),(1.144,2.658,.048),p.zinc,.009)
    for y in np.linspace(-1.28,1.28,9):
        b.box((6.239,y,8.303),(1.169,.033,.056),p.web,.003)
    for d in (-1,1):
        for z in [8.395,8.697,9.006]:
            b.box((6.232,.645*d,z),(1.095,.426,.029),p.alloy,.004)
            b.box((6.232,.869*d,z),(1.109,.034,.037),p.web,.007)
        for x in [5.687,6.235,6.777]:
            b.box((x,.453*d,8.696),(.028,.03,.654),p.zinc,.004)
            b.box((x,.85*d,8.696),(.03,.036,.671),p.rib,.004)
        for i in range(10):
            for j in range(2):
                k=20*(d+1)+i+10*j
                x=5.753+.106*i+(.026 if i>=5 else 0)
                equipment.cartridge(b,tags,p,d,x,.82,8.547+j*.303,.093,.259,k,k%8,rng)
        # Trunking, stepped rail brackets and spiral cable clamps.
        for j in range(6):
            y=(.367-.054*j)*d
            z=8.566+.044*j
            track=[(5.729,y,z+.077),(5.823,y,z+.077),(5.883,y,z+.046),(5.932,y,z),(6.613,y,z),(6.68,y,z-.074),(6.68,y,8.395)]
            b.tube(track,.016,[p.jade,p.black,p.sky,p.wire,p.rib,p.rubber][j],9)
            for x in [6.122,6.352,6.559]:
                b.cylinder((x,y,z),(x+.018,y,z),.02,p.tin,10)
        for k in range(6):
            b.cylinder((5.748+k*.188,.991*d,8.38),(5.748+k*.188,.991*d,8.723),.012,p.web,12)
        for j in range(2):
            z=8.497+j*.134
            b.cylinder((5.787,d*1.122,z),(6.725,d*1.122,z),.064,p.rib,20)
            for x in [5.899,6.144,6.485,6.673]:
                b.ring((x,d*1.122,z),X,.064,.008,p.alloy,16,6)
    b.finish('Upper avionics • shelves, ducts and forty line units',g)
    tags.finish('Upper avionics • engraved inventory tags',g)

def build():
    fit()
    if not hasattr(holds.H,'ticking'):holds.finishes()
    c=collection('Flight crew accommodation')
    room_skin(collection('FCRC • passage and crown',c))
    fittings(collection('FCRC • Lower berth',c),False)
    fittings(collection('FCRC • Upper berth',c),True)
    wc(collection('FCRC • Washroom',c))
    high_bay(c)

