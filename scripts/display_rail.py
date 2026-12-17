"""Design a continuous framing rail from the actual projected aircraft contours."""
from scale_data import *
from separation import factor,progression
from scipy.ndimage import gaussian_filter1d

spec=json.loads(Path('build/separation.json').read_text())
cam=spec['scenes']['45']['cameras'][0]
view=np.linalg.inv(np.asarray(cam['world']).reshape(4,4).T)
groups=spec['groups']
low_full=np.full((len(groups),2),np.inf)
high_full=-low_full
size=0
for (key,name,tree,l,i,T),k in zip(objects('42'),spec['membership'],strict=True):
    assert key==groups[k]['code'],(key,name,groups[k])
    f=files[l]
    m=(view@T)[:2]
    for prim in f.meshes[i]['primitives']:
        p=f.get(prim['attributes']['POSITION'])
        size+=len(p)
        projected=p@m[:,:3].T+m[:,3]
        low_full[k]=np.minimum(low_full[k],projected.min(0))
        high_full[k]=np.maximum(high_full[k],projected.max(0))
result=[]
bounds=[]
for i in range(1,386):
    disp=np.array([np.array(g['delta'])*factor(g,progression(i)) for g in groups])@view[:2,:3].T
    lo=(low_full+disp).min(0)
    hi=(high_full+disp).max(0)
    w=max((hi-lo)/[1.,.575])/.875
    result.append([w,*(.5*(lo+hi))])
    bounds.append([lo,hi])
rail=gaussian_filter1d(result,7.,axis=0,mode='wrap')
bounds=np.array(bounds);margin=abs(bounds-rail[:,None,1:])/rail[:,:1,None]/[1.,.575]
print('Tracked',size,'vertex samples per frame, width',rail[:,0].min(),rail[:,0].max(),'edge margin',.5-margin.max())
assert margin.max()<.47
assert np.max(abs(rail[16:176]-rail[::-1][16:176]))<1e-4
Path('build/display-rail.json').write_text(json.dumps({str(i+1):[w,x/w,y/w] for i,(w,x,y) in enumerate(rail)}))
