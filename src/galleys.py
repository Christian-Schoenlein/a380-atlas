"""Lufthansa classic double-deck galleys. Local +u is right as the crew sees it,
+v goes into the galley. Cart doors and removable inserts share linked meshes.
The plan controls footprint, not individual equipment fit or appliance make.
"""
from studio import *
from section import half, surface
import json

# Facing the cross aisle (+/-X), or the longitudinal aisle (P/S).
# Climate ovens O/o, kettle/brewer K, containers B, worktop W, water S,
# electrical controls E, drawers D, fine china F, linen & beverage cabinet L.
# Lowercase o leaves its oven on standby. The suffix is the cart/door order.
PLAN = [
    ('M11',16.92,18.46,'-',1.02,'EOBKS','TATCTA'),
    ('M12',17.41,19.51,'P',2.05,'OoOBE','ATTACT'),
    ('M13',17.41,19.51,'S',2.05,'SKDWB','TCATCT'),
    ('M41',43.68,44.69,'+',1.02,'EKOoB','TACATT'),
    ('M42',45.52,46.78,'-',1.02,'BOoOW','ACATTA'),
    ('M43',45.52,46.73,'P',2.05,'BKS','TAC'),
    ('M44',45.52,46.73,'S',2.05,'OoE','ATT'),
    ('U11',16.95,18.28,'+',1.035,'OoOoF','ATTCAT'),
    ('U12',18.42,19.65,'P',1.69,'FKS','TCA'),
    ('U13',18.42,19.65,'S',1.69,'EFB','CTA'),
    ('U14',19.20,20.32,'+',.95,'KFSLL','CCATC'),
    ('U21',21.26,22.62,'-',.89,'EBoOK','CCCCT'),
    ('U22',21.64,22.62,'P',1.49,'KS','TAC'),
    ('U23',21.64,22.62,'S',1.49,'DBE','ATT'),
    ('U31',38.708,39.623,'P',1.59,'KSB','CTA'),
    ('U32',38.708,39.623,'S',1.59,'OoE','TAT'),
    ('U33',41.04,42.42,'-',.83,'EOKB','TCCA'),
    ('U41',54.07,55.37,'P',1.24,'BKS','ATC'),
]

class Finishes: pass
G=Finishes()
def finishes():
    G.gray=mat('Galley • warm ash GRP','cdcac3',.42,.035,noise=(455,.1,.00023,.029))
    G.oat=mat('Galley • upper deck linen','d5cbb9',.405,.025,noise=(395,.12,.00022,.03))
    G.enamel=mat('Galley • vitreous enamel','e4e0d6',.306,.095,coat=.19,noise=(451,.05,.00013,.032))
    G.pewter=mat('Galley • powder-coated fronts','b9b9b4',.399,.205,noise=(260,.1,.00019,.035))
    G.hearth=mat('Galley • work surface','2c2b2b',.248,.32,coat=.22,noise=(695,.075,.00014,.16))
    G.steel=mat('Galley • Scotch-Brite','b6b5b0',.32,.82,noise=(315,.18,.00024,.13))
    G.chrome=mat('Galley • rolled chrome','e4e3df',.195,.91,coat=.2)
    G.alu=mat('Galley • extruded edge','a7aaab',.317,.62)
    G.graphite=mat('Galley • manganese','515761',.361,.54,noise=(425,.11,.00022,.09))
    G.dark=mat('Galley • rubber stops','191d24',.53,.03)
    G.black=mat('Galley • polyamide','171b20',.243,.20,coat=.15)
    G.red=mat('Galley • anodised retainers','b82018',.241,.48,coat=.34)
    G.amber=mat('Galley • insert catch','efb439',.345,.3,coat=.23)
    G.plum=mat('Galley • security seal','98458d',.51)
    G.mint=mat('Galley • status','74f1b1',.3,emit=2.8)
    G.heat=mat('Galley • heat cycle','ff8a36',.27,emit=2)
    G.frost=mat('Galley • task strip','ffefdb',.26,emit=6.5)
    G.ceramic=mat('Galley • porcelain','fffaf1',.163,.03,coat=.38)
    G.gold=mat('Galley • champagne trim','c5a674',.262,.69)
    G.linen=mat('Galley • napery','f4f3ef',.84,noise=(865,.2,.00042),sheen=.27)
    G.tea=mat('Galley • brown glass','33402d',.135,.24,coat=.52)
    G.wood=mat('Galley • pear veneer','95643d',.39,.06,coat=.16,noise=(5,.085,.00036,.38))
    nt=G.wood.node_tree
    coord=next(n for n in nt.nodes if n.type=='TEX_COORD')
    noise=next(n for n in nt.nodes if n.type=='TEX_NOISE')
    if noise.inputs['Vector'].links[0].from_node==coord:
        mp=nt.nodes.new('ShaderNodeVectorMath');mp.operation='MULTIPLY';mp.location=(-830,-240)
        mp.inputs[1].default_value=(12,9,1.3)
        nt.links.new(coord.outputs['Object'],mp.inputs[0]);nt.links.new(mp.outputs[0],noise.inputs['Vector'])
    G.display=imgmat('Galley • oven LCD',ASSET/'galleys/placards.png',rough=.38,emit=.5)
    G.art=imgmat('Galley • screen print & tags',ASSET/'galleys/placards.png',rough=.52)
    G.index=json.loads((ASSET/'galleys/labels.json').read_text())

