"""Directional captures directly above polished cabin hardware.

All positions are fixed in the aircraft, independent of gallery lenses.
The two samples through each basin see both the curved bowl and the fittings
above its rim. Reuse the cabin sampler and keep its existing tiles unchanged.
"""
import argparse,base64,json,math,struct,sys,zlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cabin_reflections import trace_atlas,raw_atlas,work,data,catalog
from cabin_gloss import N,tiles,width
from web_light import publish


def locations():
    rooms={}
    for item in catalog['items']:
        prop=item.get('props',{})
        key=prop.get('lavatory')
        if not key or key in rooms or prop['component'] not in ('Vanity','Rose vanity'):continue
        # src/lavatories.py counter() is in the local frame of each vanity.
        first=prop['component']=='Rose vanity'
        xy=(0.,-.231,.884) if first else (.063,-.203,.862)
        x,y,z=xy
        a=np.array(item['matrix']).reshape(4,4)
        rooms[key]=(np.array([[x,y,z-.025,1.],[x,y-.048,z+.241,1.]])@a)[:,:3]
    assert len(rooms)==17
    # The pilot uses the standard unit with a baked-in transform.
    rooms['pilot']=np.array([[4.697,-.87,6.757],[4.745,-.87,7.023]])
    rooms['crew']=np.array([[16.759,-.413,4.027],[16.648,.134,4.238]])
    return list(rooms),np.concatenate(list(rooms.values())).astype('<f4')


def measure(part,shots,tag,spp,depth):
    rooms,points=locations()
    geo=work/(part+'.geo')
    assert geo.is_file()
    trace_atlas(tag,shots,points,N,spp,depth,geo,False)
    print(tag,'positions',len(points),'rooms',rooms,flush=True)


def pack(name,key,folder,registry):
    from cabin_gloss import atlas
    from tempfile import TemporaryDirectory
    rooms,points=locations()
    cfg,coords,ray=raw_atlas(name)
    assert np.array_equal(points,coords)
    assert np.min(np.median(ray[...,4],axis=(1,2)))>.049
    # Use the same octahedral GGX filter as the rest of the cabin. The
    # short appendix needs only its positions and depths; it borrows the
    # existing cabin's spatial lookup cells.
    with TemporaryDirectory() as td:
        tmp=Path(td)
        atlas(name,key,quality=98,folder=tmp,registry=tmp/'meta.json')
        source=json.loads((tmp/'meta.json').read_text())[key]
        raw=base64.b64decode((tmp/('cabin-reflect-'+key+'.js')).read_bytes().split(b'"')[3])
        size=struct.unpack_from('<I',raw)[0]
        field=zlib.decompress(raw[4:4+size])
        body=raw[4+size:]
        n=len(points)
        assert len(field)==4*(n+math.prod(source['shape']))+58*58*n
        patch=zlib.compress(field[:4*n]+field[-58*58*n:],8)
        out=struct.pack('<I',len(patch))+patch+body
    folder.mkdir(exist_ok=True,parents=True)
    spec=publish(folder,'cabin-fittings-'+key,out)
    spec.update(n=n,rooms=rooms,w=width,h=source['h'],tiles=tiles)
    index=data/registry
    info=json.loads(index.read_bytes()) if index.exists() else {}
    info[key]=spec
    index.write_text(json.dumps(info,indent=2))
    print(key,n,'additional reflection points',spec['bytes'],'bytes',flush=True)

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--tag',default='polished')
    args.add_argument('--part',default='cabin',choices=['cabin','boarding','beds'])
    args.add_argument('--shots',default='01')
    args.add_argument('--samples',type=int,default=512)
    args.add_argument('--depth',type=int,default=6)
    args.add_argument('--pack',action='store_true')
    args.add_argument('--folder',type=Path,default=Path('build/fittings/Atlas'))
    args.add_argument('--registry',default='fittings.json')
    opt=args.parse_args()
    states=opt.shots.split(',')
    if opt.pack:
        for shot in states:
            key='bed'+shot if opt.part=='beds' and shot in ('24','25') else shot
            pack(opt.tag+'-'+shot,key,opt.folder,opt.registry)
    else:
        measure(opt.part,states,opt.tag,opt.samples,opt.depth)
