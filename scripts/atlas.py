"""Create four A2 sheets that tie the source projections to the packed model.
Use --draft to lay the sheet out against existing proofs during a high-res render.
"""
from pathlib import Path
import math,io,json,sys,os
from collections import defaultdict,Counter
import numpy as np
from PIL import Image,ImageOps
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
root=Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root/'src'))
import cad
from outlines import MD,UD,CARGO
from section import half,section

W,H=594.,420.
tmp=Path('tmp/pdfs')
tmp.mkdir(exist_ok=True,parents=True)
folder=Path('output/pdf')
folder.mkdir(exist_ok=True,parents=True)
draft='--draft' in sys.argv
destination=(tmp/'proof.pdf') if draft else (folder/'A380 Atlas.pdf')
catalogue=json.loads(Path('build/catalogue.json').read_text())
items=catalogue['items']
eyes=json.loads(Path('output/Seat views.json').read_text())
seats=[items[i] for i in catalogue['scenes']['01']['items'] if items[i].get('props',{}).get('seat_id')]
maps=Path(os.environ.get('MASKS','qa/maps9'))
prints=Path('build/sheets')
CD='https://www.aircraft.airbus.com/en/customer-care/fleet-wide-care/airport-operations-and-aircraft-characteristics/autocad-3-view-aircraft-drawings'
AC='https://www.aircraft.airbus.com/sites/default/files/2025-12/AC_A380_20251201.pdf'
LH='https://www.lufthansa.com/content/dam/lh/documents/discover-lufthansa/lufthansa-fleet/388/202603_A380_8-78-52-371.pdf'
ink='#0d2942';grey='#425e73';rule='#a5b6c3';pale='#dbe4e9';frost='#f5f8fa'
water='#277395';teal='#126b74';gold='#a15225';navy='#0f3454';paper='#ffffff'
FONT=Path('/System/Library/Fonts/Supplemental')
faces={'Body':'Arial.ttf','Strong':'Arial Bold.ttf','Display':'DIN Alternate Bold.ttf','Numbers':'Arial Narrow Bold.ttf'}
if (FONT/'Arial.ttf').exists():
    for key,file in faces.items():pdfmetrics.registerFont(TTFont(key,str(FONT/file)))
else:
    for key,file in faces.items():
        name='DejaVuSans' if key=='Body' else 'DejaVuSans-Bold'
        pdfmetrics.registerFont(TTFont(key,'/usr/share/fonts/truetype/dejavu/'+name+'.ttf'))

c=Canvas(str(destination),pagesize=(W*mm,H*mm),pageCompression=1)
c.setTitle('Airbus A380-841 / D-AIMK     |     Airframe and cabin atlas')
c.setAuthor('A380 Atlas')
c.setSubject('Four calibrated plates of a 509-seat reconstruction')
def col(s):return HexColor(s)
def px(x):return x*mm
def py(y):return (H-y)*mm
def width(s,sz=12,font='Body'):return pdfmetrics.stringWidth(s,font,sz)/mm
def text(s,x,y,sz=12,font='Body',color=ink,align='left',angle=0,space=0):
    c.saveState();c.translate(px(x),py(y));c.rotate(angle)
    c.setFillColor(col(color));s=str(s)
    k={'left':0,'centre':.5,'right':1}[align]
    w=width(s,sz,font)*mm+space*max(0,len(s)-1)
    t=c.beginText(-k*w,0)
    t.setFont(font,sz);t.setCharSpace(space);t.textOut(s);c.drawText(t)
    c.restoreState()
def label(s,x,y,align='left',color=grey):
    text(s.upper(),x,y,10.6,'Strong',color,align,space=1.45)
def line(x,y,a,b,color=rule,t=.23,dash=None):
    c.saveState();c.setStrokeColor(col(color));c.setLineWidth(px(t))
    if dash:c.setDash([k*mm for k in dash])
    c.line(px(x),py(y),px(a),py(b));c.restoreState()
def rect(x,y,w,h,fill=None,border=None,t=.2,r=0):
    if fill:c.setFillColor(col(fill))
    if border:c.setStrokeColor(col(border));c.setLineWidth(t*mm)
    c.roundRect(px(x),py(y+h),px(w),px(h),px(r),fill=int(bool(fill)),stroke=int(bool(border)))
