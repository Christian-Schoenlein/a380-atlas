"""Verify every distinct optical stop against independent Blender edge samples."""
from pathlib import Path
import zlib,os,json,hashlib,math
import numpy as np
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parents[1]
os.chdir(root)
folder=Path(os.environ.get('LINES_FOLDER','build/native-cuts'))
data=json.loads((folder/'index.json').read_text())
native=np.load(Path(os.environ.get('STATION_EDGES',folder/'native.npz')))
hits=native['rays']
hits=hits[np.argsort(hits[:,0],kind='stable')]
def endpoints(meta):
    blob=(folder/f'{meta["mm"]:05d}.z').read_bytes()
    delta=np.frombuffer(zlib.decompress(blob),dtype='u1').reshape(20,-1).T
    raw=np.cumsum(np.ascontiguousarray(delta).view('<i4'),axis=0,dtype='<i4')
    assert raw.shape==(meta['segments'],5)
    assert hashlib.sha256(raw.tobytes()).hexdigest()==meta['hash']
    points=np.column_stack((np.repeat(raw[:,0],2)*200.,raw[:,1:].reshape(-1,2)/data['units_per_m']))
    return points
errors=[];worst=[];missing=[];nrays=[]
for j,row in enumerate(data['stations']):
    cloud=endpoints(row)
    query=hits[slice(*np.searchsorted(hits[:,0],[j,j+1]))]
    assert len(query)
    q=query[:,1:4].copy()
    q[:,0]*=200.
    # Place different source meshes further apart than the aircraft span.
    # Thus near-identical surfaces from a neighbouring mesh cannot pass.
    err,match=cKDTree(cloud).query(q,k=1)
    groups=err>=100
    a=np.where(groups)[0]
    for k in a:missing.append((row['mm'],data['parts'][int(query[k,1])][0],list(q[k,1:])))
    keep=~groups
    k=np.argmax(np.where(keep,err,-100.))
    worst.append((float(err[k]),row['mm'],data['parts'][int(query[k,1])][0],q[k,1:].tolist(),cloud[match[k],1:].tolist(),float(query[k,-1])))
    errors.extend(err[keep].tolist())
    nrays.append(len(err))
d=np.array(errors)*1000
print('Stations',len(nrays),'edge intersections',len(hits),'unmatched source',len(missing),'sample',missing[:2])
print('Coordinate differences, mm',np.percentile(d,[0,50,95,99,99.9,100]),'above 0.1 mm',int((d>.1).sum()),'above 1 mm',int((d>1).sum()))
print('Largest differences',sorted(worst,reverse=True)[:3],flush=True)
stats=dict(native_edges=int(native['edges']),native_vertex_records=int(native['vertices']),planes=len(nrays),
          sampled_intersections=len(hits),unmatched_sources=len(missing),vectors=data['segments'],objects=data['visible'],
          source_triangles=data['triangles'],minimum_crossings=min(nrays),maximum_crossings=max(nrays),
          rounding_step_mm=1000/data['units_per_m'],grazing_endpoint_exclusion_mm=.008,median_error_mm=float(np.median(d)),
          p99_error_mm=float(np.percentile(d,99.)),peak_error_mm=float(d.max()),worst=sorted(worst,reverse=True)[:5])
assert not missing and d.max()<=math.sqrt(2)*500/data['units_per_m']+.00001,stats
if os.environ.get('EDGES_REPORT'):
    Path(os.environ['EDGES_REPORT']).write_text(json.dumps(stats,indent=2,ensure_ascii=False)+'\n')
