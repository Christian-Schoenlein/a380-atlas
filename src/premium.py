"""Fittings of the original Lufthansa A380 premium shell.
Geometry uses metres in the same local datum as seats.coach.
"""
from math import sin,cos,pi

def steps(a,b,n):return [a+(b-a)*j/n for j in range(n+1)]

def rear(g,w,top):
    from seats import monitor
    slope=.165
    X=lambda z:.292+slope*(z-.5)
    warp=lambda x,y,z:(x+slope*(z-.5),y,z)
    zm=top-.169
    # Inset IFE with a deep dark bezel, a lower shelf and a nickel coat hook.
    for m,dx,d,width,h,z,r in [
        ('trim',.003,.014,.421,.324,zm-.038,.048),
        ('dark',.009,.013,.412,.319,zm-.038,.043),
        ('black',.017,.009,.379,.252,zm-.012,.036)]:
        g.box(m,(.292+dx,0,z),(d,width,h),r,.003,0,n=7,s=2,warp=warp)
    monitor(g,X(zm)+.0345,0,zm,.281,'W',slope)
    for y in (-.223,.223):
        g.tube('pewter',[(X(zm),y,zm),(X(zm)+.012,y,zm)],.012,18)
        g.tube('trim',[(X(zm)+.012,y,zm),(X(zm)+.025,y,zm)],.0155,24)
        g.tube('shell',[(X(zm)+.025,y,zm),(X(zm)+.026,y,zm)],.011,18)
    for m,x,z,d,b,h in [('black',.312,.943,.009,.344,.028),('pewter',.318,.929,.013,.35,.006)]:
        g.box(m,(x,0,z),(d,b,h),.003,.0015,0,warp=warp)
    # Skin inset and upper document slot.
    g.box('pewter',(.294,0,.634),(.009,.384,.446),.021,.003,0,n=5,warp=warp)
    g.box('dark',(.299,0,.633),(.009,.368,.428),.018,.003,0,n=5,warp=warp)
    for j in range(3):
        g.box('pearl',(.31+.006*j,.012*j,.631-.009*j),(.005,.277,.373),.008,.001,0,warp=warp)
    g.placard('card',X(.628)+.034,.016,.628,.219,.321,1,slope)
    g.box('navy',(.326,-.125,.596),(.008,.064,.271),.008,.002,0,warp=warp)
    # A true open diamond net over the paperwork. The upper leather band is
    # separate from the mesh and carries sewn edges and metal corner studs.
    def net(q,v):
        t=q*2-1;h=.424+.314*v-.009*(1-t*t)
        x=X(h)+.007+(.051-.013*v)*(1-t**8)
        return x,t*.178,h
    for side in (-1,1):
        for j in range(-10,22):
            a=max(0.,-j/10);b=min(1.,(17-j)/10)
            if b-a<.0001:continue
            def pos(v):
                q=(j+10*v)/17
                return net(q if side==1 else 1-q,v)
            g.tube('stitch',[pos(v) for v in steps(a,b,13)],.00175,5)
    for j in range(1,10):
        g.tube('stitch',[net(q,j/10) for q in steps(0,1,16)],.0011,5)
    for t in (0,1):
        g.tube('welt',[net(t,v) for v in steps(0,1,10)],.0059,8)
    g.tube('welt',[net(q,0) for q in steps(0,1,20)],.005,8)
    def strip(u,v):
        x,y,z=net(u,1)
        return x+.0024*cos(pi*(v-.5)),y,z+.036*(v-.5)
    g.surface('saddle',strip,30,5)
    g.surface('cocoa',lambda u,v:(strip(u,v)[0]-.003,*strip(u,v)[1:]),30,4,flip=True)
    for t in (0,1):
        g.tube('cocoa',[strip(q,t) for q in steps(0,1,24)],.0026,6)
        g.stitch('thread',lambda u:strip(u,.1+.8*t),.04,.96,28,.00055)
        x,y,z=net(t,1)
        g.box('cocoa',(x,y,z),(.019,.017,.041),.004,.003,0)
        g.tube('pewter',[(x+.006,y,z),(x+.012,y,z)],.0046,9)
    # Folding tubular footrest with end caps and telescopic alloy shoes.
    for s in (-1,1):
        yy=s*.11
        g.bar('trim',(.221,yy,.368),(.271,yy,.22),.014,.018,.004)
        g.tube('pewter',[(.266,yy,.221),(.299,yy,.221)],.012,12)
        g.tube('chrome',[(.296,yy-.009,.221),(.296,yy+.009,.221)],.019,15)
    g.tube('black',[(.296,-.102,.221),(.296,.102,.221)],.017,20)
    for j in range(9):
        a=j*2*pi/9
        g.tube('welt',[(.296+.0169*cos(a),y,.221+.0169*sin(a)) for y in (-.098,.098)],.0013,5)