def dot(x,y,r,color):
    c.setFillColor(col(color));c.circle(px(x),py(y),px(r),stroke=0,fill=1)
def polygon(points,color):
    p=c.beginPath()
    for i,(x,y) in enumerate(points):(p.moveTo if i==0 else p.lineTo)(px(x),py(y))
    p.close();c.setFillColor(col(color));c.drawPath(p,fill=1,stroke=0)
def tri(x,y,d,colour=gold,size=1.62):
    dy=size*(1 if d=='down' else -1)
    polygon([(x,y),(x-.66*size,y-dy),(x+.66*size,y-dy)],colour)
def plot(view,transform,color=ink,t=.225):
    c.saveState()
    c.setLineCap(1);c.setLineJoin(1)
    c.setStrokeColor(col(color));c.setLineWidth(px(t))
    path=c.beginPath()
    for arr in view.values():
        for i,(a,b) in enumerate(arr):
            x,y=transform(a,b)
            (path.moveTo if not i else path.lineTo)(px(x),py(y))
    c.drawPath(path,stroke=1,fill=0)
    c.restoreState()
def dim(x1,y1,x2,y2,offset,s,axis='x',tint=water):
    vertical=axis=='y'
    if vertical:
        a=x1+offset
        for x,y in [(x1,y1),(x2,y2)]:line(x,y,a+math.copysign(2,offset),y,rule,.18)
        line(a,y1,a,y2,tint,.21)
        for y,sgn in ((y1,1),(y2,-1)):
            polygon([(a,y),(a-.75,y+sgn*3.4),(a+.75,y+sgn*3.4)],tint)
        text(s,a-2.6,(y1+y2)*.5,15,'Display',tint,'centre',90)
    else:
        a=y1+offset
        for x,y in [(x1,y1),(x2,y2)]:line(x,y,x,a+math.copysign(2,offset),rule,.18)
        line(x1,a,x2,a,tint,.21)
        for x,sgn in ((x1,1),(x2,-1)):
            polygon([(x,a),(x+sgn*3.4,a-.75),(x+sgn*3.4,a+.75)],tint)
        text(s,(x1+x2)*.5,a-2.6,15,'Display',tint,'centre')
def heading(n,title,side,subtitle):
    c.bookmarkPage('sheet'+str(n));c.addOutlineEntry(title,'sheet'+str(n))
    label('Airbus A380-841',18,15, color=water)
    label('Lufthansa  /  D-AIMK',77,15)
    line(18,19,W-18,19,ink,.38)
    text(title,18,37,35,'Strong')
    text(subtitle,18,46,13,'Body',grey)
    text(side,576,36.5,20,'Display',water,'right')
    label('Plate '+f'{n:02d}'+' / 04',576,15,'right')
def scale(x,y,k,m=10):
    text('0',x,y-2.1,10,'Display',grey)
    for i in range(4):rect(x+i*k*m/4,y,k*m/4,1.8,ink if not i%2 else paper,ink,.2)
    text(f'{m} m',x+k*m,y-2.1,10,'Display',grey,'right')
def foot(a,b,url,k=None,m=10):
    line(18,393,W-18,393,rule,.27)
    text(a,18,401.3,12,'Strong')
    text(b,18,408.3,11.8,'Body',grey)
    if k:scale(W-18-m*k,405.6,k,m)
    if url:c.linkURL(url,(px(18),py(403),px(18+width(a,12,'Strong')),py(396)),relative=0,thickness=0)
    c.showPage()
def tile(im,x,y,w,h,png=False):
    if draft:im.thumbnail((3150,1900),Image.Resampling.LANCZOS)
    buf=io.BytesIO()
    if png:im.save(buf,format='PNG')
    else:im.convert('RGB').save(buf,format='JPEG',quality=97,subsampling=0,optimize=True)
    buf.seek(0)
    c.drawImage(ImageReader(buf),px(x),py(y+h),px(w),px(h),mask='auto')