def label(b,key,u,v,z,w,h):
    i=G.index[key];x=i%8;y=7-i//8
    uv=[((x+s)/8,(y+t)/8) for s,t in ((.009,.017),(.991,.017),(.991,.983),(.009,.983))]
    b.poly([(u+i*w/2,v,z+j*h/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],G.display if key=='control' else G.art,uv=uv)

def plate(b,x,y,z,w,h,d,m,r=.006,bevel=.0016):
    """Rounded stamping with a rolled front edge. y is the outer face."""
    r=min(r,h*.496,w*.496);bevel=min(bevel,r*.91,d*.75)
    def row(q,v):
        return [(x+sx*(w/2-r)+(r-q)*cos(t),y+v,z+sz*(h/2-r)+(r-q)*sin(t))
            for k,(sx,sz) in enumerate(((1,-1),(1,1),(-1,1),(-1,-1)))
            for t in ((k-1+j/3)*pi/2 for j in range(4))]
    rows=[row(bevel,0),row(0,bevel),row(0,d)] if bevel else [row(0,0),row(0,d)]
    b.grid(rows,m,closed=True,rev=True,cap=True)
def pin(b,x,y,z,r,depth,m,n=12):
    b.cylinder((x,y,z),(x,y+depth,z),r,m,n)
def turn(b,x,y,z,profile,m,n=24):
    b.grid([[(x+r*c,y+r*s,z+h) for c,s in circle(n)] for h,r in profile],m,closed=True,cap=True)
def pull(b,x,y,z,span,m,vertical=False,r=.007,reach=.034):
    pts=[]
    for a,v in ((-.5,0),(-.5,-.62),(-.483,-.86),(-.435,-1),(.435,-1),(.483,-.86),(.5,-.62),(.5,0)):
        pts.append((x if vertical else x+a*span,y+v*reach,z+a*span if vertical else z))
    b.tube(pts,r,m,10)
def stop(b,x,y,z,angle=0,long=.052):
    """Rotary red tongue, pivot washer, turned screw and indicator line."""
    pin(b,x,y-.007,z,.013,.008,G.dark)
    pin(b,x,y-.013,z,.011,.007,G.red)
    b.box((x+sin(angle)*long*.43,y-.015,z-cos(angle)*long*.43),(.019,.011,long),G.red,.004,(0,-angle,0),seg=1)
    pin(b,x,y-.022,z,.007,.004,G.chrome)
    b.box((x,y-.0224,z),(.009,.001,.0017),G.graphite,rot=(0,.7,0))
def catch(b,x,y,z):
    pin(b,x,y-.003,z,.026,.004,G.alu,20)
    b.ring((x,y-.003,z),(0,1,0),.022,.0025,G.chrome,20,6)
    pin(b,x,y-.004,z,.021,.003,G.graphite,20)
    pin(b,x,y-.0055,z,.018,.002,G.steel,16)
    b.box((x,y-.009,z),(.01,.012,.034),G.chrome,.003,seg=1)
    b.box((x,y-.0152,z+.009),(.004,.001,.008),G.red)
def vent(b,x,y,z,w,h,n):
    plate(b,x,y,z,w,h,.008,G.alu)
    for i in range(n):
        xx=x+(i-(n-1)/2)*(w-.014)/n
        b.box((xx,y-.0006,z),((w-.014)/n*.61,.002,h-.018),G.dark)
        b.box((xx,y-.002,z),(.0011,.003,h-.018),G.graphite)
def wheel(b,x,y):
    for offset in (-.014,.014):
        u=x+offset
        b.cylinder((u-.008,y,.039),(u+.008,y,.039),.038,G.dark,16)
        b.cylinder((u-.0085,y,.039),(u+.0085,y,.039),.023,G.alu,12)
        b.cylinder((u-.01,y,.039),(u+.01,y,.039),.009,G.graphite,12)
    b.box((x,y,.073),(.011,.047,.07),G.steel)
    turn(b,x,y,.095,[(0,.023),(.012,.023),(.014,.019)],G.graphite,12)

def lower(code):
    b=Batch()
    if code in ('C','D'):
        # Closed chilled cart bay. Square inspection panel, recessed handle.
        b.box((0,.477,.523),(.322,.787,1.03),G.graphite)
        plate(b,0,.063,.526,.316,1.007,.03,G.alu,.013)
        plate(b,0,.058,.527,.297,.982,.012,G.pewter,.01)
        s=1 if code=='C' else -1
        plate(b,-.032*s,.054,.735,.129,.135,.006,G.chrome,.015)
        plate(b,-.032*s,.0525,.735,.117,.123,.003,G.graphite,.012)
        plate(b,.091*s,.051,.733,.051,.137,.009,G.alu,.018)
        plate(b,.091*s,.049,.733,.036,.122,.004,G.dark,.014)
        pull(b,.091*s,.049,.733,.099,G.chrome,True,.006,.014)
        for z in (.093,.394,.852,.96):
            for x in (-.151,.151):pin(b,x,.061,z,.003,.003,G.graphite,8)
        for z in (.115,.518,.934):b.cylinder((-.154*s,.061,z-.042),(-.154*s,.061,z+.042),.006,G.steel,10)
        b.box((0,.046,.446),(.267,.028,.034),G.enamel,.013)
        b.box((0,.052,.095),(.278,.012,.103),G.steel)
        for x in (-.127,.127):
            b.box((x,.042,.446),(.006,.027,.03),G.alu,.003,seg=1)
            for z in (.06,.126):pin(b,x,.044,z,.003,.004,G.graphite,8)
        label(b,'drawer',-.043*s,.057,.953,.088,.027)
        return b
    cool=code=='A'
    for x in (-.12,.12):
        for y in (.145,.787):wheel(b,x,y)
    for x,m in ((-.039,G.red),(.039,P.green)):
        b.box((x,.098,.066),(.065,.092,.019),m,.004,(.24,0,0),seg=1)
        for j in range(4):b.box((x,.067+j*.011,.068+j*.0027),(.054,.003,.003),G.dark)
    b.box((0,.461,.56),(.304,.773,.896),G.alu,.009,seg=1)
    b.box((0,.461,.128),(.318,.793,.043),G.dark,.007,seg=1)
    b.box((0,.461,.998),(.313,.79,.045),G.steel,.007,seg=1)
    plate(b,0,.065,.565,.298,.839,.029,G.alu,.011)
    plate(b,0,.059,.565,.281,.824,.013,G.graphite if cool else G.steel,.012)
    for x in (-.147,.147):
        b.box((x,.066,.565),(.014,.018,.873),G.chrome,.003,seg=1)
        for z in (.18,.44,.68,.94):pin(b,x,.055,z,.003,.004,G.graphite,8)
    for z,h in ((.237,.131),(.416,.191),(.622,.191),(.844,.224)):
        plate(b,0,.055,z,.261,h,.009,G.alu,.02)
        plate(b,0,.053,z,.25,h-.011,.006,G.graphite if cool else G.steel,.018)
    plate(b,0,.048,.647,.152,.069,.009,G.graphite,.015)
    plate(b,0,.045,.647,.133,.05,.006,G.dark,.011)
    pull(b,0,.045,.646,.116,G.chrome,False,.009,.023)
    plate(b,.086,.049,.549,.082,.041,.009,G.dark)
    b.box((.081,.04,.55),(.072,.014,.017),G.amber,.004,seg=1)
    pin(b,.113,.029,.55,.006,.005,G.chrome)
    b.tube([(.114,.038,.55),(.13,.027,.539),(.125,.022,.521),(.114,.038,.55)],.001,G.plum,6)
    b.box((.125,.024,.507),(.015,.002,.033),G.plum,rot=(0,-.17,0))
    label(b,'tag0' if cool else 'tag1',.027,.0525,.878,.16,.071)
    label(b,'service' if cool else 'LH',-.073,.052,.768,.08,.04)
    label(b,'drawer',-.043,.052,.548,.086,.028)
    b.box((0,.047,.348),(.282,.022,.024),G.dark,.007,seg=1)
    # Ticket sleeve and corner clips. A pressed rim sits proud of the skin.
    for j in (-1,1):
        b.box((.027+j*.084,.05,.878),(.006,.007,.086),G.alu,.001,seg=1)
        b.box((.027,.05,.878+j*.04),(.171,.009,.006),G.chrome,.001,seg=1)
        pin(b,.027+j*.083,.045,.838,.0025,.004,G.graphite,8)
        for z in (.368,.693,.939):pin(b,j*.131,.05,z,.003,.008,G.chrome,8)
    for j in range(5):
        b.box((0,.034,.34+j*.004),(.247,.005,.0015),G.graphite)
    return b

# Upper insert local coordinates start on the work surface. 400 mm nominal bay.
def oven(b,on):
    b.box((0,.384,.35),(.386,.352,.697),G.dark,.005,seg=1)
    plate(b,0,.197,.306,.38,.585,.026,G.alu,.008)
    plate(b,0,.188,.306,.373,.577,.018,G.enamel,.011,.003)
    for s in (-1,1):
        # Shallow curved press lines across the vitreous enamel door.
        b.tube([(i*.0185,.188,.306+s*(.271-.017*(i/10)**2)) for i in range(-10,11)],.00075,G.pewter,6)
        for z in (.016,.595):b.box((.126*s,.187,z),(.031,.01,.012),G.steel)
    label(b,'insert',-.126,.1876,.296,.074,.071)
    label(b,'oven',-.026,.1876,.296,.079,.063)
    pin(b,.093,.173,.296,.062,.016,G.black,40)
    pin(b,.093,.17,.296,.051,.0035,G.dark,36)
    label(b,'dial',.093,.1696,.296,.089,.065)
    b.box((.093,.158,.296),(.023,.026,.084),G.black,.008)
    pin(b,.093,.143,.296,.005,.006,G.chrome)
    b.box((.093,.144,.329),(.009,.002,.003),G.red)
    for j in range(7):
        a=(j-3)*pi/7
        b.box((.093+sin(a)*.055,.171,.296+cos(a)*.055),(.002,.005,.005),G.red if j>=3 else P.green,rot=(0,a,0))
    for j in range(15):
        b.box((-.17+j*.024,.199,.7),(.014,.019,.005),G.dark)
    if on:
        plate(b,-.083,.185,.487,.111,.056,.003,G.linen,.002)
        label(b,'tag1',-.083,.1846,.487,.108,.053)
        b.box((-.083,.184,.517),(.068,.001,.006),G.pewter,rot=(0,.06,0))
    plate(b,0,.188,.65,.38,.092,.032,G.pewter)
    plate(b,-.125,.184,.65,.093,.074,.007,G.enamel)
    for j in range(4):
        plate(b,-.125,.182,.625+.016*j,.071,.007,.004,G.dark,.003,.0006)
    plate(b,.049,.183,.65,.221,.076,.008,G.steel)
    label(b,'control',.049,.1823,.65,.214,.07)
    for x in (-.071,.169):
        pin(b,x,.18,.65,.005,.008,G.chrome)
        b.box((x,.179,.65),(.007,.001,.0013),G.graphite,rot=(0,.7,0))
    if not on:plate(b,.049,.1818,.65,.088,.05,.002,P.gloss,.003)
    pin(b,-.049,.181,.679,.0035,.004,G.mint if on else G.dark)
    for x in (-.18,.18):pin(b,x,.185,.65,.0035,.006,G.chrome)
    stop(b,.153,.187,.61,0 if on else -pi/2,.045)

def crate(b,z,number):
    plate(b,0,.154,z,.376,.326,.361,G.steel,.022,.005)
    plate(b,0,.149,z,.351,.303,.009,G.graphite,.018)
    plate(b,0,.146,z,.346,.296,.007,G.steel,.018)
    plate(b,-.061,.144,z+.078,.198,.108,.004,G.alu,.016)
    label(b,'vent',-.061,.1434,z+.078,.195,.106)
    plate(b,-.066,.14,z-.028,.18,.081,.008,G.graphite,.015)
    plate(b,-.066,.136,z-.028,.164,.066,.007,G.dark,.01)
    b.box((-.066,.133,z-.021),(.146,.016,.027),G.alu,.003,seg=1)
    pull(b,-.066,.132,z-.031,.139,G.chrome,r=.006,reach=.024)
    for a in (-.095,.035):
        plate(b,.108,.142,z+a+.054,.094,.104,.007,G.graphite,.012)
        plate(b,.108,.139,z+a+.054,.079,.089,.004,G.dark,.009)
        pin(b,.108,.127,z+a+.065,.011,.013,G.alu)
        b.box((.108,.122,z+a+.047),(.017,.013,.047),G.amber,.004,seg=1)
    for x in (-.173,.173):
        for h in (-.127,0,.126):pin(b,x,.144,z+h,.004,.006,G.chrome,8)
    label(b,'LH',-.119,.1454,z-.112,.081,.047)
    label(b,'tag'+str(number),-.093,.142,z+.083,.093,.052)
    if number%2:
        b.tube([(.11,.12,z+.063),(.121,.098,z+.057),(.126,.096,z+.039)],.0014,G.plum,6)
        b.box((.126,.096,z+.021),(.019,.003,.036),G.plum,rot=(0,.11,0))
    else:b.box((.077,.123,z-.042),(.065,.012,.017),G.amber,.004,seg=1)

def cupboard(b,z,h,y=.16,w=.38,x=0,m=None):
    plate(b,x,y+.006,z,w,h,.025,G.graphite,.007)
    plate(b,x,y,z,w-.006,h-.007,.021,m or G.pewter,.009)
    for s in (-1,1):
        catch(b,x+w*.345,y,z+s*min(.046,h*.25))
        b.cylinder((x-w*.488,y,z+s*h*.338-.022),(x-w*.488,y,z+s*h*.338+.022),.004,G.steel,10)
    if h>.25:
        plate(b,x-.07,y-.003,z,.097,.06,.005,G.alu)
        label(b,'drawer',x-.07,y-.0035,z,.091,.052)

def kettle(b):
    # Twin captive flasks, brow console, drip platform and rear splash guard.
    b.box((0,.475,.35),(.38,.159,.697),G.pewter)
    for side in (-1,1):
        x=.093*side
        plate(b,x,.157,.602,.181,.191,.261,G.black,.013)
        plate(b,x,.15,.651,.171,.077,.018,G.alu,.007)
        label(b,'coffee' if side<0 else 'hot',x-.017,.149,.65,.109,.045)
        pin(b,x+.059,.14,.654,.011,.012,G.mint if side<0 else G.heat)
        b.box((x,.283,.54),(.14,.215,.056),G.black,.012,seg=1)
        turn(b,x,.238,.476,[(0,.013),(.023,.013),(.03,.024),(.04,.024)],G.chrome)
        b.box((x,.253,.235),(.179,.275,.032),G.black,.009,seg=1)
        turn(b,x,.245,.251,[(0,.059),(.019,.067),(.135,.057),(.156,.043),(.168,.04)],G.chrome,32)
        turn(b,x,.245,.251,[(0,.059),(.005,.069),(.02,.069),(.024,.066)],G.black)
        turn(b,x,.245,.419,[(0,.048),(.022,.05),(.027,.041),(.035,.041),(.04,.024)],G.black)
        pull(b,x+.052,.221,.341,.11,G.black,vertical=True,r=.01,reach=.059)
        for z in (.283,.396):pin(b,x+.052,.15,z,.004,.006,G.alu,10)
        # Captive base, brew lever, indicator band and flask-stop pawl.
        b.box((x,.128,.235),(.174,.019,.019),G.chrome,.003,seg=1)
        b.box((x,.154,.555),(.137,.011,.036),G.dark,.007,seg=1)
        pull(b,x,.15,.552,.096,G.black,r=.006,reach=.018)
        b.box((x,.126,.552),(.067,.005,.009),G.graphite,.002,seg=1)
        for i in range(5):b.box((x-.058+i*.026,.154,.595),(.019,.007,.005),G.graphite)
        b.box((x+.067,.147,.506),(.017,.017,.041),G.red,.004,seg=1)
        pin(b,x+.067,.135,.515,.004,.006,G.chrome,10)
        b.cylinder((x-.027,.241,.414),(x-.066,.211,.449),.018,G.chrome,14,r2=.012)
        b.box((x,.331,.35),(.161,.133,.252),G.black,.009,seg=1)
    plate(b,0,.158,.205,.372,.03,.285,G.steel)
    label(b,'water',0,.157,.205,.126,.024)
    b.box((0,.365,.096),(.371,.047,.19),G.graphite)
    for i in range(-6,7):
        pin(b,.024*i,.337,.102,.008,.01,G.dark,8)
    for x in (-.103,.103):
        pin(b,x,.296,.14,.02,.05,G.chrome)
        b.cylinder((x,.31,.141),(x,.31,.113),.012,G.chrome,12)
    plate(b,0,.104,.022,.375,.044,.288,G.steel)
    b.box((0,.227,.045),(.331,.2,.004),G.dark)
    for j in range(-9,10):b.box((j*.017,.225,.048),(.01,.19,.003),G.steel)

def basin(b):
    b.box((0,.543,.35),(.374,.029,.698),G.alu)
    b.box((0,.264,.006),(.376,.363,.012),G.alu,.004,seg=1)
    b.box((0,.259,.013),(.342,.317,.005),G.graphite,.002,seg=1)
    for x in (-.176,.176):b.box((x,.264,.031),(.013,.363,.058),G.steel,.003,seg=1)
    for y in (.089,.439):b.box((0,y,.031),(.35,.013,.058),G.steel,.003,seg=1)
    pin(b,0,.487,.229,.029,.046,G.steel,24)
    b.tube([(0,.51,.229),(0,.482,.229),(0,.462,.232),(0,.45,.248),(0,.45,.298),
            (0,.444,.317),(0,.425,.328),(0,.297,.328),(0,.274,.32),(0,.267,.305),(0,.267,.273)],.012,G.chrome,14)
    turn(b,0,.267,.254,[(0,.015),(.018,.015),(.023,.013)],G.alu,16)
    for s in (-1,1):
        pin(b,.084*s,.489,.23,.022,.04,G.chrome,16)
        pin(b,.084*s,.483,.23,.015,.007,G.red if s>0 else P.blue)
        b.box((.084*s,.493,.259),(.014,.025,.052),G.chrome,.004,seg=1)
    turn(b,0,.262,.015,[(0,.037),(.003,.037),(.005,.029)],G.chrome)
    for c,s in circle(8):turn(b,.018*c,.262+.018*s,.02,[(0,.0036),(.001,.0036)],G.dark,8)
    label(b,'water',0,.527,.414,.123,.036)
    cupboard(b,.581,.229)
    label(b,'waste',-.055,.159,.58,.134,.05)

def porcelain(b):
    # Footed plates with a wet highlight on the rolled lip, two stacks of
    # towels, small demitasses and two stoppered bottles against the liner.
    for j in range(6):
        z=.005+j*.018
        turn(b,-.047,.204,z,[(0,.06),(.005,.061),(.013,.099),(.029,.121),
                              (.034,.121),(.035,.116),(.02,.095),(.015,.063)],G.ceramic,32)
        b.ring((-.047,.204,z+.034),(0,0,1),.115,.001,G.gold,32,5)
    for j in range(4):
        b.box((.129,.204,.014+j*.021),(.093,.219,.023),G.linen,.009,(0,0,.027*(-1)**j),seg=1)
    for x in (-.119,.032):
        turn(b,x,.427,.004,[(0,.038),(.018,.041),(.196,.041),(.218,.037),
            (.235,.022),(.257,.014),(.314,.014)],G.tea)
        turn(b,x,.427,.306,[(0,.016),(.033,.016),(.036,.014)],G.gold)
        turn(b,x,.427,.057,[(0,.0415),(.103,.0415)],G.enamel)
        b.ring((x,.427,.145),(0,0,1),.0415,.0015,G.gold,24,5)
    b.box((0,.351,.359),(.377,.394,.021),G.wood,.004,seg=1)
    for ix in range(3):
        for iy in range(2):
            x=-.13+ix*.122;y=.242+iy*.113
            turn(b,x,y,.37,[(0,.028),(.009,.031),(.023,.037),(.076,.043),
                (.079,.042),(.078,.039),(.021,.031),(.012,.024)],G.ceramic)
            b.ring((x+.039,y,.413),(0,1,0),.022,.0045,G.ceramic,16,6)
            b.ring((x,y,.447),(0,0,1),.042,.001,G.gold,24,5)
    b.cylinder((-.185,.167,.395),(.185,.167,.395),.005,G.gold)
    cupboard(b,.614,.161,m=G.wood)
    label(b,'first',-.034,.159,.615,.141,.064)

def power(b):
    plate(b,0,.089,.862,.378,.281,.036,G.pewter)
    label(b,'power',0,.088,.957,.221,.06)
    for j in range(4):
        x=-.141+.093*j
        for k in range(2):
            z=.771+.082*k
            if j==0:
                pin(b,x,.082,z,.012,.009,G.chrome)
                pin(b,x,.077,z,.008,.008,G.mint if k else G.heat)
            elif j==1:
                b.box((x,.084,z),(.04,.011,.061),G.dark,.004,seg=1)
                b.box((x,.075,z),(.028,.016,.043),G.red if k else G.alu,.003,(.31,0,0),seg=1)
            else:
                pin(b,x,.079,z,.021,.012,G.chrome,16)
                pin(b,x,.061,z,.016,.019,G.black,16)
                b.box((x,.06,z+.008),(.003,.003,.012),G.enamel)
    for x in (-.173,.173):
        for z in (.739,.986):pin(b,x,.086,z,.004,.004,G.chrome,8)

def upper(code,first,slim):
    b=Batch()
    inside=G.wood if first else G.pewter
    # Cap service bays with a common rail. Individual insert doors sit back
    # from the edge of the worktop so there is a usable preparation ledge.
    for s in (-1,1):
        b.box((s*.196,.346,.348),(.008,.404,.696),G.alu)
        # Sloped side cheek, matching the crown of the upper cabin.
        shape=[(.071,.707),(.458,.707),(.458,1.004),(.071,1.004)]
        if slim:shape=[(.071,.707),(.458,.707),(.103,1.004),(.071,1.004)]
        b.grid([[(s*.196+i,v,z) for v,z in shape] for i in (-.004,.004)],inside,closed=True,cap=True,s=False)
    b.box((0,.268,.706),(.398,.405,.016),G.steel,.002,seg=1)
    b.box((0,.08,.723),(.389,.011,.014),G.chrome)
    b.box((0,.127,.697),(.303,.025,.004),G.frost)
    if code in 'Oo':oven(b,code=='O')
    elif code=='K':kettle(b)
    elif code=='F':porcelain(b)
    elif code=='S':basin(b)
    elif code=='L':
        cupboard(b,.35,.686,y=.134,m=inside)
        pull(b,-.124,.133,.35,.235,G.gold,True,.009,.039)
    elif code=='B':
        for i in range(2):
            crate(b,.174+.348*i,i)
            b.box((0,.331,.007+.348*i),(.385,.41,.013),G.alu)
            for x in (-.094,.094):stop(b,x,.124,.011+.348*i,pi,.044)
    elif code=='D':
        for j in range(4):
            cupboard(b,.087+j*.174,.169,y=.153)
            pull(b,-.035,.152,.087+j*.174,.176,G.chrome,False,.006,.029)
    else:
        b.box((0,.539,.347),(.38,.014,.691),inside)
        label(b,'5',0,.531,.27,.112,.066)
        if code=='E':crate(b,.526,2)
        else:cupboard(b,.616,.16)
        z=.351 if code=='E' else .525
        b.box((0,.335,z),(.39,.412,.013),G.alu)
        for x in (-.084,.084):stop(b,x,.128,z,pi,.047)
        for s in (-1,1):
            b.box((s*.173,.328,.017),(.03,.389,.034),G.dark)
            b.box((s*.173,.328,z-.04),(.03,.389,.017),G.alu)
    if code=='E':power(b)
    elif code in 'KoSLD' and not (first and code=='o'):
        if code=='K':
            vent(b,0,.088,.95,.377,.092,24)
            cupboard(b,.806,.166,y=.091)
        else:
            for j in range(2):cupboard(b,.79+.141*j,.138,y=.088,m=inside)
    else:
        # Open overhead bins with contoured back liner, recess number and
        # aluminium guide strips. Chestnut stain in the First pantry.
        def rear(z):return .454-(z-.707)*1.196 if slim else .452
        b.grid([[(-.192,rear(z),z),(.192,rear(z),z)] for z in (.71,1.003)],inside,s=False)
        # Attach bay numbers to the bulkhead, including the canted backs.
        start=len(b.v)
        label(b,{'O':'2','o':'4','W':'3','B':'6','F':'8'}.get(code,'1'),-.089,0,.886,.077,.049)
        for i in range(start,len(b.v)):
            x,_,z=b.v[i];b.v[i]=(x,rear(z)-.001,z)
        for s in (-1,1):
            b.box((s*.171,.209,.781),(.026,.248,.021),G.alu,.003,seg=1)
            stop(b,s*.084,.065,.719,pi,.045)
            for x in (.12,.257):
                b.cylinder((s*.183,x,.781),(s*.157,x,.781),.004,G.steel,8)
        if code in ('O','W','B'):
            pull(b,.185,.074,.864,.176,G.chrome,True,.007,.044)
        if code=='F' or (code=='o' and first):
            for j in range(4):
                b.box((-.021,.193,.726+j*.021),(.242,.208,.023),G.linen,.01,(0,0,.027*(-1)**j),seg=1)
    return b

def frame_for(row):
    name,a,e,face,y,_,_=row
    z=7.9 if name.startswith('U') else 5.15
    end=55.10 if name=='U41' else e
    centre=face in '+-'
    w=(2*y if centre else end-a)-.012
    theta={'+':pi/2,'-':-pi/2,'P':pi,'S':0}[face]
    origin=Vector((a+.004 if face=='-' else e-.004 if face=='+' else (a+end)/2,
                   0 if centre else (y+.004)*(1 if face=='S' else -1),z))
    return origin,theta,w

def structure(row):
    name,a,e,face,y,codes,carts=row
    origin,theta,w=frame_for(row)
    up=name.startswith('U');first=name.startswith('U1');centre=face in '+-'
    f=origin.z
    finish=G.oat if up else G.gray
    edge=G.gold if first else G.alu
    h=2.278 if centre else 2.215 if not up else 2.106 if name=='U41' else 2.124 if first else 2.187
    depth=e-a-.009
    b=Batch()
    # Work in vertical sections at either edge of a ruled panel. Both the
    # longitudinal and the vertical taper are significant at the rear stair.
    @lru_cache(None)
    def back(x,z):
        if centre:return depth
        station=origin.x+x*(1 if face=='S' else -1)
        return min(half(station,f+z)-.243,half(station,f+z+.249))-abs(origin.y)
    def skin(l,r,z0,z1,front,m,margin=0):
        rows=[]
        for i in range(ceil((z1-z0)/.048)+1):
            z=z0+(z1-z0)*i/ceil((z1-z0)/.048)
            v=front(z) if callable(front) else front
            rows.append([(l,v,z),(r,v,z),(r,back(r,z)-margin,z),(l,back(l,z)-margin,z)])
            assert min(rows[-1][2][1],rows[-1][3][1])>v,(name,z,v,rows[-1])
        b.grid(rows,m,closed=True,cap=True,s=False)
    W=w/2
    for s in (-1,1):
        l,r=sorted([s*W,s*(W-.027)])
        skin(l,r,.004,h,.016,finish)
        b.box((s*(W-.014),.018,1.044),(.027,.024,2.079),edge,.007,seg=1)
        for j in range(17):pin(b,s*(W-.014),.005,.074+.121*j,.003,.004,G.steel,8)
        # Protection strips and kick plates follow the aisle-facing returns.
        b.box((s*(W+.001),.447,.086),(.004,.846,.16),G.steel)
        b.box((s*(W+.002),.474,.442),(.005,.88,.034),edge,.002,seg=1)
        # Flush return panel joint, riveted stainless threshold and vents.
        for j in range(7):
            for z in (.027,.145):
                b.cylinder((s*(W+.002),.067+j*.121,z),(s*(W+.004),.067+j*.121,z),.0032,G.graphite,8)
        b.box((s*(W+.001),.302,.269),(.004,.43,.127),G.alu)
        for j in range(6):
            b.box((s*(W+.0033),.302,.23+j*.016),(.0018,.392,.007),G.graphite)
        if not centre:
            b.box((s*(W+.0007),.289,1.431),(.003,.394,.57),G.pewter,.001,seg=1)
            b.box((s*(W+.002),.289,1.431),(.002,.378,.552),finish)
            for z in (1.173,1.69):
                for v in (.12,.458):
                    b.cylinder((s*(W+.002),v,z),(s*(W+.004),v,z),.003,G.graphite,10)
        if centre:
            b.box((s*(W+.001),depth*.5,1.23),(.003,depth-.126,1.44),finish)
            for vv in (.054,depth-.054):
                b.box((s*(W+.0015),vv,1.115),(.004,.006,2.18),G.pewter)
    # Continuous closed back for stair and partition attachments.
    skin(-W+.027,W-.027,.004,1.06,.883,finish)
    skin(-W+.027,W-.027,1.06,1.78,.516 if first and not centre else .566,finish)
    if centre or not up:
        skin(-W+.027,W-.027,1.78,2.094,.565,finish)
    else:
        skin(-W+.027,W-.027,1.78,2.094,lambda z:.494-(z-1.78)*1.19,finish)
    skin(-W+.027,W-.027,2.094,h,.016,finish)
    if centre:
        b.box((0,depth-.005,h/2), (w-.012,.012,h-.015),finish,.004,seg=1)
        b.box((0,depth+.002,.072), (w-.04,.003,.13),G.steel)
    # Countertop, bumper and under-counter retaining channel.
    usable=w-.056
    b.box((0,.455,1.059),(usable,.858,.038),G.alu,.006,seg=1)
    b.box((0,.313,1.084),(usable,.59,.012),G.hearth,.005,seg=1)
    b.box((0,.019,1.064),(usable,.022,.021),edge,.005,seg=1)
    b.box((0,.049,1.032),(usable,.043,.018),G.graphite)
    b.box((0,.07,2.092),(usable,.105,.012),edge,.003,seg=1)
    b.box((0,.047,2.084),(usable*.94,.034,.006),G.frost,.002,seg=1)
    if h>2.145:
        vent(b,-usable*.28,.012,2.112+(h-2.112)*.5,usable*.365,min(.073,h-2.123),int(usable*22))
        label(b,name,usable*.363,.015,2.105+(h-2.105)*.5,.15,min(.077,h-2.114))
    else:
        label(b,name,0,.006,1.062,.137,.018)
    # Filler returns take the dimensional variations between cart pitch and
    # the available bay. Keep the ATLAS cart width close to nominal.
    pitch=min(usable/len(carts),.352)
    filler=(usable-pitch*len(carts))/2
    if filler>.001:
        for s in (-1,1):
            x=s*(usable-filler)/2
            b.box((x,.479,.525),(filler,.81,1.03),finish)
            b.box((x,.066,.52),(filler,.022,1.02),G.alu)
            if filler>.065:
                plate(b,x,.05,.535,filler-.009,.971,.01,finish)
                for z in (.758,.842):catch(b,x,.049,z)
    for j in range(len(carts)):
        x=(j-(len(carts)-1)/2)*pitch
        for s in (-1,1):
            stop(b,x+s*pitch*.291,.029,1.034,0 if s>0 else pi/2,.055)
            pin(b,x+s*pitch*.432,.024,1.034,.004,.006,G.chrome,8)
        if j>0:b.box((x-pitch*.5,.485,.554),(.007,.784,.97),G.alu)
    if name=='U41':
        # The return is only 25 cm wide. It begins outboard of the landing
        # and ends lower than the main run under the rapidly falling crown.
        l=origin.x-e+.008
        skin(l,-W-.005,.006,1.788,.520,finish)
        x=(l-W-.005)/2
        plate(b,x,.513,.856,.222,1.615,.015,G.alu,.011)
        plate(b,x,.507,.856,.209,1.60,.013,G.pewter,.009)
        for z in (1.21,1.31):catch(b,x,.506,z)
        vent(b,x,.499,.208,.184,.131,11)
        label(b,'drawer',x,.506,1.48,.154,.047)
    return b,usable,pitch

def build():
    if not hasattr(P,'blue'):paint()
    finishes()
    root=collection('Service • Galleys')
    decks={key:collection(title,root) for key,title in [('M','Galleys • Main'),('U','Galleys • Upper')]}
    linked={}
    for row in PLAN:
        name,_,_,_,_,codes,carts=row
        col=collection('G'+name+' • Catering',decks[name[0]])
        origin,theta,w=frame_for(row)
        shell,usable,pitch=structure(row)
        first_side=name in ('U12','U13')
        def put(key,desc,factory,x=0,z=0,scale=1):
            label='G'+name+' • '+desc
            if key not in linked:
                ob=factory().finish(label,col)
                linked[key]=ob
            else:ob=copy(linked[key],label,col)
            ob.rotation_euler.z=theta
            ob.location=origin+Vector((x*cos(theta),x*sin(theta),z))
            ob.scale.x=scale
            if z>0 and first_side:ob.scale.y=.859
            ob['galley']=name
            return ob
        put(name,'Fitted monument',lambda:shell)
        for j,code in enumerate(carts):
            if code=='C' and j%2:code='D'
            x=(j-(len(carts)-1)/2)*pitch
            put(('cart',code),'Lower %02d • '%(j+1)+('Cold locker' if code in 'CD' else 'Meal trolley'),
                lambda:lower(code),x,0,pitch/.336)
        pitch=usable/len(codes)
        for j,code in enumerate(codes):
            first=name.startswith('U1')
            x=(j-(len(codes)-1)/2)*pitch
            title=dict(O='Convection',o='Convection standby',K='Beverage',B='Containers',
                       W='Preparation',S='Wash',E='Control',D='Drawers',F='China',L='Linen')[code]
            slim=name.startswith('U') and row[3] in 'PS'
            put(('bay',code,first,slim),'Upper %02d • '%(j+1)+title,lambda:upper(code,first,slim),x,1.09,pitch/.4)
    return root