def bottle(g,y):
    # A single bottle and half of a common holder. The two adjoining places
    # form the pair on the rear of the double armrest.
    x=.277
    g.box('shell',(x,y,.388),(.104,.069,.136),.011,.005,n=4)
    g.box('dark',(x,y,.458),(.082,.066,.006),.008,.002,n=3)
    g.box('pewter',(x-.057,y,.401),(.021,.055,.092),.008,.002,n=3)
    profile=[(.457,.027),(.465,.030),(.483,.030),(.486,.028),(.494,.03),(.543,.030),(.55,.0295),(.565,.028),(.575,.023),(.585,.014),(.591,.014)]
    g.tube('water',[(x,y,h) for h,r in profile],[r for h,r in profile],22)
    for h in (.468,.474,.49,.547,.556,.566,.587):
        r=.0302 if h<.553 else .029 if h<.56 else .0279 if h<.575 else .015
        g.tube('bottle',[(x,y,h),(x,y,h+.0017)],r,22)
    for m,z,r,h in [('ruby',.591,.015,.017),('bottle',.58,.015,.004),('pearl',.494,.0304,.045),('ruby',.495,.0307,.005),('navy',.533,.0307,.003)]:
        g.tube(m,[(x,y,z),(x,y,z+h)],r,22)
    for i in range(16):
        a=i*pi/8
        px=x+.015*cos(a);py=y+.015*sin(a)
        g.tube('ruby',[(px,py,.594),(px,py,.606)],.00075,4)
    g.box('navy',(x+.0307,y,.519),(.0007,.024,.009),.0002,.00018,0,n=2,s=1)
    g.box('ruby',(x+.0309,y,.51),(.0007,.017,.003),.0002,.00018,0,n=2,s=1)

