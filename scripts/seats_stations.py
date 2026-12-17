"""Cross-check the measured seat envelopes against this airframe's window and door stations.
Run .venv/bin/python scripts/seats_stations.py after seats_test.py with SEAT_BOUNDS=1.
"""
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from outlines import MD, UD, windows, door

qa=root/'qa'
text=(qa/'seat_layout.txt').read_text().split('Z bounds\n')[-1]
records={}
for line in text.splitlines():
    seat,x,y,z,yaw,xx,yy,zz=line.split()
    records[seat]=(float(x),float(y),float(z),*[float(t) for t in xx.split('..')])
assert len(records)==509
out=['Measured outer banks against src/outlines.py. Units in metres along X.',
     'The X clearance shown here is a conservative longitudinal envelope, excluding the centre block.',
     'Window offset = window station minus nominal seat origin. Negative means ahead of the passenger.']
for deck,floor,exits in [('M',5.15,MD),('U',7.9,UD)]:
    side={key:data for key,data in records.items() if key[-1] in 'ABCHJK' and data[2]==floor}
    win=windows(deck)
    out.append('Main' if deck=='M' else 'Upper')
    for n in range(len(exits)):
        x,_,w,_=door(deck,n)
        a,b=x-w*.5,x+w*.5
        fore=[(v[4],k) for k,v in side.items() if v[0]<x]
        aft=[(v[3],k) for k,v in side.items() if v[0]>x]
        previous=following='open'
        if fore:
            edge,id=max(fore)
            previous=f'{id}   +{a-edge:.4f}'
            assert edge<=a
        if aft:
            edge,id=min(aft)
            following=f'{id}   +{edge-b:.4f}'
            assert edge>=b
        out.append(f'{deck}{n+1}: door X {a:.4f}..{b:.4f}   forward clearance {previous}, aft clearance {following}')
    out.append('seat    origin   nearest window   offset')
    for id,(x,y,z,lo,hi) in sorted(side.items(),key=lambda it:it[1][0]):
        if id[-1]!='A':continue
        station=min(win,key=lambda q:abs(x-q))
        out.append(f'{id:4}   {x:7.3f}     {station:8.4f}    {station-x:+.4f}')
    out.append('')
(qa/'seats'/'clearances.txt').write_text('\n'.join(out))
