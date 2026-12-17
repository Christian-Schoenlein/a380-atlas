"""Cabin pictograms, bin markers, upholstery surfaces and relief lettering."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
import json
import marks
out=Path('assets/interior')
out.mkdir(exist_ok=True,parents=True)
marks.root=out
for lab,text in [('first','First Class'),('business','Business Class'),('premium','Premium Economy'),('economy','Economy'),('flight','Flight Deck'),('welcome','Willkommen')]:
    marks.record(lab,marks.words(text,'Arial Bold',-12),.51,.005)
W,H=4096,2048
img=Image.new("RGB",(W,H),'#e7e5df')
d=ImageDraw.Draw(img);atlas={}
ox=oy=hh=0
navy='#102746';paper='#f2f1e9';silver='#c5c6c2';black='#202328';yellow='#ffbd14'
def font(size,bold):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial'+(' Bold' if bold else '')+'.ttf',int(size))
def tile(key,w,h,bg=paper):
    global ox,oy,hh
    if ox+w+12>W:ox=0;oy+=hh+6;hh=0
    assert oy+h+8<H,(key,w,h,ox,oy)
    X,Y=ox+4,oy+4
    ox+=w+10;hh=max(hh,h+4)
    d.rectangle((X-3,Y-3,X+w+3,Y+h+3),bg)
    atlas[key]=[X/W,1-(Y+h)/H,(X+w)/W,1-Y/H]
    def label(x,y,t,k,ink=black,bold=True,anchor="mm"):
        d.text((X+x,Y+y),t,font=font(k,bold),fill=ink,anchor=anchor)
    return X,Y,label
def arrow(x,y,l,h,s,ink):
    poly=[(-.5,-.116),(.11,-.116),(.11,-.43),(.52,0),(.11,.43),(.11,.116),(-.5,.116)]
    d.polygon([(x+l*s*a,y+h*b) for a,b in poly],ink)
for key,word in [('exit','EXIT'),('ausgang','AUSGANG'),('forward','EXIT'),('crew','CREW ONLY'),('attendant','FLUGBEGLEITER'),('reserve','RESERVIERT')]:
    x,y,f=tile(key,540,119,'#f1f3ea')
    if key=='exit':
        for s in (-1,1):arrow(x+270+s*199,y+60,108,87,s,'#2c493a')
    f(270,60,word,89 if len(word)<8 else 67 if len(word)<10 else 53,'#28463d' if key in ['ausgang','exit','forward'] else navy)
for key,l1,l2 in [('evac','NOTAUSGANG','EMERGENCY EXIT'),('pilot','Cockpit','Flight Deck'),('crewrest','Ruheraum','Crew rest'),('crewonly','Nur für Besatzung','Crew only'),('galley','Bordküche','Galley'),('coat','Garderobe','Wardrobe'),('stair1','Oberdeck','Upper deck'),('stair2','Hauptdeck','Main deck'),('caution','Stufe beachten','Mind the step'),('push','Drücken','Push'),('lift','Anheben','Lift'),('life','Rettungswesten','Life vests'),('bags','Nur Handgepäck','Cabin baggage only'),('close','Verriegeln','Latch closed'),('galley1','Oberdeck    •    Reihe 1 – 24','Upper deck    •    Rows 1 – 24'),('galley2','Hauptdeck    •    Reihe 50 – 94','Main deck    •    Rows 50 – 94')]:
    x,y,f=tile(key,500,151,silver if key in ['push','lift','close'] else paper)
    size=min(57,int(797/max(len(l1),len(l2))))
    f(250,44,l1,size,navy)
    f(250,109,l2,size,navy,False)
for key,word in [('First','First Class'),('Business','Business Class'),('Economy','Economy Class'),('Premium','Premium Economy')]:
    x,y,f=tile(key,730,139,navy)
    f(365,71,word,63,paper)
for key,fg,bg in [('sign',yellow,black),('signlight','#eb542a',paper)]:
    x,y,f=tile(key,502,128,bg)
    def line(pts,w,c=fg):
        d.line([(x+i,y+j) for i,j in pts],c,width=w,joint='curve')
    d.ellipse((x+44,y+8,x+157,y+121),outline=fg,width=7)
    line([(63,82),(137,82)],10)
    line([(118,66),(106,56),(114,42),(107,27)],5)
    line([(133,66),(121,56),(129,42),(122,27)],5)
    line([(61,24),(140,103)],7)
    line([(251,94),(228,77),(204,35)],8)
    d.ellipse((x+213,y+15,x+236,y+38),fill=fg)
    line([(226,45),(247,76),(276,76),(287,107)],14)
    line([(205,98),(267,47)],5)
    for k in [0,1]:
        a=374+68*k
        d.rounded_rectangle((x+a-23,y+40,x+a+22,y+90),radius=6,outline=fg,width=7)
        line([(a-47+92*k,36),(a-22+44*k,58)],11)
    line([(397,64),(416,64)],12)
for i in range(1,100):
    if i in (13,17,58,59) or 25<=i<50:continue
    for side in ['L','R']:
        x,y,f=tile(f'row{i}{side}',236,55,'#d7d9d4')
        a='A' if i<=2 else 'AC' if i<=57 or i>=95 else 'BC' if i==75 else 'ABC'
        if i==99:a=''
        b='K' if i<=2 else 'HK' if i<=57 or i>=95 else 'HJ' if i==75 else 'HJK'
        if i==99:b=''
        c='D' if i<=12 or 13<=i<25 else 'DE'
        if i in [50,51,57,60,74,75]:c=''
        if side=='R':c='G' if len(c)==1 or i==99 else 'FG' if c else ''
        f(116,28,str(i),42,navy)
        f(41,28,' '.join(a if side=='L' else c),23,navy)
        f(193,28,' '.join(c if side=='L' else b),23,navy)
        d.ellipse((x+4,y+24,x+9,y+29),navy)
        d.ellipse((x+222,y+24,x+227,y+29),navy)
# Original covers for the magazine rack on the upper stair landing.
for i,headline in enumerate(['magazin','Berlin','Frankfurt','Europa','Reisen','Lufthansa']):
    x,y,f=tile('cover%d'%i,304,393,['#277495','#6a887d','#caa880','#d5885b','#37496b','#192843'][i])
    rng=np.random.default_rng(i+15);offset=i*17
    d.ellipse((x+58+offset,y+95,x+133+offset,y+170),fill='#f8cd7d')
    for j,k in enumerate(['#aab5ae','#59758c','#143153','#0c2442']):
        vs=[(x+int(t),y+int(205+j*49+rng.uniform(-52,36))) for t in np.linspace(0,304,8)]
        d.polygon(vs+[(x+304,y+393),(x,y+393)],k)
    f(153,45,headline,min(61,505//len(headline)),paper)
    f(153,85,'A U S G A B E   0%d'%(i+1),12,paper,False)
    f(24,355,['Über den Wolken','Kunst und Kultur','Die Stadt am Main','Reiseführer','Ausblick','Willkommen an Bord'][i],19,paper,True,"lm")
# Flight attendant panel.
x,y,f=tile('fap',746,464,'#142d44')
f(32,32,'Cabin status',32,paper,True,'lm')
f(712,32,'D-AIMK    |    A380-800',20,'#a4cedd',False,'rm')
for i,name in enumerate(['CABIN','LIGHTS','AUDIO','DOORS','MORE']):
    d.rounded_rectangle((x+19+i*143,y+396,x+152+i*143,y+448),radius=6,fill='#0074ac' if not i else '#32536b')
    f(86+i*143,422,name,21,paper)
for i,deck in enumerate(['UPPER DECK','MAIN DECK']):
    z=y+113+i*145
    f(28,78+i*145,deck,18,'#8bd4ff',True,'lm')
    d.rounded_rectangle((x+35,z,x+704,z+61),radius=29,outline='#c3d6e5',width=4)
    for k in range(8):
        d.rectangle((x+101+k*69,z+11,x+158+k*69,z+50),fill='#276768')
    for k in ([196,477,605] if i==0 else [99,241,419,529,643]):
        for a in [-3,56]:
            d.rectangle((x+k,z+a,x+k+19,z+a+12),fill='#91e4aa')
    f(704,201+i*145,'21.0 °C     •     AUTO',18,paper,False,'rm')
img.save(out/'cabin.png',optimize=True)
(out/'cabin.json').write_text(json.dumps(atlas,indent=1))
print('Atlas height',oy+hh)
def stretched(n,sy,sx):
    v=gaussian_filter(rng.normal(size=(n,n)),[sy,sx],mode='wrap')
    return v/v.std()
n=1024
rng=np.random.default_rng(42)
Y,X=np.mgrid[:n,:n]
for variant,base in [('blue',[38,46,66]),('first',[95,81,73]),('business',[60,60,67])]:
    wave=(np.cos(X*np.pi/2)*np.cos(Y*np.pi/2))*.075 + (np.mod(X+Y,8)<3)*.06
    pile=1+wave+.119*stretched(n,.45,.32)+.067*stretched(n,1.3,1.8)+.052*stretched(n,4,8)+.046*stretched(n,22,22)
    structure=(np.sin(X*2*np.pi/64)+np.cos(Y*2*np.pi/64))*.02
    tex=(pile+structure)[:,:,None]*np.array(base)[None,None,:]
    flecks=(rng.random((n,n))>.994)*53
    tex+=flecks[:,:,None]
    Image.fromarray(np.clip(tex,0,255).astype('uint8')).save(out/(variant+'.jpg'),quality=92,optimize=True)
# Seamless fibre field for satin ash veneers.
phase=stretched(n,46,19)*.66
v=1+stretched(n,72,3)*.055+stretched(n,24,1)*.025+stretched(n,5,.25)*.051+stretched(n,.4,.4)*.042+np.sin(X*2*np.pi/17+phase)*.021
Image.fromarray(np.clip(v[:,:,None]*np.array([162,104,61]),0,255).astype('uint8')).save(out/'ash.jpg',quality=93,optimize=True)

