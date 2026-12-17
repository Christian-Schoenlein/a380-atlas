"""Read back browser CAD and A3 downloads. Check units, projected positions and layers."""
from pathlib import Path
import re,sys,json,math,io,hashlib,zlib,gc
from xml.etree import ElementTree as etree
import numpy as np
import os
if sys.platform=='darwin'and Path('/opt/homebrew/lib/libcairo.2.dylib').exists():
    os.environ.setdefault('DYLD_FALLBACK_LIBRARY_PATH','/opt/homebrew/lib')
import ezdxf,cairosvg
from PIL import Image,ImageStat
from section_dxf import template

folder=Path(sys.argv[1])
lines=Path('build/native-cuts')
index=json.loads((lines/'index.json').read_text())
ref={r['mm']:r for r in index['stations']}
group=template(index['groups'])
parts=index['parts']
def table(mm):
    buf=zlib.decompress((lines/f'{mm:05d}.z').read_bytes())
    vals=np.frombuffer(buf,dtype='u1').reshape(20,-1).T
    raw=np.cumsum(np.ascontiguousarray(vals).view('<i4'),axis=0,dtype='<i4')
    assert hashlib.sha256(raw.tobytes()).hexdigest()==ref[mm]['hash']
    return raw

def check_cad(dxf,mm,expected):
    f=ezdxf.readfile(dxf)
    assert f.units==ezdxf.units.MM and f.dxfversion=='AC1024'
    assert f.header['$MEASUREMENT']==1
    audit=f.audit()
    assert not audit.errors and not audit.fixes
    assert len(f.modelspace())==len(expected)
    found=[]
    for line in f.modelspace():
        assert line.dxftype()=='LINE'
        layer=line.dxf.layer
        tags=line.get_xdata('A380_ATLAS')
        p=tags[0].value
        assert layer==group['layers'][parts[p][1]]
        assert tags[1].value==mm and tags[2].value
        u,v,z=line.dxf.start;x,y,Z=line.dxf.end
        assert z==Z==0
        found.append((p,u*100,v*100,x*100,y*100))
    assert np.abs(np.asarray(found)-expected).max()<1.e-7
    pts=expected[:,1:].reshape(-1,2)/100
    assert np.allclose(tuple(f.header['$EXTMIN'])[:2],pts.min(axis=0),atol=.000001)
    assert np.allclose(tuple(f.header['$EXTMAX'])[:2],pts.max(axis=0),atol=.000001)
    return len(set(x.dxf.layer for x in f.modelspace()))

def check_paper(file,expected):
    page=etree.parse(file).getroot()
    assert page.attrib['width']=='420mm' and page.attrib['height']=='297mm'
    div=page.find(".//*[@id='aircraft']")
    vals=list(map(float,re.findall(r'[-+]?[0-9.]+(?:e[+-]?\d+)?',div.attrib['transform'])))
    tx,ty,k,j=vals
    assert j==-k and k>0
    text=''.join(page.itertext())
    label=re.search(r'SCALE\s+([\d.]+):([\d.]+)',text)
    assert math.isclose(k,float(label[1])/float(label[2])/100)
    series=[]
    for g in div.findall('{*}g'):
        for p in g.findall('{*}path'):
            i=int(p.attrib['id'].split('-')[1])
            assert p[0].text==parts[i][0]
            assert g.attrib['id']=='group-'+group['layers'][parts[i][1]]
            v=np.fromstring(p.attrib['d'].replace('M',' ').replace('L',' '),sep=' ',dtype=np.int32).reshape(-1,4)
            series.append(np.column_stack((np.full(len(v),i),v)))
    assert np.array_equal(np.concatenate(series),expected)
    bounds=expected[:,1:].reshape(-1,2)*[k,j]+[tx,ty]
    assert (bounds.min(axis=0)>[16,33]).all()and(bounds.max(axis=0)<[404,263]).all()
    png=file.with_suffix('.png')
    cairosvg.svg2png(url=str(file),write_to=str(png),output_width=1680,output_height=1188)
    im=Image.open(png)
    assert im.size==(1680,1188)
    assert max(ImageStat.Stat(im.crop((64,136,1616,1044))).stddev)>.12
    return label[1]+':'+label[2]

examples=sorted(folder.glob('A380-*.dxf'))
assert len(examples)==6
total=0
for dxf in examples:
    mm,part=re.fullmatch(r'A380-station-(\d+)mm(?:-part-(\d+))?\.dxf',dxf.name).groups()
    mm=int(mm)
    expected=table(mm)
    if part is not None:
        assert parts[int(part)][0].startswith('71A · ')
        expected=expected[expected[:,0]==int(part)]
    layers=check_cad(dxf,mm,expected)
    ratio=check_paper(dxf.with_suffix('.svg'),expected)
    total+=len(expected)
    print(dxf.name,len(expected),'lines',layers,'layers','A3',ratio,flush=True)
    gc.collect()
print('Validated',2*len(examples),'browser files with',total,'lines per format')
