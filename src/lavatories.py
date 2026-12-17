"""Lufthansa classic A380 • passenger washrooms. Interior coordinates in metres.
Local +u is right from entry, +v is into the room. First port reflects u.
"""
from studio import *
from section import half, surface
from outlines import windows
from dataclasses import dataclass

def finishes():
    global M
    M=Paint()
    def f(name,*a,**kw):return mat('Lav • '+name,*a,**kw)
    M.main=f('Cloud mica','d2d1cd',.39,noise=(310,.14,.00032,.065))
    M.upper=f('Almond mica','d8d1c5',.39,noise=(305,.13,.0003,.065))
    M.white=f('Pearl acrylic','f5f2ea',.265,coat=.19)
    M.china=f('Vitreous enamel','f7f7f4',.16,coat=.39)
    M.liner=f('Warm white','e9e6df',.37,noise=(265,.08,.00026))
    M.stone=f('Mineral fleck','deded8',.22,.04,noise=(465,.19,.00024,.26),coat=.16)
    M.grey=f('Shadow line','777570',.41,.2)
    M.grip=f('Rubber','292b2e',.5)
    M.black=f('Infra-red sensor','16222a',.109,.55,coat=.3)
    M.al=f('Champagne nickel','c2b9a9',.29,.79,noise=(360,.055,.00015))
    M.steel=f('Spun stainless','c7ced1',.26,.927,noise=(370,.041,.00009))
    M.chrome=f('Chrome','dfe5e6',.127,.955,coat=.18)
    M.mirror=f('Silvered glass','f4f6f7',.034,1.0)
    M.floor=f('Slate non-slip','68676a',.58,noise=(189,.31,.0009,.20))
    M.dark=f('Smoked basalt','49403a',.22,.15,noise=(425,.117,.00031,.45),coat=.27)
    M.tile=f('Espresso floor','453830',.34,noise=(75,.14,.00047,.13))
    M.wood=f('Golden oak','bd8953',.31,coat=.19)
    nt=M.wood.node_tree
    if not nt.nodes.get('Grain'):
        coord=nt.nodes.new('ShaderNodeTexCoord');coord.location=(-1100,0)
        stretch=nt.nodes.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY';stretch.location=(-912,0)
        stretch.inputs[1].default_value=(72,49,2.1)
        n=nt.nodes.new('ShaderNodeTexNoise');n.name='Grain';n.location=(-702,0)
        n.inputs['Scale'].default_value=1.25;n.inputs['Detail'].default_value=4.8
        ramp=nt.nodes.new('ShaderNodeValToRGB');ramp.location=(-452,0)
        for elem,pos,color in zip(ramp.color_ramp.elements,(.20,.80),('85522e','dfa76a')):
            elem.position=pos;elem.color=(*srgb(color),1.)
        for a,b in [(coord.outputs['Object'],stretch.inputs[0]),(stretch.outputs[0],n.inputs[0]),(n.outputs[0],ramp.inputs[0]),(ramp.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])]:nt.links.new(a,b)
    M.leather=f('Sand leather','d5b994',.45,noise=(510,.26,.00045,.05),sheen=.12)
    M.piping=f('Honey piping','a88466',.45)
    M.cloth=f('Cotton','f7f7f4',.68,noise=(525,.32,.00053,.12),sheen=.37)
    M.red=f('Signal red','d14032',.27)
    M.blue=f('Water blue','007199',.25)
    M.navy=f('Indigo','1c3866',.29,coat=.15)
    M.green=f('Free','6dc992',.22,.1,.38)
    M.rose=f('Crimson petals','ae001c',.41,sheen=.25)
    M.petals=f('Scarlet edges','e61d3b',.4,sheen=.27)
    M.leaf=f('Rose leaves','3e6e2e',.48)
    M.form=f('Warm diffuser','fff0d4',.31,emit=2.45)
    M.light=f('Neutral light','fff8ee',.33,emit=3.12)
    M.night=f('Courtesy light','94c7ff',.27,emit=2.15)
    M.yellow=f('Afterglow','ffec9c',.38)
    M.print=imgmat('Lav • Bilingual stencils',ASSET/'lavatories/placards.png',rough=.38)
    for n in M.print.node_tree.nodes:
        if n.type=='TEX_IMAGE' and not n.image.packed_file:n.image.pack()

