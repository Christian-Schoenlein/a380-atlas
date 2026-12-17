"""Verify the optical centre and sample footprint from every service panel."""
from pathlib import Path
import numpy as np,math,json,collections,sys
from sight import *
sys.path.insert(0,str(root/'src'))
from illumination import lamps,accents
seats={o['props']['seat_id']:(matrix(o),o['props']['travel_class']) for i in ids if (o:=objects[i]).get('props',{}).get('seat_id')}
fixtures={o['name']:matrix(o) for i in ids if ' • Services ' in (o:=objects[i])['name']}
def probes(lights):
    for k,(a,b,_) in lights.items():
        yield a,b
        r=.123 if ' • ' not in k else .022
        for t in np.arange(12)*np.pi/6:
            yield a,b+np.array((r*.68*np.cos(t),r*np.sin(t),0))
if __name__=='__main__':
    lights=lamps(seats,fixtures)|accents(seats)
    rays=np.array(list(probes(lights)))
    dist,obstacle=cast(rays)
    print('Reading, wall, rose spots',509,8,8,flush=True)
    stats=[]
    for j,key in enumerate(lights):
        a,b,source=lights[key]
        start=j*13
        blocks=obstacle[start:start+13];count=int((blocks!=-1).sum())
        stats.append((key,count,blocks[0]!=-1))
        if count and (blocks[0]!=-1 or count>2):
            kind=next(objects[k]['name'] for k in blocks if k!=-1)
            print(key,source,count,'obstruction',kind,'at',round(float(dist[start]),5),'from',np.round(a,3),'to',np.round(b,3))
    print('Clear central rays',sum(not b for _,_,b in stats),'of',len(stats))
    print('Footprints',sorted(collections.Counter(n for _,n,_ in stats).items()))
    print('Clipped areas:',','.join(f'{k}({n})' for k,n,b in stats if n)[:730])
    assert not any(b for _,_,b in stats)
