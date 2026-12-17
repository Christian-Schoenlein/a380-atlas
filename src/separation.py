"""Display translations for the complete aircraft. The offsets make space for
inspection and do not describe the order or mechanics of factory assembly.
"""
import json,re
from pathlib import Path
from collections import Counter

FAMILIES=('Pressure shell','Cabin structure','Passenger decks','Lower deck',
          'Wings','Powerplants','Tail','Landing gear')
CTL='A380   |   Assembly'
LENGTH=384
# A full pass starts separated, closes to the parked geometry and opens again.
def progression(frame):
    return min(1.,max(0.,(abs(frame-193)-17)/159))
def eased(x):
    return x*x*(3-2*x)
def factor(group,p):
    return eased(max(0.,min(1.,(p-group['start'])/(group['end']-group['start']))))
def define():
    groups={}
    def add(code,title,family,xyz,start=.0,end=1.):
        assert code not in groups
        groups[code]=dict(code=code,title=title,family=family,delta=xyz,start=start,end=end)
    # The two sides of the hull remain intact so the apertures, frames,
    # fasteners and markings can be read in relation to one another.
    for side,sign,prefix in [('L',-1,'Port'),('R',1,'Starboard')]:
        def half(code,title,family,x,y,z,*args):
            add(code+side,prefix+' '+title,family,(x,sign*y,z),*args)
        half('skin','outer shell',0,-8,31,sign*7.1,0,.81)
        half('trim','liners and door surrounds',0,-6,20,sign*4.2,.12,.87)
        half('body','frames and stringers',1,-4,12,sign*2.7,.28,.96)
        half('keel','belly panels',3,-5,8,-19.2,.15,.93)
        half('wing','wing and flight controls',4,-1.7,37,19.5,.04,.90)
        half('cap','top wing cover and stencils',4,-1.7,37,24.7,.04,.91)
        half('tail','tailplane and elevators',6,32,10,1.1,.12,.90)
        half('wt','wing gear',7,-12,16,-25.,.02,.92)
        half('bt','body gear',7,-8,5.1,-28.,.12,.98)
        half('wb','wing wheel well',7,-12,16,-20.,.04,.98)
        half('bb','body wheel well',7,-8,5.1,-23.,.15,1.)
    add('rad','Nose and weather antenna',1,(-15,0,-1),.16,.85)
    add('av','Avionics and nose wheel bay',1,(-10,0,-2.5),.18,.92)
    add('flight','Flight deck',2,(-11,0,4.8),.19,.9)
    add('pilot','Flight crew cabins',2,(-9,0,6.1),.20,.91)
    add('stairs','Forward staircase',2,(-9.45,0,10.2),.34,.9)
    add('spiral','Aft staircase',2,(1,0,6.),.29,.95)
    add('aerial','Antennas and exterior lights',0,(0,0,26.),0,.78)
    add('main','Main deck',2,(-4,0,3.),.37,.96)
    add('upper','Upper deck',2,(-4,0,10.5),.24,.94)
    add('Mroof','Main cabin ceiling and lockers',2,(-4,0,6.6),.30,.93)
    add('Uroof','Upper cabin ceiling and lockers',2,(-4,0,13.8),.12,.88)
    add('Mduct','Main deck looms and air supply',1,(-4,0,8.),.31,.94)
    add('Uduct','Upper deck looms and air supply',1,(-4,0,15.6),.10,.88)
    add('hold','Lower deck and freight',3,(-4,0,-2.7),.30,.99)
    add('crew','Cabin crew rest',3,(-4,-6,-3.9),.3,.96)
    add('water','Water and waste tanks',3,(-3,5,-7.3),.3,.92)
    add('box','Centre wing box',4,(-4.3,0,.4),.26,1.)
    add('cool','Cooling and air conditioning',4,(-7,1,-9.6),.18,.99)
    add('nose','Nose gear',7,(-10,0,-13.),.06,.87)
    add('fin','Fin and double rudder',6,(27,0,9.4),.1,.85)
    add('bulk','Pressure bulkhead',1,(3,0,0),.26,.94)
    add('power','Stabiliser drives and auxiliary power',6,(6,0,-1.),.20,.95)
    add('exh','Tailpipe and position light',6,(13,0,-1.),.05,.87)
    for k in range(1,5):
        e=1 if k>2 else -1
        add('pylon'+str(k),f'Pylon {k}',5,(-3.8,37*e,15.8),.02,.86)
        add('engine'+str(k),f'Engine {k}',5,(-7.3,43.5*e,11.1),.01,.92)
    add('CCroof','Crew rest ceiling',3,(-4,-6,-2.05),.19,.95)
    add('LDroof','Freight hold ceilings',3,(-4,0,-.8),.16,.93)
    add('LDpanels','Port freight liners',3,(-4,-3.65,-4.8),.17,.92)
    for k in range(1,5):
        e=1 if k>2 else -1
        add('cowl'+str(k),f'Nacelle {k}',5,(-13.7,43.5*e,5.3),.015,.87)
    return groups