def raster(name,x,y,k,wh,turn=0,toned=False):
    w,h=wh
    path=prints/(name+'.png')
    if not path.exists():
        if not draft:raise FileNotFoundError(path)
        # Draft placement is checked against an orthographic render from
        # the same camera. Matching masks are used for the exterior.
        alt={'Upper':'05 Upper overhead','Main':'06 Main overhead','Lower':'07 Lower overhead',
             'Open':'03 Broadside','Stations':'20 Cross sections'}
        if name in alt:
            matches=list(Path('qa').glob('*/'+alt[name]+'.png'))
            matches += list(Path('build/plates').glob(alt[name]+'.png'))
            if not matches:return
            path=max(matches,key=lambda p:p.stat().st_mtime)
        else:path=maps/(name+'.png')
    with Image.open(path) as a:
        im=a.convert('RGBA')
    if path.parent!=prints and name in ('Upper','Main','Lower','Open','Stations'):
        im=ImageOps.fit(im,(round(w*60),round(h*60)),method=Image.Resampling.LANCZOS)
    if turn:
        im=im.transpose(Image.Transpose.ROTATE_270)
        w,h=h,w
    matte=Image.new('RGB',im.size,paper)
    if toned:
        # Keep the airframe's own rendering, then register the DWG as
        # independent vector strokes. An external contour survives in detail.
        from PIL import ImageFilter
        alpha=im.getchannel('A')
        blue=ImageOps.colorize(ImageOps.grayscale(im),black='#769eb2',white='#e1ecf0')
        matte.paste(blue,mask=alpha)
        edge=ImageOps.invert(alpha.filter(ImageFilter.MinFilter(5)))
        import PIL.ImageChops as chop
        ring=chop.multiply(alpha,edge)
        matte.paste('#14869e',box=(0,0,*im.size),mask=ring)
    else:matte.paste(im,mask=im.getchannel('A'))
    tile(matte,x-w*k/2,y-h*k/2,w*k,h*k)

def geometry():
    heading(1,'Airframe geometry','1 : 300   /   A2','The model is shaded blue. Fine navy lines trace the Airbus airport planning drawing.')
    k=1000/300
    # Plan rotated clockwise so that the nose points up the page.
    cx=157.;top=91.;cy=top+36.4*k
    raster('Plan',cx,cy,k,(86,84),90,True)
    P=lambda x,y:(cx+y*k,top+x*k)
    plot(cad.top,P,ink,.197)
    line(cx,top-5,cx,top+74.8*k,rule,.16,(4,2,.75,2))
    dim(*P(51.24,-39.876),*P(51.24,39.876),68-P(51.24,0)[1],'79.75 m')
    label('Top view',cx,358,'centre')
    line(305,64,305,360,pale,.28)
    x0=322.;z0=170.5
    E=lambda x,z:(x0+x*k,z0-z*k)
    raster('Profile',*E(36.4,12.05),k,(79,28),toned=True)
    plot(cad.side,E,ink,.22)
    dim(*E(0,4.79),*E(72.73,24.10),67.-E(0,4.79)[1],'72.73 m')
    dim(*E(72.73,24.10),*E(72.73,0),575.-E(72.73,0)[0],'24.10 m','y')
    line(x0-3,z0,573,z0,rule,.23)
    label('Port elevation',444,187.5,'centre')
    x1=442.8;base=318.
    F=lambda y,z:(x1-y*k,base-z*k)
    raster('Front',*F(0,12.05),k,(85,28),toned=True)
    plot(cad.front,F,ink,.21)
    line(x1,225,x1,328,rule,.17,(4,1,.5,1))
    line(315,base,571,base,rule,.22)
    label('Front elevation',444,337,'centre')
    for x,s,title in [(21,'72.73 m','Overall length'),(165,'79.75 m','Wingspan'),(318,'24.10 m','Height at the fin'),(460,'7.14 m','Maximum fuselage width')]:
        text(title,x,373.2,12.6,'Body',grey)
        text(s,x,384.3,24,'Display')
    foot('Airbus  /  A380-800 three-view drawing, May 2012','Dimensions in metres. The parked model includes antennae and small fittings omitted from the planning views. This is a visual reconstruction.',CD,k)