def rest(g,y,middle):
    # Extend the central console to form the drink shelf. Each outer
    # console receives a hinge, lid and the folded two-leaf table.
    width=.106 if middle else .074
    if middle:
        g.box('shell',(-.018,y,.482),(.493,width,.304),.034,.009,1,n=4)
        g.box('dark',(-.026,y,.503),(.504,width+.001,.223),.034,.007,1,n=4)
        g.box('trim',(-.015,y,.627),(.484,width+.002,.028),.02,.006)
        g.box('black',(.037,y,.658),(.327,width,.039),width*.36,.011,2,n=4,s=3)
        # Split arm cap and wrapped document pocket.
        g.box('stitch',(.032,y,.6778),(.275,.00095,.0012),.0004,.00032,n=2,s=1)
        g.box('trim',(-.198,y,.654),(.124,.109,.034),.014,.005,n=4)
        g.box('black',(-.198,y,.671),(.109,.094,.006),.012,.002,n=4)
        for t in (-1,1):
            cy=y+t*(width*.5+.002)
            g.box('saddle',(-.038,cy,.458),(.303,.005,.033),.009,.002,1,n=3)
            for x in (-.18,.104):
                g.tube('trim',[(x,cy,.459),(x,cy+t*.003,.459)],.0041,10)
    else:
        # A continuous well open from above. The outside hinge carries the
        # padded top, rails and underside catches as one rigid assembly.
        g.box('shell',(-.021,y,.35),(.496,width,.049),.018,.006,1,n=4)
        g.box('dark',(-.047,y,.372),(.42,.055,.013),.006,.002)
        for t in (-1,1):
            cy=y+t*.03
            g.box('shell',(-.018,cy,.48),(.493,.014,.294),.034,.005,1,n=4)
            g.box('dark',(-.026,y+t*.035,.496),(.504,.006,.221),.033,.002,1,n=4)
            g.box('trim',(-.015,y+t*.031,.623),(.484,.013,.012),.005,.002)
            g.box('pewter',(-.036,cy,.641),(.424,.013,.028),.008,.003,1,n=4)
            g.box('dark',(-.036,cy,.65),(.408,.0138,.007),.002,.001,1,n=3)
        for x,d in [(-.261,.024),(.189,.063)]:
            g.box('dark',(x,y,.489),(d,.063,.272),.008,.003,1,n=4)
            g.box('pewter',(x,y,.624),(d+.003,.063,.009),.004,.002)
        g.box('shell',(-.258,y,.631),(.016,.054,.013),.004,.002)
        g.box('black',(-.259,y,.638),(.011,.028,.004),.002,.001)
        # A low-profile pad lifts along the outer long edge. The two
        # centre seat wells clear each other even when opened together.
        side=1 if y>0 else -1
        rail=y+side*.035
        for x in (-.189,.079):
            for d in (-1,1):
                g.tube('pewter',[(x+d*a,rail,.672) for a in (.011,.019)],.0024,12)
                g.box('trim',(x+d*.015,rail,.6615),(.007,.0036,.019),.001,.0006)
        a=len(g.v)
        g.box('black',(-.054,y,.667),(.39,.06,.011),.021,.0035,n=5,s=3)
        g.box('trim',(-.054,y,.66),(.392,.06,.003),.018,.0014,n=5)
        g.box('dark',(-.052,y,.658),(.368,.046,.0015),.008,.0006)
        for x in (-.215,.096):
            for t in (-1,1):
                g.tube('pewter',[(x,y+t*.015,h) for h in (.6569,.658)],.0037,9)
        for x in (-.189,.079):
            g.tube('chrome',[(x+d*.0105,rail,.672) for d in (-1,1)],.0022,12)
            g.box('trim',(x,rail-side*.004,.671),(.018,.011,.002),.00068,.0005)
        g.sections['cover']=(a,len(g.v))
    g.box('black',(-.28,y,.487),(.014,width-.015,.13),.012,.003,0,n=4)
    g.placard('keys',-.2876,y,.488,width-.022,.106,-1)
    for x in (-.158,-.14):
        yp=y if middle else y+(.033 if y>0 else -.033)
        g.tube('chrome',[(x,yp,.613),(x+.005,yp,.613)],.004,9)
    g.tube('led',[(-.2876,y,.546),(-.2881,y,.546)],.002,8)

def tray_leaf(g,y,inward):
    # The long edge is parallel to the armrest, and the shorter leaves
    # are face to face while stowed. Each leaf has a separate transform.
    for i in range(2):
        a=len(g.v)
        cy=y+inward*(.0085 if not i else -.0085)
        g.box('trim',(-.047,cy,.493),(.392,.015,.211),.023,.004,1,n=6,s=3)
        g.box('pearl',(-.047,cy-inward*(.0075 if not i else -.0075),.493),
              (.381,.0017,.2),.018,.0007,1,n=5,s=1)
        for x in (-.211,.117):
            shift=.008 if i else -.008
            g.tube('pewter',[(x+shift+t*.0079,y,.5985) for t in (-1,1)],.0049,12)
            g.box('trim',(x+shift,(y+cy)*.5,.59),(.015,.009,.016),.002,.001,1,n=2)
        if not i:
            # Fine recessed cup marking and four textured corner pads.
            for r in (.038,.0405):
                g.tube('pewter',[(-.17+r*cos(a),y+inward*.00034,.487+r*sin(a)) for a in steps(0,2*pi,36)],.00062,5)
            for x in (-.214,.118):
                for z in (.416,.568):
                    g.tube('dark',[(x,y+inward*d,z) for d in (.016,.0178)],.0052,10)
        g.sections['leaf'+str(i)]=(a,len(g.v))