def classify(item):
    path=item['path'];name=item['name']
    group=path[0].strip()
    sub=path[1] if len(path)>1 else ''
    side='L' if sub.startswith('Port') or '–L' in sub else 'R'
    if group.startswith('01 '):return 'skin'+side
    if group.startswith('02 '):return 'trim'+side
    if group.startswith('03 '):
        top='fixed wing upper cover' in name or ('Finish & stencils' in path[2] and not name.startswith('Underwing'))
        return ('cap' if top else 'wing')+side
    if group.startswith('04 '):return 'keel'+side
    if group.startswith('05 ') or group=='Tailplane structure':
        if sub.startswith(('Fin','Vertical')):return 'fin'
        if sub.startswith('Tailcone'):return 'exh'
        return 'tail'+side
    if group.startswith('06 '):return 'aerial'
    if group=='Landing gear':
        if sub.startswith('NLG'):return 'nose'
        if sub.startswith('WLG'):return 'wt'+side
        if sub.startswith('BLG'):return 'bt'+side
        return 'wing'+('L' if name.startswith('Port') else 'R')
    if group=='Main gear bays':return ('wb' if sub.startswith('WLG') else 'bb')+side
    if group=='Flight deck':return 'flight'
    if group=='Flight crew accommodation':return 'pilot'
    if group.startswith('Seats'):return 'main' if 'Main' in group else 'upper'
    if group.startswith(('Main •','Upper •')):
        if 'Headliners' in group:return group[0]+'roof'
        return 'main' if group.startswith('Main') else 'upper'
    if group.startswith('Stairs'):
        if sub.startswith('Forward'):return 'stairs'
        if sub.startswith('Rear'):return 'spiral'
        return 'main'
    if group.startswith(('Service •','Cabin •')):return 'main' if 'Main' in sub else 'upper'
    if group.startswith('09 '):
        if 'Roof •' in path[-1]:return 'CCroof' if sub.startswith('CCRC') else 'LDroof'
        if 'port impact panels' in name:return 'LDpanels'
        return 'crew' if sub.startswith('CCRC') else 'hold'
    if group.startswith('Forward electronics'):return 'rad' if sub.startswith(('EQ 01','EQ 02')) else 'av'
    if group.startswith('Section 19'):return 'power'
    if group.startswith('11 '):
        if sub.startswith('Floor'):return 'upper' if name.startswith('Upper') else 'main'
        if sub.startswith('Pressure'):return 'bulk'
        if sub.startswith('Water'):return 'water'
        if sub.startswith('Flight'):return 'flight'
        return 'body'+side
    if group.startswith('Centre wing'):return 'box' if sub.startswith('Section') else 'cool'
    if group.startswith('Cabin ventilation'):return sub[0]+'duct'
    if group.startswith('Engine'):
        j=re.search(r'E([1234])',sub).group(1)
        if 'Wing junction' in name or 'Fasteners, hinges and joints' in name:return 'pylon'+j
        if group=='Engines' and name.startswith('E'):return 'cowl'+j
        return 'engine'+j
    raise KeyError(item)

def parts():
    # The catalogue is indexed in the order of the installed engine exhibit.
    cat=json.loads(Path('build/catalogue.json').read_text())['items']
    book=json.loads(Path('build/anatomy.json').read_text())
    out=[]
    for i in book['scenes']['42']['items']:
        n=book['items'][i]
        out.append(cat[n['base']] if 'base' in n else n)
    return out

def assignments(records):
    groups=define()
    names=list(groups)
    index=[names.index(classify(o)) for o in records]
    assert len(records)==len(index)==4250
    count=Counter(index)
    assert len(count)==len(names),[k for j,k in enumerate(names) if not count[j]]
    for j,k in enumerate(names):groups[k]['size']=count[j]
    return list(groups.values()),index