def layouts():
    heading(2,'Three decks','1 : 125   /   A2','Looking down with the nose to the left. Door positions are marked along the two sides of the aircraft.')
    k=8.;origin=93.
    xf=lambda station:origin+station*k
    for station in range(0,61,5):
        x=xf(station)
        line(x,58,x,360,pale,.18,(.7,1.35))
        line(x,359,x,362,rule,.2)
        text(str(station),x,369.3,12,'Display',grey,'centre')
    line(origin,360,xf(60),360,rule,.23)
    label('Metres from nose',18,369.3)
    groups=[
        ('Upper',102,'121 passengers',['8 First','78 Business','35 Economy'],UD,'U'),
        ('Main',207,'388 passengers',['52 Premium Economy','336 Economy'],MD,'M'),
        ('Lower',311,'Crew and freight',['12 berths','12 LD3 containers','2 pallets and 35 cases'],[f[0] for f in CARGO],'C')]
    for name,y,subtitle,notes,doors,prefix in groups:
        raster(name,xf(29),y,k,(60,9))
        text(name+' deck',18,y-12,22,'Strong')
        text(subtitle,18,y-1.6,15,'Strong',water)
        for i,s in enumerate(notes):
            text(s,18,y+9+i*7.7,13,'Body',grey)
        for i,a in enumerate(doors,1):
            x=xf(a)
            if name=='Lower':
                t=('FWD','AFT','BULK')[i-1]
                width_m=CARGO[i-1][2]
                line(x-width_m*k/2,y-31.3,x+width_m*k/2,y-31.3,gold,.5)
                tri(x,y-28.35,'down',gold,2.25)
                text(t,x,y-34.6,11.3,'Strong',gold,'centre')
                continue
            tri(x,y-31.7,'down',gold,2.38)
            tri(x,y+31.7,'up',gold,2.38)
            text(prefix+str(i)+'R',x,y-36.5,11.3,'Strong',gold,'centre')
            text(prefix+str(i)+'L',x,y+39.2,11.3,'Strong',gold,'centre')
    for y in (155,259.5):line(18,y,576,y,pale)
    for s,a in [('Forward avionics',5.05),('Crew rest',19.85),('Centre wing box',26.94),('Loaded pallets',41.94),('Baggage',51.38)]:
        x=xf(a);line(x,331,x,339,rule,.19);dot(x,331,.62,teal)
        text(s,x,345.6,12.5,'Strong',grey,'centre')
    foot('Airbus  /  Aircraft Characteristics, A380, December 2025','Passenger doors follow the Airbus station drawings. The cargo and crew areas show one possible load and equipment arrangement.',AC,k)

def seating():
    heading(3,'Passenger seating','1 : 100   /   A2','Search this page for a seat number. Each chair is centred on its position in the 3D model.')
    assert len(eyes)==len(seats)==509
    assert {s['props']['seat_id'] for s in seats}==set(eyes)
    k=10.;origin=15.
    xf=lambda a:origin+a*k
    colors={'First':gold,'Business':navy,'Premium Economy':teal,'Economy':'#d7e5ed'}
    counts=Counter(p['cabin'] for p in eyes.values())
    for i,(name,x) in enumerate(zip(colors,(18,136,260,442))):
        rect(x,60,8.5,6.6,colors[name],r=1.2)
        text(name,x+12.6,65.3,15,'Strong')
        text(str(counts[name]),x+16+width(name,15,'Strong'),65.3,15,'Body',grey)
    line(18,75,576,75,rule)
    for nm,y,deckZ,exits,pfx,low in [('Upper',145,7.9,UD,'U',7.45),('Main',286,5.15,MD,'M',5.48)]:
        upper=nm=='Upper'
        place=[s for s in seats if eyes[s['props']['seat_id']]['deck']==nm]
        text(nm+' deck',18,y-48,22,'Strong')
        text(str(len(place))+' seats',18,y-38.8,14,'Body',water)
        curve=[(xf(a),half(a,deckZ+.88)*k) for a in np.linspace(low,55.78,260)]
        p=c.beginPath()
        for i,(x,h) in enumerate(curve):
            (p.moveTo if i==0 else p.lineTo)(px(x),py(y-h))
        for x,h in reversed(curve):p.lineTo(px(x),py(y+h))
        p.close();c.setFillColor(col(frost));c.setStrokeColor(col(rule));c.setLineWidth(px(.31))
        c.drawPath(p,fill=1,stroke=1)
        for j,x0 in enumerate(exits,1):
            x=xf(x0);w=half(x0,deckZ+.88)*k
            for sign in (-1,1):
                line(x-4.72,y+sign*w,x+4.72,y+sign*w,gold,.69)
                tri(x,y+sign*(w+1.36),'down' if sign<0 else 'up',gold,2.04)
                text(pfx+str(j)+('R' if sign<0 else 'L'),x,y+sign*44.5+1.2,11,'Strong',gold,'centre')
        label('Starboard',18,y-13.5)
        label('Port',18,y+16.8)
        line(25,y,56,y,water,.45)
        polygon([(21,y),(26.7,y+1.18),(26.7,y-1.18)],water)
        groups=defaultdict(list)
        for seat in place:
            sid=seat['props']['seat_id']
            group=seat['props']['travel_class']
            assert group==eyes[sid]['cabin']
            x,v,z=seat['matrix'][12:15]
            assert abs(z-deckZ)<.005
            cx,cy=xf(x),y-v*k
            a,b={'First':(11.9,8.2),'Business':(9.45,5.7),'Premium Economy':(7.5,4.35),'Economy':(6.54,4.07)}[group]
            rect(cx-a/2,cy-b/2,a,b,colors[group],r=.82)
            size={'First':10.1,'Business':8.9,'Premium Economy':8.3,'Economy':7.45}[group]
            text(sid,cx,cy+size*.122,size,'Numbers',ink if group=='Economy' else paper,'centre')
            groups[sid[:-1]].append((cx,eyes[sid]['frame']))
        for number,listing in sorted(groups.items(),key=lambda p:int(p[0])):
            x=sum(k[0] for k in listing)/len(listing)
            frame=min(k[1] for k in listing)
            text(number,x,y+56.5,9.3,'Numbers',ink,'centre')
            line(x,y+59,x,y+61.5,rule,.15)
            text(str(frame),x,y+66.6,9.2,'Numbers',water,'centre')
        label('Row',18,y+56.5,color=ink)
        label('First frame',18,y+66.6,color=water)
    line(18,222.5,576,222.5,pale)
    line(18,363,576,363,pale)
    text('Seat views.blend',18,378.1,14.2,'Strong')
    text('Choose the first frame under a row, then step forward once per seat from A toward K. Upper-deck Economy follows the last row on the main deck.',65.6,378.1,13.2,'Body',grey)
    foot('Lufthansa  /  A380-800 seat map, 509 places','Row spacing and cabin stations are reconstructed. The last three places are labelled 99D, 99E and 99G by inference. Chair symbols are simplified.',LH,k)

