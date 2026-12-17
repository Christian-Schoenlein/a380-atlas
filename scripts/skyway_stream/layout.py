"""Group mesh levels by the views that read them, without requantizing any
geometry. For a merged pair of pages estimate saved requests minus extra
bytes in views that only need one page. Iterate disjoint mutual best pairs.
All byte estimates are discarded after packing and measuring real packets.
"""
import json
import re
import sys
from pathlib import Path
from collections import defaultdict
import numpy as np

work=Path('build/skyway/layout')
def read(name):return json.loads((work/(name+'.json')).read_text())
core=set('02-01 03-01 01-42 01-15 01-48 24-17 24-18 24-19 01-47 25-15 25-21 27-01 71A 1A 10A 37-01 45-01 44-01 48-01 50-01'.split())
def weight(key):
    first=key.startswith('first/')
    view=key.removeprefix('first/')
    if view in core:return 23 if first else 11
    if view.startswith('walk/'):return 1.65 if first else 1.3
    if re.fullmatch(r'\d\d-\d\d',view):return 1.5 if first else 1
    return .185 if first else .092

def demand():
    files=read('blocks')
    views={}; membership=defaultdict(list)
    for device in ('touch','desktop'):
        for name,ids in read(device).items():
            for n in ids:membership[n].append(len(views))
            views[device+':'+name]=weight(name)*(1.26 if device=='touch' else 1.)
    size={}; groups=defaultdict(list);missing=[]
    for f,info in files.items():
        bucket=[]
        for n,bytes in info['records'].items():
            size[n]=max(1.,info['bytes']*bytes/info['sum'])
            if n not in membership:bucket.append(n)
            else:groups[tuple(membership[n])].append(n)
        if bucket:missing.append(bucket)
    records=[]; masks=[]
    for uses,ids in groups.items():
        total=0
        for n in sorted(ids,key=size.get,reverse=True):
            if total+size[n]>870000:total=0
            if total==0:
                records.append([]); masks.append(uses)
            records[-1].append(n)
            total+=size[n]
    data=np.zeros((len(records),len(views)),dtype=np.bool_)
    for i,cols in enumerate(masks):data[i,list(cols)]=True
    weights=np.array(list(views.values()),dtype='f')
    print(len(views),'views',len(records),'cohorts',len(missing),'outside the camera list',flush=True)
    return records,data,np.array([sum(map(size.get,k)) for k in records],dtype='f'),weights,missing,size,views,files

def pack(fee,recs,data,sizes,weights):
    # An upper bound on the ideal packet size also limits first-paint work on
    # the main thread. A single level may exceed it, so it travels on its own.
    ceiling=max(935000,fee*10)
    root=np.sqrt(weights)
    rev=0
    while len(recs)>1:
        rev+=1
        mat=data*root
        count=mat@root
        overlap=mat@mat.T
        # Shared requests saved, less the bytes the two parties didn't need.
        gain=overlap*(fee+sizes[:,None]+sizes[None,:])
        gain-=sizes[:,None]*count[None,:]
        gain-=sizes[None,:]*count[:,None]
        gain[sizes[:,None]+sizes[None,:]>ceiling]=-np.inf
        np.fill_diagonal(gain,-np.inf)
        ix=np.arange(len(recs));best=np.argmax(gain,axis=1)
        keep=(best>ix)&(best[best]==ix)&(gain[ix,best]>0)
        if not keep.any():break
        i=ix[keep];j=best[keep]
        sizes[i]+=sizes[j]
        data[i]|=data[j]
        for a,b in zip(i,j):
            recs[a]+=recs[b]
            recs[b]=None
        remain=np.ones(len(recs),dtype=np.bool_);remain[j]=False
        recs=[r for r in recs if r]
        data=data[remain];sizes=sizes[remain]
        del overlap,gain,mat
    return recs

def report(plan,size,views,tag):
    keys={r:(i,sum(map(size.get,g))) for i,g in enumerate(plan) for r in g}
    assert len(keys)==len(size)==sum(map(len,plan))
    print(tag,len(plan),'blocks',flush=True)
    for device in ('touch','desktop'):
        stats=defaultdict(list);example=[]
        for name,ids in read(device).items():
            files=set(keys[i] for i in ids)
            total=sum(x[1] for x in files)/1e6
            group='first' if name.startswith('first/') else 'seat' if '/' in name or '-' not in name else 'camera'
            stats[group].append((total,len(files)))
            if name in ['first/25-15','first/01-42','first/24-17','first/24-19','first/71A','02-01','50-01','03-01','45-01','37-01','first/walk/01_w1']:
                example.append((name,str(round(total,2))+'/'+str(len(files))))
        print(' ',device,' '.join(k+' '+'%.2fMB/%.1f'%tuple(np.mean(v,axis=0)) for k,v in stats.items()))
        if device=='touch':print('  ',' '.join(k+'='+v for k,v in example))

if __name__=='__main__':
    records,data,sizes,weights,missing,size,views,files=demand()
    report([list(f['records']) for f in files.values()],size,views,'current')
    for s in sys.argv[1:] or ['61000']:
        plan=pack(int(s),[r.copy() for r in records],data.copy(),sizes.copy(),weights)+missing
        (work/('plan-'+s+'.json')).write_text(json.dumps(plan,separators=(',',':')))
        report(plan,size,views,'cost '+s)
