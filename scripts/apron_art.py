"""Layer of low-contrast parked-wheel impressions, old lead-in arcs & oil flecks."""
from PIL import Image,ImageDraw,ImageFilter
import numpy as np, math
from random import Random
r=Random(70812)
dim=3072
unit=dim/139
def xy(x,y):return round((69.5+x-33)*unit),round((69.5-y)*unit)
def tone(im):return np.array(im).astype(np.float32)/255
# Long brake marks left by several other types using the stand.
field=np.ones((dim,dim),np.float32)
for batch in range(3):
    layer=Image.new('L',(dim,dim),255);draw=ImageDraw.Draw(layer)
    for axle,width,x0 in [(.53,.44,4.96),(2.62-.774,.49,34.92),(2.62+.774,.49,34.92),(6.228-.675,.46,32.78),(6.228+.675,.46,32.78),(4.36,.41,28.6),(5.14,.42,26)]:
        for j in [1,-1]:
            for i in range(7):
                x=x0+r.gauss(0,1.243)+r.randint(0,7);y=j*axle+r.gauss(0,.162)
                end=x+r.uniform(11,54)
                q=r.choice([-1,1])*r.uniform(.0018,.015)
                for k in range(3):
                    a=r.uniform(-width*.33,width*.33)
                    pts=[xy(v,y+a+q*max(0,v-52)**2+.26*math.sin(v*.12+i)) for v in np.arange(x,end,.75)]
                    draw.line(pts,r.randrange(223,248),max(1,round(unit*width*r.uniform(.09,.44))))
    for j in range(10):
        y=r.uniform(-38,38);x=r.uniform(-12,33);q=r.uniform(-.041,.041)
        for k in [-.961,.961]:
            pts=[xy(x+q*v*v+k,y+v) for v in np.arange(-12,12,.5)]
            draw.line(pts,r.randrange(230,250),r.randrange(3,8))
    # Concentrated deposits around parked wheel and nacelle locations.
    for x,y,extent in [(5,0,.7),(36,2.7,.89),(33,6.23,.7),(27,14.6,.46),(32.4,25.43,.34)]:
        for side in (-1,1):
            for i in range(74):
                a=x+r.gauss(.8,2.13);d=side*y+r.gauss(0,extent)
                rad=r.choice([.016,.028,.034,.052,.086,.128,.211])*.78
                draw.ellipse([xy(a-rad*1.72,d+rad),xy(a+rad*1.72,d-rad)],r.randrange(179,248))
    field*=tone(layer.filter(ImageFilter.GaussianBlur(radius=(1.03,4.6,12.4)[batch])))
field=np.clip(field+(np.random.default_rng(907).standard_normal(field.shape).astype('f')*.074)*(1.-field),0.,1.)
Image.fromarray(np.uint8(field*255)).save('assets/stand.jpg',quality=93)