def sections():
    heading(4,'Inside the fuselage','1 : 150   /   1 : 75   /   A2','The three cuts follow the longitudinal view from nose to tail. Each section looks aft, with starboard on the left.')
    k=1000/150
    xmid=297.;y=135.2
    P=lambda x,z:(xmid+(x-36.4)*k,y+(12.05-z)*k)
    raster('Open',xmid,y,k,(76,26))
    stations=[
        ('A',12.45,'First over Premium Economy','Upper suites and the forward freight hold'),
        ('B',24.064,'Business over Economy','Main cabin floor above the centre wing box'),
        ('C',49.605,'Rear Economy cabins','Upper and main decks above the aft hold')]
    for s,x,h,note in stations:
        a,b=P(x,11.79);d,e=P(x,1.7)
        line(a,b,a,e,gold,.29,(2.75,.95))
        line(a,b-11,a,b,gold,.29)
        line(a,e,a,e+4,gold,.29)
        dot(a,b-12.5,4.05,gold)
        text(s,a,b-11.21,12,'Strong',paper,'centre')
        text(f'{x:.3f} m',a,e+10.1,12.7,'Display',gold,'centre')
    label('Port side   /   1 : 150',18,66)
    label('From nose',18,219.8)
    k=1000/75
    raster('Stations',297,301.3,k,(34,11))
    line(18,229,576,229,rule,.24)
    for j,(s,x,h,note) in enumerate(stations):
        cx=297.+(j-1)*12.602*k
        dot(cx-55.4,250.8,4.15,gold)
        text(s,cx-55.4,252.14,12.2,'Strong',paper,'centre')
        text(h,cx,371,17.4,'Strong',ink,'centre')
        text(note,cx,380.4,13.3,'Body',grey,'centre')
    foot('A380 Atlas  /  Longitudinal and transverse sections','Upper illustration at 1 : 150. The scale bar applies to the three enlarged sections. Colour at the cut edges indicates the wall and deck thickness in this model.',None,k,5)

if __name__=='__main__':
    for plate in (geometry,layouts,seating,sections):
        print('Drawing',plate.__name__,flush=True)
        plate()
    c.save()
    print(destination,destination.stat().st_size)

