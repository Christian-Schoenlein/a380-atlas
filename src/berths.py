"""Classic A380 long-haul bed envelopes. Coordinates in metres, origin at foot.
The Business foot bays lie beside the next occupant's pillow. Positive
transverse coordinates point to the console in First and outboard in C.
"""
from math import hypot,sqrt
from dataclasses import dataclass
from bisect import bisect_right

U=7.90
BUSINESS=1.98
FIRST=2.07
LATERAL=.368
RUN=sqrt(BUSINESS**2-LATERAL**2)
# At the waist the bed widens on both sides. A one-sided wedge below the
# monitor leaves a channel for the feet of the passenger immediately aft.
SHAPE=[(0,.012,.207),(.080,.012,.209),(.265,.025,.236),(.47,.055,.274),
       (.59,.037,.365),(.75,.018,.491),(.972,.031,.573),
       (1.142,.055,.595),(1.281,.094,.618),(1.367,.135,.627),
       (1.426,.202,.637),(1.463,.245,.643),(1.665,.274,.659),
       (1.842,.306,.666),(RUN,.322,.665)]
X=[s[0] for s in SHAPE]
def edges(x):
    j=max(1,min(len(X)-1,bisect_right(X,x)))
    a,l,h=SHAPE[j-1];b,m,n=SHAPE[j]
    t=max(0.,min(1.,(x-a)/(b-a)))
    return l+t*(m-l),h+t*(n-h)

@dataclass(frozen=True)
class Bed:
    station:str
    x:float
    y:float
    side:int
    pair:str
    pitch:float
    @property
    def first(self):return self.pair=='First'
    @property
    def length(self):return FIRST if self.first else BUSINESS
    @property
    def run(self):return FIRST if self.first else RUN
    @property
    def variant(self):
        return (int(self.station[:-1])*3+ord(self.station[-1]))%5
    def outline(self,x):return (-.400,.400) if self.first else edges(x)
    def world(self,x,y,z):return self.x+x,self.y+y*self.side,z+U
    def axis(self,x):return 0. if self.first else .103+LATERAL*x/RUN
    def spine(self):
        return [self.world(x,self.axis(x),.528 if self.first else .442) for x in (0.,self.run)]
    def floorplan(self):
        q=[0.,self.run]if self.first else X
        return [self.world(x,self.outline(x)[j],0.)[:2]for j,items in [(0,q),(1,reversed(q))]for x in items]

def plan():
    for row in (1,2):
        for letter,center,side in zip('ADGK',(-2.11,-.51,.51,2.11),(-1,1,-1,1)):
            yield Bed(f'{row}{letter}',12.538+(row-1)*2.133,center-.067*side,side,'First',2.133)
    for aft,rows in enumerate(((10,11,12,14,15,16,18,19,20),(21,22,23,24))):
        for i,row in enumerate(rows):
            for letter,side,bay in zip('ACDGHK',(-1,-1,-1,1,1,1),(2,1,0,0,1,2)):
                if bay:toe,pitch=((24.287,1.545),(41.750,1.565))[aft]
                else:toe,pitch=((23.844,1.541),(42.746,1.474))[aft]
                ref=(0.,1.243,1.925)[bay]
                yield Bed(f'{row}{letter}',toe+i*pitch,ref*side,side,'H' if bay else 'V',pitch)


def pillow(b):
    # Slightly raised resting head, with the line of sight toward the IFE.
    x=b.run-(.296 if b.first else .21)
    eye=b.world(x,b.axis(x),.817 if b.first else .699)
    target=b.world(.075 if b.first else .548,0 if b.first else .378,.916 if b.first else 1.006)
    return eye,target,18.5