def label(b,i,x,y,z,w,h,side=-1):
    """Decal facing -v, +v, -u or +u. Isolated UVs stay readable in mirrors."""
    l=(i%4+.004)/4;r=l+.992/4;t=1-(i//4+.009)/8;bot=t-.982/8
    dx,dy={-1:(1,0),1:(-1,0),-2:(0,-1),2:(0,1)}[side]
    b.poly([(x+dx*a*w/2,y+dy*a*w/2,z+c*h/2) for a,c in [(-1,-1),(1,-1),(1,1),(-1,1)]],M.print,uv=[(l,bot),(r,bot),(r,t),(l,t)])

def outline(w,d,r,n=5):
    r=min(r,w*.499,d*.499)
    return [(u*(w/2-r)+r*cos((i+j/n)*pi/2),v*(d/2-r)+r*sin((i+j/n)*pi/2))
            for i,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(n+1)]
def slab(b,x,y,z,w,d,h,r,ma,e=.003,n=5):
    e=min(e,h*.48,r*.94)
    b.grid([[(x+i,y+j,z+k) for i,j in outline(w-2*off,d-2*off,r-off,n)]
            for off,k in [(e,-h/2),(0,-h/2+e),(0,h/2-e),(e,h/2)]],ma,True,cap=True)
def rail(b,center,z,length,side=0,fixed=.034,rad=.015):
    # Polished returns with an escutcheon on either end. side 0 = +u wall,
    # 1 = -u wall, 2 = rear wall.
    def p(i,v):return [(fixed+v,center+i,z),(fixed-v,center+i,z),(center+i,fixed-v,z)][side]
    a=length*.5
    pts=[]
    for s in (-1,1):
        for r,l,depth,ma in [(.036,0,.008,M.al),(.031,.008,.013,M.chrome),(.018,.012,.035,M.chrome)]:
            b.cylinder(p(s*a,l),p(s*a,depth),r,ma,20)
        bend=[p(s*(a-.04+.04*cos(i*pi/12)),.034+.04*sin(i*pi/12)) for i in range(7)]
        pts.extend(bend if s<0 else bend[::-1])
    b.tube(pts,rad,M.chrome,12)
def disc(b,x,y,z,r,ma,l=.006,n=24):
    b.cylinder((x,y,z),(x,y-l,z),r,ma,n)
def stack(b,x,y,profile,ma,n=28):
    b.grid([[(x+r*c,y+r*s,z) for c,s in circle(n)] for z,r in profile],ma,True,cap=True)
def switch(b,x,y,z,call=False):
    b.box((x,y-.006,z),(.125,.013,.126),M.liner,.006,seg=1)
    for rad,k,m in [(.044,.014,M.steel),(.040,.017,M.white),(.021,.019,M.al if call else M.blue)]:
        disc(b,x,y-k,z+.008,rad,m,.004)
    label(b,20 if call else 11,x,y-.0131,z-.044,.079,.023)
    disc(b,x+.046,y-.013,z+.044,.004,M.green,.002,10)

@dataclass(frozen=True)
class Room:
    key:str
    kind:str
    origin:tuple
    angle:float
    w:float
    d:float
    height:float
    access:bool=False
    reflect:bool=False
    @property
    def first(self):return self.kind=='First'
    @property
    def side(self):return self.kind in ('Bay','Tail')
    @property
    def wide(self):return self.w>1.3 and not self.side and not self.first
    @property
    def outer(self):return M.upper if self.origin[2]>7 else M.main
    def world(self,u,v,z):
        if self.reflect:u=-u
        x,y,h=self.origin
        return x+u*cos(self.angle)-v*sin(self.angle),y+u*sin(self.angle)+v*cos(self.angle),h+z
    def roof(self,u,v):
        if not (self.first or self.side):return self.height
        x,y,base=self.world(u,v,0)
        return min(self.height,surface(x,y)-base-.25,surface(x,abs(y)+.243)-base-.005)
    def span(self,v):
        return self.w-.32*(v/self.d)**1.5 if self.first else self.w
    def gate(self):
        if self.first:return .495,.748,1.978
        width=.742 if self.access else (.695 if self.w>1.45 else .610)
        return (.075+width*.5 if self.w<1.24 else self.w*.46),width,min(1.965,self.height-.102)

def layout():
    out=[]
    for i,(x0,x1) in enumerate(((14.57,16.11),(30.93,32.01),(32.76,34.29),(52.45,53.61))):
        for s in (-1,1):
            out.append(Room('M%d%s'%(i+1,'R' if s>0 else 'L'),'Centre',(x1 if s>0 else x0,s*1.02,5.15),pi if s>0 else 0,x1-x0,1.019,2.215,i==1 and s>0))
    out.extend([Room('M5C','Stair',(54.49,.49,5.15),-pi/2,.98,1.08,1.99),
                Room('M5R','Stair',(54.88,1.93,5.15),-pi/2,1.43,.84,1.99)])
    for s in (-1,1):
        suffix='R' if s>0 else 'L'
        out.extend([Room('U1'+suffix,'First',(11.54,.85*s,7.9),pi/2,1.815,3.10,2.195,False,s<0),
                    Room('U2'+suffix,'Bay',(22.66 if s>0 else 23.99,1.43*s,7.9),0 if s>0 else pi,1.33,1.49,2.20),
                    Room('U3'+suffix,'Centre',(39.8 if s>0 else 38.225,.82*s,7.9),pi if s>0 else 0,1.575,.819,2.195,s<0)])
    out.append(Room('U4R','Tail',(53.04,1.41,7.9),0,1.45,1.386,2.16))
    return out

class RoomBuild:
    def __init__(self,room,col,cache):
        self.r=room;self.col=col;self.cache=cache;self.objects=[]
    def add(self,part,variant,make,x=0,y=0,z=0,turn=0):
        r=self.r;key=(part,variant,r.reflect)
        name='WC '+r.key+' • '+part
        if key in self.cache:
            ob=copy(self.cache[key],name,self.col)
        else:
            b=Batch();make(b)
            if r.reflect:
                for i,coords in b.uvs.items():
                    b.uvs[i]=[coords[j] for j in (1,0,3,2)]
            ob=b.finish(name,self.col);self.cache[key]=ob
        ob.location=r.world(x,y,z)
        ob.rotation_euler.z=r.angle+(-turn if r.reflect else turn)
        if r.reflect:ob.scale.x=-1
        self.register(ob,part)
    def register(self,ob,part):
        ob['lavatory']=self.r.key;ob['component']=part;ob['layout']=self.r.kind
        ob['accessible']=self.r.access
        self.objects.append(ob)
    def lamp(self,part,p,target,width,watts,tint,depth=None):
        ob=area('WC '+self.r.key+' • '+part,self.r.world(*p),self.r.world(*target),width,watts,self.col,tint,depth)
        if depth is not None:ob.rotation_euler.rotate_axis('Z',self.r.angle)
        ob.data.specular_factor=.13
        self.register(ob,part)

def floor(b,r):
    w,d=r.w,r.d
    def layer(z,ma,pad):
        vs=np.linspace(pad,d-pad,19 if r.first else 2)
        b.grid([[(pad,v,z),(r.span(v)-pad,v,z)] for v in vs],ma,s=False)
        for side in (-1,1):
            b.grid([[(pad if side<0 else r.span(v)-pad,v,k) for k in (0,z)] for v in vs],M.grey,rev=side<0)
        for v in (pad,d-pad):
            b.grid([[(u,v,k) for u in (pad,r.span(v)-pad)] for k in (0,z)],M.steel,rev=v>d/2)
        b.grid([[(pad,v,0),(r.span(v)-pad,v,0)] for v in vs],M.grey,s=False,rev=True)
    layer(.022,M.tile if r.first else M.floor,.002)
    if r.first:
        for i in range(1,9):
            y=d*i/9
            b.box((r.span(y)/2,y,.022), (r.span(y)-.063,.002,.001),M.grip)
        for x in (.46,.91,1.36):b.box((x,d/2,.022),(.002,d-.083,.001),M.grip)
    for x in ((.034,) if r.first else (.034,w-.034)):
        b.box((x,d/2,.054),(.016,d-.072,.08),M.dark if r.first else M.grey,.006,seg=1)
    if not r.side:
        x=r.span(d)/2
        b.box((x,d-.034,.055),(x*2-.073,.018,.074),M.grey,.006,seg=1)
    x=.198 if r.first else r.w*.54
    y=.259
    stack(b,x,y,[(.022,.042),(.023,.042),(.024,.037)],M.steel)
    for k in range(-3,4):
        b.box((x,y+.008*k,.0243),(.060-.0028*k*k,.004,.0009),M.grip)

def wall(b,p,q,num,r,bottom=.014):
    """Loft both faces of a wall to their intersections with the ceiling."""
    a=[p(t) for t in np.linspace(0,1,num+1)]
    c=[q(t) for t in np.linspace(0,1,num+1)]
    def line(pts,k):return [(u,v,bottom if k==0 else r.roof(u,v)-.003) for u,v in pts]
    a0,a1,c0,c1=line(a,0),line(a,1),line(c,0),line(c,1)
    b.grid([a0,a1],r.outer)
    b.grid([c1,c0],M.liner)
    b.grid([a1,c1],M.liner)
    b.grid([c0,a0],M.grey)
    for i in (0,-1):b.poly([a0[i],c0[i],c1[i],a1[i]],M.liner,rev=i==-1)

def shell(b,r):
    n=36 if r.first else 24 if r.side else 1
    d=r.d
    wall(b,lambda t:(0,d*(1-t)),lambda t:(.03,d*(1-t)),n,r)
    wall(b,lambda t:(r.span(d*t),d*t),lambda t:(r.span(d*t)-.03,d*t),n,r)
    if r.first:
        # Fillet strip at the shoulder where the cove washes the contoured headliner.
        for h,m in [(.008,M.al),(.019,M.form),(.033,M.white)]:
            b.tube([(r.span(v)-.036,v,r.roof(r.span(v),v)-.058+h) for v in np.linspace(.035,d-.04,55)],.007,m,8)
        b.grid([[(r.span(v)-u,v,r.roof(r.span(v),v)-h) for u,h in ((.029,.13),(.044,.075),(.051,.055),(.048,.038),(.033,.037))] for v in np.linspace(.035,d-.04,55)],M.white)
        return
    for x in (.035,r.w-.035):
        top=r.roof(x,.072)-.044
        b.cylinder((x,.069,.029),(x,.069,top),.012,M.al,12)
    if r.wide:
        # Tip-up nappy changing station, hinge and recessed clasp.
        z=1.35
        for x,m,thick in [(.043,M.grey,.028),(.065,M.liner,.033),(.088,M.white,.022)]:
            b.box((x,d*.51,z),(thick,d-.198,.655),m,.014)
        for v in (.18,d-.18):
            b.cylinder((.085,v-.05,1.026),(.085,v+.05,1.026),.019,M.chrome,18)
        b.box((.10,d*.51,z+.265),(.012,.139,.043),M.steel,.005)
        b.box((.107,d*.51,z+.265),(.009,.10,.018),M.grey,.004,seg=1)
        label(b,9,.0995,d*.51,z+.087,.249,.077,2)
        label(b,21,.0995,d*.51,z-.138,.298,.072,2)
    else:
        rail(b,d*.49,.81,min(.58,d*.6))
        if r.access:rail(b,d*.47,1.119,.53)
        b.box((.045,.431,1.506),(.029,.508,.466),M.liner,.012)
        b.box((.062,.431,1.506),(.007,.485,.44),M.mirror,.003)
        label(b,21,.031,.431,1.18,.274,.065,2)

def backwall(b,r):
    d=r.d
    wall(b,lambda t:(r.span(d)*(1-t),d),lambda t:(r.span(d-.03)*(1-t),d-.03),24 if r.first or r.side else 1,r)
    if r.first:return
    if r.side:
        return
    if r.wide:
        rail(b,r.w*.36,.84,.697,2,d-.029)
        if r.access or r.key.startswith('U3'):rail(b,r.w*.4,1.14,.695,2,d-.029)
        switch(b,.248,d-.031,1.018)
        switch(b,.401,d-.031,1.018,True)
        label(b,10,.346,d-.0305,.695,.236,.055)
        label(b,21,r.w*.527,d-.0305,1.51,.303,.072)
        b.box((.82,d-.046,1.766),(.197,.035,.068),M.al,.009)
        label(b,25,.82,d-.064,1.766,.18,.054)
        # Recessed paper-towel pull and pair of snap retainers.
        b.box((.868,d-.04,1.254),(.225,.025,.166),M.liner,.01)
        b.box((.868,d-.055,1.254),(.171,.009,.038),M.grey,.004)
        b.box((.868,d-.062,1.248),(.135,.011,.026),M.cloth,.004)
        label(b,27,.868,d-.053,1.296,.14,.032)
        for x in (.775,.961):disc(b,x,d-.053,1.19,.006,M.steel,.002,12)
        # Recessed first aid / sanitary supply cabinet.
        b.box((.332,d-.038,1.571),(.493,.019,.532),M.grey,.009,seg=1)
        b.box((.332,d-.049,1.571),(.489,.018,.527),M.liner,.008)
        disc(b,.533,d-.058,1.583,.023,M.steel)
        b.box((.533,d-.065,1.58),(.006,.002,.027),M.grip)
        label(b,19,.328,d-.0585,1.438,.148,.037)
    else:
        switch(b,.132,d-.032,1.045)
        switch(b,.291,d-.032,1.045,True)
        label(b,10,.292,d-.031,.921,.277,.057)
        b.box((.33,d-.053,1.523),(.534,.05,.582),M.white,.022)
        label(b,9,.33,d-.0785,1.505,.248,.075)
        disc(b,.33,d-.078,1.766,.022,M.steel)
        for x in (.15,.51):b.cylinder((x-.04,d-.072,1.237),(x+.04,d-.072,1.237),.014,M.al,12)

def ceiling(b,r):
    w,d=r.w,r.d
    def patch(x0,x1,y0,y1,n,m):
        def row(t,k):
            v=y0+(y1-y0)*t
            return [(u,v,r.roof(u,v)-k) for u in np.linspace(x0,r.span(v) if x1 is None else x1,n+1)]
        for k,ma in [(0,r.outer),(.027,M.liner)]:
            b.grid([row(t,k) for t in np.linspace(0,1,m+1)],ma,rev=k>0)
    if r.side:
        # Match the U-deck pressure window. Build an actual open, radiused return
        # through both skins of the compound-curved ceiling, with no opaque card.
        x0=r.origin[0]
        xc=min([x for x in windows('U') if min(x0,r.world(w,0,0)[0])+.19<x<max(x0,r.world(w,0,0)[0])-.19],key=lambda x:abs(x-x0))
        u=abs(xc-x0)
        def v_at(x,z):return half(r.world(x,0,0)[0],z+7.9)-abs(r.origin[1])-.245
        lo,hi=u-.249,u+.249
        y0=.922 if r.kind=='Tail' else 1.04
        patch(0,w,0,y0,14,23)
        patch(0,lo,y0,d,8,13);patch(hi,w,y0,d,10,13)
        # Radial interpolation, using an evenly sampled rectangular outside loop.
        border=[]
        for a,c in [((hi,d),(lo,d)),((lo,d),(lo,y0)),((lo,y0),(hi,y0)),((hi,y0),(hi,d))]:
            border.extend([(a[0]+(c[0]-a[0])*t/10,a[1]+(c[1]-a[1])*t/10) for t in range(10)])
        def oval(width,height):
            return [(u+x,v_at(u+x,1.051-z)) for x,z in outline(width,height,.147,9)]
        # First rounded corner starts halfway up the right edge.
        border=border[-5:]+border[:-5]
        for k in (0,.027):
            rows=[]
            for t in np.linspace(0,1,7):
                row=[]
                for (ax,ay),(cx,cy) in zip(border,oval(.388,.477)):
                    x=ax+(cx-ax)*t;y=ay+(cy-ay)*t
                    row.append((x,y,r.roof(x,y)-k))
                rows.append(row)
            b.grid(rows,M.liner,True,rev=k>0)
        rows=[[(x,y,r.roof(x,y)-k) for x,y in oval(ww,hh)] for ww,hh,k in
              [(.388,.477,.027),(.372,.467,.039),(.352,.438,.044),(.316,.406,.032),(.293,.378,.009),(.293,.378,0),(.388,.477,0)]]
        b.grid(rows,lambda i,j:M.grey if i==4 else M.white,True,rev=True)
        b.tube(rows[2],.004,M.liner,8,True)
    else:patch(0,None,0,d,28 if r.first else 1,42 if r.first else 1)
    for p in lights(r):
        x,y,z=p
        if r.side or r.first:
            loop=[(x+u,y+v) for u,v in outline(.354,.157,.056)]
            b.grid([[(u,v,z+.018) for u,v in loop],[(u,v,r.roof(u,v)-.016) for u,v in loop]],M.liner,True)
        slab(b,x,y,z+.013,.362,.165,.027,.059,M.al)
        slab(b,x,y,z-.002,.337,.139,.012,.05,M.form if r.first else M.light)
    x,y,z=lights(r)[0]
    # Smoke detector and circular extraction bezel.
    for off in (-.257,.254):
        a=x+off
        if a<.07 or a>w-.07:continue
        z=min(r.roof(a+u,y+v) for u in (-.055,.055) for v in (-.055,.055))-.058
        stack(b,a,y,[(z-.008,.043),(z,.055),(z+.034,.055)],M.liner)
        if r.first or r.side:
            loop=[(a+.053*u,y+.053*v) for u,v in circle(28)]
            b.grid([[(u,v,z+.02) for u,v in loop],[(u,v,r.roof(u,v)-.014) for u,v in loop]],M.liner,True)
        stack(b,a,y,[(z-.009,.035),(z-.008,.035)],M.grey)
        for j in range(-4,5):b.box((a,y+j*.007,z-.01),(.068-.002*j*j,.003,.003),M.liner)
        if off>0:
            b.cylinder((a,y,z-.014),(a,y,z-.011),.005,M.green,10)

def lights(r):
    pts=[(.42,.601),(.394,2.1)] if r.first else [(r.w*.49,.25 if r.side else r.d*.49)]
    return [(x,y,min(r.roof(x+dx,y+dy) for dx in (-.183,.183) for dy in (-.084,.084))-.056) for x,y in pts]

def entry(b,r):
    w=r.w
    x,width,h=r.gate()
    left=x-width/2;right=x+width/2
    for a,c,low in [(0,left,.012),(right,w,.012),(left,right,h)]:
        wall(b,lambda t:(a+(c-a)*t,.019),lambda t:(a+(c-a)*t,.054),15 if r.first else 1,r,low)
    for u in (left,right):
        b.box((u,.036,h/2+.006),(.019,.046,h-.012),M.al,.007)
        b.box((u,.011,h/2+.006),(.025,.008,h-.013),M.liner,.003,seg=1)
    for u in (.034,w-.034):
        height=r.roof(u,.04)-.038
        b.box((u,.036,height/2+.012),(.065,.067,height),r.outer,.026,seg=3)
    b.box((x,.035,.021),(width,.067,.017),M.steel,.006)
    b.box((x,.031,h),(width+.024,.049,.015),M.al,.006)
    for a,c in [(.044,left-.013),(right+.013,w-.045)]:
        if c-a<.025:continue
        b.box(((a+c)/2,.016,.083),(c-a,.009,.124),M.al,.004,seg=1)
        if c-a>.18:
            b.box(((a+c)/2,.017,.441),(c-a-.019,.029,.035),M.liner,.014)
    # Hinged ashtray, finger pull and stamped bilingual legend.
    u=right+min(.132,(w-right)*.47)
    b.box((u,.014,1.04),(.09,.013,.105),M.grey,.005,seg=1)
    b.box((u,.008,1.04),(.084,.012,.098),M.steel,.006,seg=1)
    b.box((u,.005,1.063),(.068,.008,.015),M.grip,.003,seg=1)
    b.box((u,.004,1.046),(.064,.006,.008),M.chrome,.002,seg=1)
    label(b,4,u,.0186,1.256,.112,.040)
    label(b,13,x,.0185,h+.047,.206,.055)
    if r.first:label(b,14,1.192,.0186,1.52,.341,.088)
    elif r.access:label(b,12,x,.0182,h+.139,.288,.077)
    if w-right>.315 and not r.first:
        u=(right+w)/2
        b.box((u,.018,.272),(w-right-.106,.004,.214),M.grey,.0015,seg=1)
        b.box((u,.015,.272),(w-right-.112,.004,.207),r.outer,.0015,seg=1)
        for k in range(7):
            b.box((u,.012,.215+k*.017),(w-right-.156,.006,.008),M.grey,.003,seg=1)

def door(b,r):
    _,width,h=r.gate()
    x=.5
    leaf=width/2-.016
    for s in (-1,1):
        u=x+s*(leaf/2+.004)
        b.box((u,.034,(h+.019)/2),(leaf,.031,h-.056),r.outer,.006)
        b.box((u,.051,(h+.019)/2),(leaf-.008,.005,h-.066),M.liner,.002,seg=1)
        b.box((u,.017,.089),(leaf-.007,.005,.103),M.al,.002,seg=1)
        b.box((u,.015,h-.051),(leaf-.004,.01,.017),M.al,.004,seg=1)
    b.cylinder((x,.024,.038),(x,.024,h-.024),.007,M.grey,12)
    for j in range(21):
        z=.048+(h-.088)*j/21
        b.cylinder((x,.024,z),(x,.024,z+(h-.088)/42),.0076,M.al,8)
    # Seat-belt reminder, slim louvred air transfer grille, hinge fasteners.
    u=x+.12
    b.box((u,.057,1.403),(.211,.012,.077),M.al,.005,seg=1)
    label(b,25,u,.0632,1.403,.199,.065,1)
    for s in (-1,1):
        u=x+s*(leaf/2+.004)
        b.box((u,.017,.23),(leaf-.051,.007,.123),M.liner,.003,seg=1)
        for j in range(8):
            b.box((u,.013,.187+j*.012),(leaf-.076,.002,.006),M.grey)
            b.box((u,.011,.19+j*.012),(leaf-.076,.004,.004),M.liner)
        for dz in (.042,.126,h-.053):
            for side in (-1,1):
                disc(b,u+side*(leaf*.5-.023),.0138,dz,.0042,M.chrome,.002,10)
    # The black and yellow pressure plate straddles the bi-fold seam.
    for y,ww,hh,ma in [(.014,.336,.111,M.grip),(.009,.296,.084,M.yellow)]:
        for s in (-1,1):disc(b,x+s*(ww-hh)*.5,y,1.048,hh*.5,ma,.0046,26)
        b.box((x,y-.0023,1.048),(ww-hh,.0046,hh),ma)
    label(b,0,x,.004,1.048,.232,.075)
    b.box((x,.0034,1.048),(.004,.001,.114),M.grey)
    label(b,1,x-.136,.0179,1.537,.222,.135)
    label(b,31,x+.09,.0179,1.537,.135,.135)
    if r.access:label(b,12,x+.127,.0178,1.371,.197,.062)
    for z,idx in [(1.397,3),(1.352,2)]:
        u=x-.137
        b.box((u,.013,z),(.124,.016,.04),M.steel,.007)
        b.box((u,.007,z),(.103,.008,.033),M.grip,.003,seg=1)
        label(b,idx,u,.0025,z,.093,.027)
    # Latch, lounge-side grab and contrasting lock direction.
    b.box((x-.133,.06,1.179),(.206,.017,.066),M.al,.008)
    b.box((x-.133,.07,1.179),(.17,.007,.031),M.grip,.003,seg=1)
    b.box((x-.09,.079,1.179),(.071,.024,.038),M.chrome,.008)
    label(b,5,x-.133,.054,1.265,.221,.053,1)
    label(b,6,x-.133,.054,1.532,.223,.058,1)
    label(b,1,x+.136,.054,1.71,.222,.135,1)
    label(b,31,x-.09,.054,1.71,.135,.135,1)
    for z in (.939,1.116):b.cylinder((x+.08,.052,z),(x+.08,.103,z),.012,M.chrome,12)
    b.cylinder((x+.08,.102,.929),(x+.08,.102,1.126),.013,M.chrome,12)
    for x1 in (x-.163,x+.145):
        b.cylinder((x1,.054,h-.109),(x1,.085,h-.109),.011,M.steel,16)
        b.ball((x1,.087,h-.099),(.015,.011,.021),M.chrome,12,6)

def toilet(b,raised=False):
    """Vacuum unit with sculpted shell, funnel, separate seat, pivot and cover."""
    def shape(w,d,y,z):
        return [(w*c*(1-.07*s),y+s*d,z) for c,s in circle(48)]
    slab(b,0,-.135,.145,.391,.253,.227,.065,M.liner,.026,7)
    slab(b,0,-.042,.239,.418,.083,.432,.039,M.liner,.014,7)
    slab(b,0,-.231,.043,.363,.346,.042,.101,M.grey,.012)
    b.grid([shape(*p) for p in [(.17,.164,-.23,.036),(.181,.184,-.235,.066),(.179,.191,-.24,.188),(.19,.207,-.256,.29),(.204,.222,-.271,.345),(.211,.236,-.28,.393),(.212,.235,-.28,.418),(.208,.23,-.28,.428),(.155,.184,-.28,.428),(.145,.172,-.28,.419)]],M.china,True)
    b.grid([shape(*p) for p in [(.145,.172,-.28,.419),(.139,.17,-.28,.379),(.123,.143,-.279,.316),(.093,.104,-.252,.288),(.047,.054,-.24,.261),(.036,.039,-.24,.223)]],M.steel,True)
    stack(b,0,-.24,[(.218,.041),(.224,.041)],M.grip)
    for x in (-.118,.118):
        b.box((x,-.093,.445),(.067,.070,.043),M.white,.014)
        b.cylinder((x-.034,-.101,.463),(x+.034,-.101,.463),.019,M.chrome,20)
    b.grid([shape(*p) for p in [(.198,.211,-.295,.434),(.206,.215,-.295,.44),(.209,.219,-.295,.454),(.202,.214,-.295,.466),(.18,.196,-.295,.47),(.147,.166,-.295,.467),(.14,.16,-.295,.456),(.14,.158,-.295,.436)]],M.white,True,True)
    def cover(k,z):
        pts=shape(.208*k,.219*k,-.295,z)
        if raised:
            return [(x,-.101+(y+.101)*.08+(h-.462)*.9968,.462-(y+.101)*.9968+(h-.462)*.08) for x,y,h in pts]
        return pts
    b.grid([cover(k,z) for k,z in [(.949,.47),(.985,.471),(1,.48),(.99,.492),(.94,.496),(.71,.50),(.43,.503),(.13,.504)]],M.china,True,cap=True)
    if raised:
        for x in (-.123,.123):
            for z in (.567,.755):disc(b,x,-.119-(z-.567)*.08,z,.013,M.grey,.008,14)
    b.box((0,-.033,.352),(.45,.066,.235),M.liner,.028)
    b.box((0,-.08,.479),(.177,.018,.023),M.chrome,.006,seg=1)

def paper(b,x,y,z):
    b.box((x,y,z),(.191,.02,.146),M.grey,.008)
    b.box((x,y-.012,z),(.164,.006,.119),M.grip,.003,seg=1)
    for dx in (-.072,.072):b.box((x+dx,y-.038,z),(.009,.075,.069),M.al,.004,seg=1)
    for w,rad,ma in [(.159,.019,M.al),(.114,.056,M.cloth),(.116,.021,M.piping),(.117,.012,M.grey)]:
        b.cylinder((x-w/2,y-.048,z),(x+w/2,y-.048,z),rad,ma,24)
    b.grid([[(x+i*.049,y-.103+a,z+dz+.004*i) for i in (-1,0,1)] for a,dz in [(0,.012),(-.003,0),(-.005,-.033),(-.001,-.062),(-.008,-.099)]],M.cloth,rev=True)

def faucet(b,x,y,z,first=False):
    if first:
        base=(x,y,z)
        disc(b,x,y,z,.041,M.chrome,.022)
        b.tube([base,(x,y-.128,z),(x,y-.147,z-.003),(x,y-.16,z-.016),(x,y-.163,z-.029)],.018,M.chrome,18)
        stack(b,x,y-.163,[(z-.039,.014),(z-.031,.017),(z-.026,.017)],M.steel)
        for off,ma in [(-.096,M.red),(.096,M.blue)]:
            disc(b,x+off,y,z,.034,M.al,.025)
            disc(b,x+off,y-.024,z,.023,M.chrome,.047)
            disc(b,x+off,y-.071,z,.016,M.steel,.003)
            disc(b,x+off,y-.074,z,.004,ma,.001,14)
            b.cylinder((x+off,y-.06,z-.015),(x+off,y-.06,z-.063),.008,M.chrome,12)
        return
    b.box((x,y-.037,z),(.101,.077,.054),M.chrome,.021)
    b.box((x,y-.074,z-.005),(.068,.008,.024),M.black,.004)
    b.box((x,y-.042,z+.026),(.084,.054,.006),M.steel,.003,seg=1)
    for dx,m in [(-.022,M.red),(.022,M.blue)]:
        stack(b,x+dx,y-.044,[(z+.029,.016),(z+.031,.016),(z+.033,.012)],m,18)
        stack(b,x+dx,y-.044,[(z+.033,.011),(z+.034,.011)],M.white,16)
    stack(b,x,y-.06,[(z-.034,.012),(z-.027,.016),(z-.023,.016)],M.grip,18)
    disc(b,x-.106,y,z,.026,M.steel,.029)
    disc(b,x-.106,y-.028,z,.013,M.chrome,.033)
    disc(b,x-.106,y-.06,z,.022,M.steel,.009)

def drain(b,x,y,z):
    for k,r,ma in [(0,.031,M.chrome),(.001,.024,M.grip),(.002,.016,M.al)]:
        stack(b,x,y,[(z+k-.002,r),(z+k+.001,r)],ma,28)
    for i,j in circle(7):stack(b,x+.009*i,y+.009*j,[(z+.003,.0019),(z+.0036,.0019)],M.grip,7)

def counter(b,length,first=False):
    # Build both skins of the vanity around an open sink. The Corian edge
    # follows the circular bowl proud of the cabinet, with a rolled lip.
    x=.0 if first else .063
    y=-.231 if first else -.203
    h=.884 if first else .862
    a=length*.5
    def rim(w,d,height):
        if first:return [(x+u,y+v,height) for u,v in outline(w*2,d*2,.038,15)]
        return [(x+u*w,y+v*d,height) for u,v in circle(64)]
    def edge(p,z):
        if first:
            return [(u,y+v,z) for u,v in outline(2*(a-p),.454-2*p,.024-p,15)]
        out=[]
        for i,j,_ in rim(1,1,0):
            u,v=i-x,j-y
            # Intersect radial lines with the rectangular outer perimeter.
            t=min((copysign(a-p,u)-x)/u if abs(u)>1e-7 else 1e5,
                  (((-p if v>0 else (-.404 if first else -.30)+p)-y)/v if abs(v)>1e-7 else 1e5))
            if not first:t=max(t,.201-p)
            out.append((x+t*u,y+t*v,z))
        return out
    ma=M.dark if first else M.stone
    b.grid([edge(.011,h-.066),edge(.003,h-.06),edge(0,h-.049),edge(0,h-.012),edge(.003,h-.004),edge(.011,h)],ma,True)
    if first:
        # Projecting ceramic inset on a solid basalt countertop.
        b.grid([edge(.011,h),rim(.255,.193,h)],M.dark,True)
        b.grid([edge(.011,h-.066),rim(.235,.171,h-.066)],M.dark,True,rev=True)
        rows=[rim(*q) for q in [(.272,.217,h-.067),(.276,.221,h-.05),(.276,.221,h+.006),(.271,.216,h+.012),(.225,.151,h+.012),(.215,.141,h+.005),(.207,.135,h-.071),(.195,.126,h-.084),(.174,.113,h-.09),(.06,.046,h-.092)]]
        b.grid(rows,M.china,True)
        b.poly(rows[-1],M.china)
        drain(b,x,y,h-.091)
    else:
        b.grid([edge(.011,h),rim(.186,.175,h),rim(.178,.168,h-.002),rim(.174,.165,h-.008)],ma,True)
        rows=[rim(*q) for q in [(.174,.165,h-.008),(.168,.159,h-.013),(.158,.15,h-.058),(.141,.134,h-.098),(.109,.103,h-.134),(.075,.072,h-.147),(.038,.037,h-.152),(.02,.02,h-.152)]]
        b.grid(rows,M.steel,True);b.poly(rows[-1],M.steel)
        drain(b,x,y,h-.151)
        # Perforated overflow on the back of the bowl.
        for j in range(3):
            for i in range(-2,3):
                disc(b,x+i*.008,y+.156-.003*j-.00025*i*i,h-.031-.009*j,.0026,M.grip,.003,8)
        b.grid([rim(.170,.163,h-.154),rim(.193,.183,h-.067),edge(.011,h-.066)],ma,True)
    b.box((0,-.013,h+.043),(length,.025,.113),ma,.009)
    if a>.294:
        xx=-a+.103
        stack(b,xx,-.156,[(h,.071),(h+.002,.071),(h+.005,.066)],M.chrome)
        stack(b,xx,-.156,[(h+.005,.061),(h+.006,.061)],M.steel)
        b.box((xx,-.13,h+.006),(.069,.007,.003),M.grey)
        b.box((xx,-.093,h+.009),(.061,.009,.009),M.al,.003,seg=1)
        b.poly([(xx+i*.034,-.172+j*.009,h+.0065) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],M.print,uv=[(.501,.127),(.749,.127),(.749,.248),(.501,.248)])

def products(b,x,y,z,first=False):
    # Refillable pump with stepped collar and a satin printed label.
    for i in range(3 if first else 1):
        cx=x+i*.069
        height=(.131,.115,.096)[i]
        finish=(M.white,M.leather,M.navy)[i]
        slab(b,cx,y,z+height/2,.055,.047,height,.014,finish,.007,4)
        label(b,16+i,cx,y-.0239,z+height*.48,.049,.024)
        stack(b,cx,y,[(z+height-.002,.018),(z+height+.008,.016),(z+height+.009,.012),(z+height+.024,.012)],M.al,18)
        if i==2:continue
        stack(b,cx,y,[(z+height+.022,.006),(z+height+.035,.006)],M.white,12)
        b.box((cx,y-.014,z+height+.036),(.017,.046,.008),M.chrome,.003,seg=1)
        b.box((cx,y-.033,z+height+.031),(.016,.008,.009),M.chrome,.002,seg=1)

def vanity(b,l,top):
    # In the vanity frame +x is towards the cabin door.
    a=l/2
    slab(b,0,-.121,.358,l-.018,.234,.68,.042,M.liner,.009)
    slab(b,0,-.144,.388,l-.012,.258,.580,.036,M.main,.01)
    for i,j in [(-a+.01,-.131),(.255,a-.01)]:
        b.box(((i+j)/2,-.139,.744),(j-i,.258,.141),M.main,.014)
    # Trim the door upper edges and carcass below the bowl before finishing.
    # The outer molded apron hides this recess.
    slab(b,0,-.112,.067,l-.038,.2,.089,.036,M.grey)
    for left,right in [(-a+.026,-a+.245),(-a+.249,.212),(.216,a-.027)]:
        if right-left<.02:continue
        x=(left+right)/2
        b.box((x,-.275,.401),(right-left,.012,.581),M.liner,.005,seg=1)
        disc(b,x,-.281,.22,.014,M.steel,.004,16)
        b.box((x,-.286,.22),(.014,.001,.002),M.grip)
    for z in (.616,.412):paper(b,-a+.136,-.285,z)
    label(b,7,-a+.137,-.282,.257,.153,.045)
    label(b,19,.028,-.282,.581,.155,.04)
    b.box((.028,-.286,.656),(.164,.013,.047),M.grey,.006)
    b.box((.028,-.294,.655),(.131,.012,.031),M.cloth,.005)
    counter(b,l)
    b.box((0,-.037,1.017),(l-.007,.076,.287),M.white,.022)
    faucet(b,.063,-.075,.996)
    label(b,8,.183,-.0756,1.059,.155,.04)
    h=top-1.144
    start=len(b.v)
    b.box((0,-.069,top-h/2),(l,.137,h),M.liner,.029)
    for left,right in [(-a+.014,-.018),(-.012,a-.014)]:
        mid=(left+right)*.5
        b.box((mid,-.139,top-h/2+.011),(right-left,.009,h-.062),M.grey,.004,seg=1)
        b.box((mid,-.145,top-h/2+.011),(right-left-.006,.007,h-.069),M.mirror,.003)
    b.box((-.028,-.151,top-h/2),(.013,.009,h-.137),M.al,.004,seg=1)
    def fit_mirror(start):
        if top<1.88:
            front=.596 if top<1.68 else .704
            for i in range(start,len(b.v)):
                x,y,z=b.v[i]
                b.v[i]=(a-(a-x)*front/l,y,z)
    fit_mirror(start)
    b.box((0,-.097,1.142),(l,.123,.085),M.liner,.015)
    for x in (-a+.136,a-.127):
        b.box((x,-.149,1.128),(.174,.034,.036),M.grey,.014)
        b.box((x,-.153,1.118),(.142,.029,.015),M.cloth,.006)
        b.box((x,-.132,1.09),(.193,.036,.012),M.light,.005,seg=1)
    label(b,22,.074,-.159,1.146,.10,.03)
    disc(b,-.067,-.1585,1.145,.021,M.al)
    for x in (-.075,-.059):disc(b,x,-.165,1.145,.003,M.grip,.001,8)
    for i,ma in enumerate((M.red,M.blue,M.white)):disc(b,-.018+i*.014,-.159,1.145,.005,ma,.003,12)
    start=len(b.v)
    b.box((0,-.121,top-.004),(l-.029,.089,.035),M.white,.012)
    b.box((0,-.165,top-.008),(l-.065,.009,.019),M.light,.004,seg=1)
    fit_mirror(start)
    products(b,a-.074,-.156,.863)

def bouquet(b,x,y,z):
    stack(b,x,y,[(z,.034),(z+.004,.036),(z+.018,.031),(z+.142,.024),(z+.168,.028)],M.china)
    for k in (.018,.157):b.ring((x,y,z+k),(0,0,1),.031 if k<.1 else .026,.0015,M.al,24)
    for i,(dx,dy,dz) in enumerate([(-.051,.004,.358),(.033,.011,.381),(.004,-.027,.325)]):
        cx=x+dx;cy=y+dy;cz=z+dz
        b.tube([(x,y,z+.155),(x+dx*.42,y+dy*.58,z+.244),(cx,cy,cz)],.0024,M.leaf)
        for a in range(3):
            angle=1.9*i+a*2.35
            u,v=cos(angle),sin(angle)
            b.ball((x+dx*.64+.026*u,y+dy*.58+.026*v,z+.245+a*.02),(.039,.012,.002),M.leaf,10,5,(.3,-.56,angle))
        b.ball((cx,cy,cz),(.021,.021,.029),M.rose,14,9)
        for k in range(15):
            phase=k*2.4+i
            rr=.009+.0013*k
            u,v=cos(phase),sin(phase)
            rows=[]
            for j in range(6):
                t=j/5
                row=[]
                for l in range(-4,5):
                    a=l/4
                    r1=rr*(.39+.65*t+.22*sin(t*pi)-.24*a*a)+.007*t**5
                    width=.022*a*(.44+.56*sin(t*2.2))
                    row.append((cx+u*r1-v*width,cy+v*r1+u*width,cz-.019+.058*t-.001*k-.006*t*a*a))
                rows.append(row)
            b.grid(rows,M.rose if k%4 else M.petals)
def first_vanity(b):
    l=1.628
    a=l/2
    slab(b,0,-.157,.13,l-.081,.284,.211,.041,M.dark,.012)
    slab(b,0,-.193,.471,l-.004,.378,.61,.033,M.dark,.016)
    b.box((0,-.37,.796),(l-.021,.026,.057),M.dark,.008)
    b.box((0,-.368,.173),(1.49,.018,.019),M.night,.007)
    for x,w in [(-.548,.459),(-.003,.618),(.547,.465)]:
        for i in range(2 if x>.5 else 1):
            h=.294 if x>.5 else .594
            z=.351+i*.303 if x>.5 else .501
            b.box((x,-.39,z),(w,.024,h),M.liner,.009)
            b.box((x,-.406,z+h*.5-.056),(.124,.016,.034),M.chrome,.007)
            b.box((x,-.416,z+h*.5-.056),(.087,.004,.016),M.dark,.002,seg=1)
    counter(b,l,True)
    b.box((0,-.041,.995),(l,.082,.23),M.dark,.01)
    b.box((0,-.088,1.083),(l-.015,.022,.021),M.chrome,.006,seg=1)
    faucet(b,0,-.08,1.035,True)
    b.box((0,-.047,1.537),(l,.092,.929),M.al,.015)
    for left,right in [(-a+.02,-.465),(-.459,.497),(.503,a-.019)]:
        x=(left+right)*.5
        b.box((x,-.095,1.538),(right-left,.011,.89),M.mirror,.004)
    for x in (-.731,.458):
        b.box((x,-.104,1.55),(.032,.009,.773),M.al,.004,seg=1)
        b.box((x,-.109,1.55),(.023,.007,.756),M.form,.003)
    # Tall veneered dispenser with inset cotton stack and covered upper lockers.
    b.box((.659,-.132,1.423),(.301,.204,1.069),M.wood,.018)
    b.box((.659,-.236,1.671),(.26,.018,.538),M.dark,.008,seg=1)
    b.box((.659,-.242,1.671),(.255,.02,.534),M.wood,.009)
    b.box((.659,-.256,1.901),(.194,.02,.051),M.al,.010)
    label(b,29,.659,-.2665,1.901,.157,.041)
    b.box((.659,-.232,1.265),(.259,.033,.212),M.white,.011)
    b.box((.659,-.25,1.265),(.227,.015,.174),M.dark,.006)
    for i in range(9):b.box((.658,-.258-i%3*.002,1.19+i*.018),(.208,.018,.017),M.cloth,.007,seg=1)
    label(b,27,.659,-.235,1.12,.166,.046)
    for x in (.575,.746):disc(b,x,-.234,.995,.03,M.al,.006)
    bouquet(b,-.39,-.146,.885)
    slab(b,-.591,-.282,.899,.288,.177,.029,.026,M.china)
    products(b,-.677,-.244,.914,True)
    for i in range(4):
        b.box((-.675+i*.054,-.323,.959),(.046,.015,.092),M.navy if i<2 else M.white,.006,seg=1)
        label(b,30 if i<2 else 29,-.675+i*.054,-.331,.969,.043,.023)
    for j in range(4):
        b.box((.377,-.268,.9+j*.03),(.164,.221,.029),M.cloth,.014,(0,0,.026*j),seg=2)
        b.box((.377,-.354,.915+j*.03),(.15,.009,.001),M.leather)
    b.box((-.165,-.107,1.911),(.235,.013,.046),M.al,.006)
    label(b,14,-.165,-.114,1.911,.225,.041)
    # Articulated magnifier on the short mirror leaf.
    b.tube([(-.621,-.096,1.553),(-.621,-.155,1.553),(-.486,-.242,1.553),(-.486,-.242,1.439)],.009,M.chrome,12)
    disc(b,-.486,-.222,1.55,.113,M.chrome,.027,48)
    disc(b,-.486,-.25,1.55,.104,M.mirror,.003,48)
    b.ring((-.486,-.253,1.55),(0,1,0),.108,.005,M.chrome,48)

def first_suite(b,r):
    # Tapered bench side with a padded, piped squab and fold-out shelf.
    for z,ma,x,w in [(.188,M.dark,1.385,.37),(.315,M.wood,1.37,.412)]:
        slab(b,x,1.115,z,w,1.627,.242,.051,ma,.015)
    slab(b,1.363,1.102,.448,.435,1.65,.054,.063,M.al,.009)
    slab(b,1.363,1.102,.497,.451,1.659,.105,.068,M.leather,.035,9)
    for z in (.48,.519):
        b.tube([(1.363+i,1.102+j,z) for i,j in outline(.451,1.659,.068,8)],.0026,M.piping,7,True)
    for y in (.735,1.47):
        b.box((1.136,y,.497),(.001,.003,.051),M.piping)
        b.box((1.36,y,.55),(.363,.003,.001),M.piping)
    for v in (.604,1.62):
        b.box((1.161,v,.316),(.016,.203,.044),M.dark,.006)
        b.box((1.151,v,.316),(.009,.17,.028),M.al,.004,seg=1)
    # Forward side ledge and vacuum WC backplate.
    slab(b,1.406,2.526,.29,.145,.842,.535,.043,M.liner,.016)
    b.box((1.329,2.539,.56),(.024,.636,.074),M.liner,.009)
    b.cylinder((1.32,2.502,.56),(1.307,2.502,.56),.021,M.blue,24)
    label(b,11,1.316,2.608,.561,.103,.034,-2)
    b.box((.927,3.008,.739),(.457,.121,.376),M.liner,.018)
    for u in (.822,1.031):paper(b,u,2.945,.788)
    label(b,10,.95,2.95,.619,.266,.055)
    switch(b,.752,3.065,1.114)
    # Compact standing basin on the forward bulkhead with raised splash rim.
    slab(b,.337,2.986,.445,.414,.166,.83,.048,M.liner,.022)
    b.box((.337,3.009,1.044),(.409,.091,.582),M.white,.044,seg=3)
    b.box((.337,2.954,.956),(.32,.038,.492),M.china,.018)
    rows=[]
    for z,w,d in [(.559,.099,.063),(.591,.131,.099),(.685,.187,.134),(.776,.196,.146),(.789,.191,.144),(.789,.161,.114),(.767,.154,.106),(.648,.087,.063),(.644,.037,.031)]:
        rows.append([(.337+w*c,2.877+d*s,z) for c,s in circle(38)])
    b.grid(rows,M.china,True);b.poly(rows[-1],M.steel)
    disc(b,.337,2.933,1.092,.047,M.chrome,.014)
    disc(b,.337,2.918,1.092,.028,M.black,.004)
    label(b,11,.337,2.963,1.216,.143,.05)
    # Changing table stowed flat and framed looking glass beside the entrance.
    b.box((.056,2.511,1.237),(.054,.677,.906),M.grey,.023)
    b.box((.085,2.511,1.237),(.039,.668,.897),M.liner,.017)
    label(b,9,.105,2.51,1.455,.304,.085,2)
    for v in (2.31,2.71):
        b.cylinder((.086,v-.085,.8),(.086,v+.085,.8),.025,M.al,18)
    b.cylinder((.10,2.51,1.616),(.121,2.51,1.616),.034,M.chrome,20)
    rail(b,2.478,.703,.532)
    b.box((1.165,.068,.804),(.521,.029,1.223),M.al,.011)
    b.box((1.165,.084,.804),(.501,.009,1.206),M.mirror,.004)
    for v in (.161,.294):
        b.cylinder((.031,v,1.737),(.077,v,1.737),.016,M.al)
        b.cylinder((.077,v,1.729),(.077,v,1.768),.013,M.chrome)

def stair_returns(b,r):
    # The shallow cupboards flank the door up to X55.22, ahead of the
    # helical stair. Only the wet cell continues under the flight to 55.72.
    for left,right in ((0,.295),(1.218,1.43)):
        x=(left+right)/2;w=right-left
        b.box((x,.177,.994),(w,.326,1.988),r.outer,.021)
        b.box((x,.015,.077),(w-.017,.014,.132),M.al,.005,seg=1)
        for z,h in ((.52,.68),(1.378,.989)):
            b.box((x,.013,z),(w-.029,.009,h),M.grey,.004,seg=1)
            b.box((x,.009,z),(w-.034,.009,h-.006),r.outer,.004)
            disc(b,x,.0044,z+.142,.018,M.steel,.002)
            b.box((x,.002,z+.142),(.021,.001,.004),M.grip)
        for k in range(9):b.box((x,.004,.306+.011*k),(w-.071,.003,.006),M.grey)
        label(b,19,x,.004,1.225,.142,.037)

def furnish(a):
    if a.r.key=='M5R':
        r=a.r
        a.add('Stair returns',r.key,lambda b:stair_returns(b,r))
        a.r=Room(r.key,r.kind,(54.88,1.633,5.15),-pi/2,.913,.84,1.99)
    r=a.r;w,d=r.w,r.d
    shape=(r.kind,round(w,4),round(d,4),r.origin[0] if r.side else None,r.height)
    a.add('Floor pan',shape,lambda b:floor(b,r))
    a.add('Side panels',shape,lambda b:shell(b,r))
    a.add('Divider' if r.key.startswith(('U3','M2')) else 'Rear panel',(shape,r.access),lambda b:backwall(b,r))
    a.add('Headliner',shape,lambda b:ceiling(b,r))
    a.add('Portal',(shape,r.access),lambda b:entry(b,r))
    a.add('Door',(round(r.gate()[1],3),round(r.gate()[2],3),r.access),lambda b:door(b,r),x=r.gate()[0]-.5)
    for k,(x,y,z) in enumerate(lights(r)):
        a.lamp('Ceiling %d'%(k+1),(x,y,z-.016),(x,y,.38),.309,9 if r.first else 7,(1,.919,.827),.115)
    if r.first:
        a.add('Dressing room',0,lambda b:first_suite(b,r))
        a.add('Vacuum unit',False,lambda b:toilet(b),1.335,2.478,0,-pi/2)
        a.add('Rose vanity',0,first_vanity,.033,1.197,0,pi/2)
        a.lamp('Mirror wash',(.232,1.208,1.799),(.583,1.208,.867),.57,4,(1,.902,.791))
        # Recessed strip behind the curved shoulder, aimed into the ceiling.
        v=1.075
        u=r.span(v)-.149
        a.lamp('Bench cove',(u,v,r.roof(r.span(v),v)-.046),(u-.137,v,r.roof(u,v)-.025),.044,1.37,(1,.715,.454),.672)
        a.lamp('Night light',(.448,1.217,.16),(.54,1.217,.02),.33,1.32,(.31,.53,1),.086)
        return
    if r.wide:
        a.add('Vacuum unit',True,lambda b:toilet(b,True),.032,d*.51,0,pi/2)
    else:
        pos=.272 if r.key=='M5R' else .323;depth=d-.032
        if r.side:
            pos=.411 if r.kind=='Tail' else .544
            depth=d-.071
            def fascia(b):
                slab(b,pos,d-.118,.309,.605,.183,.57,.047,M.liner,.013)
                switch(b,pos-.183,d-.224,.467)
                label(b,10,pos,d-.211,.545,.197,.045)
            a.add('Window sill',shape,fascia)
            depth=d-.204
        a.add('Vacuum unit',False,lambda b:toilet(b),pos,depth)
    l=round((1.048 if r.kind=='Bay' else .883) if r.side else d-.143,3)
    cy=.076+l*.5
    top=1.88
    if r.side:top=1.545 if r.kind=='Tail' else 1.757
    a.add('Vanity',(l,top),lambda b:vanity(b,l,top),w-.032,cy,0,-pi/2)
    a.lamp('Basin wash',(w-.232,cy,1.079),(w-.324,cy,.763),.276,1.06,(.84,.93,1),.044)

def build():
    finishes()
    root=collection('Cabin • Lavatories')
    groups={h:collection(label,root) for h,label in [(5.15,'Main • Washrooms'),(7.9,'Upper • Washrooms')]}
    cache={};out={}
    for r in layout():
        col=collection('WC '+r.key+' • '+r.kind,groups[r.origin[2]])
        a=RoomBuild(r,col,cache);furnish(a)
        out[r.key]=a.objects
    return out
