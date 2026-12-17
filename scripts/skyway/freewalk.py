"""Trace a union of 360° sightlines throughout the walkable cabin.

Keep high-resolution seat meshes, covering materials and the recessed
screen very close together. A position cell only masks *hidden* index
ranges. All visible points are drawn with the master geometry and light.
This is optional data. An unrecognised camera or mesh draws in full.
"""
from pathlib import Path
import argparse
import base64
import hashlib
import json
import struct
import subprocess as sp
import zlib
import numpy as np

work=Path('build/skyway/tmp/freewalk')
source=Path(__file__).parent
rows,cols=8,53
cell_w,cell_h=1.,.90
shift=5
batch=1<<shift

def build_geometry():
    from source import geometry,stages,items,meshes
    manifest=[]
    start=0
    # The furniture can occlude. Window wells, skins and flight surfaces
    # are targets only. They must never hide a view through the glass.
    for exterior in (False,True):
        total=0
        base=start
        with (work/'positions').open('wb') as v, (work/'indices').open('wb') as t:
            for i in stages['01']['items']:
                item=items[i]
                name=item['name']
                mesh=meshes[item['mesh']]
                group=mesh['g']
                if exterior:
                    if group not in (0,1,2,3,4,5):continue
                    collection=item['path'][-1]
                    if group==2 and any(s in collection for s in ('structure','mechanisms','tank fittings')):continue
                    if group==0 and collection.endswith('Flush fasteners'):continue
                    if group==0 and collection.endswith('Outer shell') and not any(s in name for s in ('Cut skin','Polished rims')):continue
                    detail=[False,True] if 'hf' in mesh and 'lf' in mesh else ['hf' in mesh]
                else:
                    if not (9<=group<=18) or name.startswith('Locator •'):continue
                    # A movable leaf must never block a sightline.
                    if group==15 and ('Vacuum unit' in name or 'Vanity' in name or name.endswith(' • Door')):continue
                    assert 'hf' in mesh or mesh.get('same')
                    detail=['hf' in mesh]
                for high in detail:
                    for j,(p,_,_,_,ix,alpha,_,_) in enumerate(geometry(i,high)):
                        if alpha:continue
                        tag=i*128+int(high)*64+j
                        assert j<64 and tag<1<<24 and start%batch==0
                        ix=ix.astype('<u4')+total
                        assert np.max(ix)<total+len(p)
                        n=len(ix)
                        pad=-n%batch
                        manifest.append((tag,start//batch,(n+pad)//batch,n))
                        p.astype('<f4').tofile(v)
                        ix.tofile(t)
                        if pad:t.write(bytes(12*pad))
                        start+=n+pad
                        total+=len(p)
        with (work/'cabin.geo').open('ab' if exterior else 'wb') as o:
            o.write(struct.pack('<III',total,start-base,shift))
            for table in ('positions','indices'):
                file=work/table
                o.write(file.read_bytes())
                file.unlink()
        print('outside' if exterior else 'inside',total,'vertices',start-base,'triangles',flush=True)
    (work/'tags.json').write_text(json.dumps(manifest))

def choose_cells():
    packed=Path('build/skyway/compact/Atlas/stream/catalogue.bin')
    walk=json.loads(zlib.decompress(packed.read_bytes()))['data']['walk']
    spacing=walk['step']
    offset=walk['origin']
    cells=[]
    for deck in range(2):
        grid=np.frombuffer(zlib.decompress(base64.b64decode(walk['decks'][deck]['clearance'])),'u1')
        grid=grid.reshape(walk['height'],walk['width'])
        for j in range(rows):
            for i in range(cols):
                x,y=offset[0]+cell_w*i,offset[1]+cell_h*j
                x0,x1=round(i*cell_w/spacing),round((i+1)*cell_w/spacing)
                y0,y1=round(j*cell_h/spacing),round((j+1)*cell_h/spacing)
                if not grid[y0:y1,x0:x1].any():continue
                # The padded volume includes the perimeter, eye-height
                # tolerances and both sides of a cell-to-cell transition.
                cell=[x-.31,y-.24,walk['eyes'][deck]-.068,0,cell_w+.62,cell_h+.48,.136,0]
                cells.append(((deck*rows+j)*cols+i,cell))
    return cells

def trace(args):
    tool=work/'visibility'
    program=work/'freewalk.spv'
    sp.run(['g++','-std=c++20','-O3','-Wall','-Wextra','-Wno-missing-field-initializers',
            '-Ibuild/local/usr/include',source/'freewalk.cpp','-l:libvulkan.so.1','-o',tool],check=True)
    sp.run(['glslangValidator','-V','--target-env','vulkan1.2','-o',program,source/'freewalk.comp'],check=True)
    if not (work/'cabin.geo').exists() or args.geometry:build_geometry()
    samples=choose_cells()
    if args.test:
        samples=[row for row in samples if row[0] in {
            4*cols+17,5*cols+7,5*cols+17,5*cols+37,5*cols+38,5*cols+45,
            2*cols+35,2*cols+36,(rows+5)*cols+26,(rows+5)*cols+27}]
    print(len(samples),'visibility cells',flush=True)
    with (work/'cells').open('wb') as f:
        f.write(struct.pack('<I',len(samples)))
        np.array([s for _,s in samples],'<f4').tofile(f)
    (work/'cells.json').write_text(json.dumps([i for i,_ in samples]))
    sp.run([tool,work/'cabin.geo',work/'cells',program,work/'visible.bits',
            str(args.side),str(args.passes),str(args.duty)],check=True)

def pack(out):
    from source import items
    manifest=np.array(json.loads((work/'tags.json').read_text()),dtype=np.uint32)
    cells=json.loads((work/'cells.json').read_text())
    n=int(manifest[-1,1]+manifest[-1,2])
    visible=np.fromfile(work/'visible.bits','<u4').reshape(len(cells),(n+31)//32)
    all_tags=manifest[:,0]
    assert len(set(all_tags))==len(all_tags)
    # A shared panel can span the whole floor or several cabins. A single
    # cell should never open a hole in a structural surface. These meshes
    # still cast rays but their actual draws are left intact.
    fixed=('Carved floor plates','Carved underside','Ceiling & curved outboard',
           'Gathered cabin dividers')
    enabled=np.asarray([not any(s in items[int(k)//128]['name'] for s in fixed) for k in all_tags])
    tags=all_tags[enabled]
    indices=np.zeros(rows*cols*2+1,'<u4')
    entries=[]
    offset=8+len(indices)+len(tags)
    width=(manifest[:,2]+31)//32
    assert width.max()<255
    # Rebase bit addresses once, off-line. A tag denotes one physical
    # instance of one primitive (including its original level of detail).
    size=int(width.sum())
    src=np.arange(n,dtype=np.int32)
    left=np.cumsum(width,dtype=np.int64)-width
    mapping=src+np.repeat(left*32-manifest[:,1],manifest[:,2])
    output=np.zeros(size*32,np.uint8)
    for cell,row in zip(cells,visible):
        output[mapping]=np.unpackbits(row.view(np.uint8),bitorder='little')[:n]
        packed=np.packbits(output,bitorder='little').view('<u4')
        used=np.nonzero(np.bitwise_or.reduceat(packed,left)*enabled)[0]
        indices[cell]=offset
        for k in used:
            tag=int(all_tags[k]);w=int(width[k]);start=int(left[k])
            entries.extend([tag+(w<<24),*packed[start:start+w]])
            offset+=1+w
        indices[cell+1]=offset
    # Empty cells must have zero-length spans, including the last row.
    indices=np.maximum.accumulate(indices)
    indices[indices==0]=8+len(indices)+len(tags)
    data=np.concatenate([np.array([0xa3805a03,batch,cols,rows,1000,900,len(tags),offset],'<u4'),
                         indices,tags,np.asarray(entries,'<u4')])
    assert len(data)==offset==indices[-1]
    raw=data.tobytes()
    product=struct.pack('<I',len(raw))+zlib.compress(raw,9)
    out.write_bytes(product)
    print(len(cells),'cells',len(raw),'raw bytes',len(product),'compressed',hashlib.sha256(product).hexdigest())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test',action='store_true')
    parser.add_argument('--geometry',action='store_true')
    parser.add_argument('--pack',action='store_true')
    parser.add_argument('--side',type=int,default=1152)
    parser.add_argument('--passes',type=int,default=12)
    parser.add_argument('--duty',type=float,default=.46)
    args=parser.parse_args()
    work.mkdir(parents=True,exist_ok=True)
    if not args.pack:trace(args)
    pack(work/('sample.bin' if args.test else 'freewalk.bin'))
