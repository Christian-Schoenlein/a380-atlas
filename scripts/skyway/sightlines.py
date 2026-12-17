"""Pack conservative cluster masks for fixed interior cameras.

Each 360° pass records real triangle IDs on the desktop and phone mesh
levels. Keep their union, including neighboring clusters along the index
stream. Transparent sheets, cutouts, unknown meshes and animation are
never masked. The packaged model also keeps all original index buffers.
"""
from pathlib import Path
import zlib, struct, json, os, array, sys, argparse
from collections import defaultdict


def combine(captures, dest, rooms, guard=2, overlap=()):
    assert sys.byteorder=='little'
    base=json.loads(zlib.decompress(rooms.read_bytes()))
    merged={}
    batch=None
    for src in captures:
        data=json.loads(zlib.decompress(src.read_bytes()))
        if batch is None:batch=data['batch']
        assert batch==data['batch']
        for camera,row in data['bins'].items():
            eye=(*row['eye'],row['near'])
            origin,groups,keep=merged.setdefault(camera,(eye,{},set()))
            assert origin==eye,(camera,origin,eye)
            seen=set()
            for code,n,hits in row['groups']:
                assert code<2**24 and 0<n and code not in seen
                seen.add(code)
                size,mask=groups.setdefault(code,(n,set()))
                assert size==n
                mask.update(hits)
    for src in overlap:
        for record in src.read_text().splitlines():
            r=json.loads(record)
            k=r['key'].split('/')[-1]
            merged[k][2].update(r['keep'])
    dest.mkdir(parents=True,exist_ok=True)
    total=available=used=added=0
    additions=[]
    for camera,(origin,groups,keep) in sorted(merged.items()):
        masks=array.array('I')
        scene,number=map(int,camera.split('-'))
        masks.extend([0xa3805a02,scene*100+number,batch])
        masks.frombytes(struct.pack('<ffff',*origin))
        visible=set()
        for code,(n,hits) in sorted(groups.items()):
            available+=n
            if hits or code//128 in keep:visible.add(code//128)
            if code//128 in keep:
                used+=n
                continue
            if not hits:
                masks.append(code)
                continue
            if guard:
                hits={k for i in hits for k in range(max(0,i-guard),min(n,i+guard+1))}
            used+=len(hits)
            if len(hits)*12>=n*11:continue
            count=(n+31)//32
            assert 0<count<256,(code,n)
            masks.append(code+(count<<24))
            words=[0]*count
            for j in hits:words[j>>5]|=1<<(j&31)
            masks.extend(words)
        payload=struct.pack('<I',4*len(masks))+zlib.compress(masks.tobytes(),9)
        assert zlib.decompress(payload[4:])==masks.tobytes()
        (dest/(camera+'.bin')).write_bytes(payload)
        total+=len(payload)
        missing=visible-set(base['visible'][camera])
        additions.append(dict(key='model/'+camera,additions=sorted(missing)))
        added+=len(missing)
    (captures[0].parent/'reserve.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in additions))
    print(len(merged),'cameras,',used,'of',available,'clusters visible,',total,'bytes,',added,'reserves')


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('captures',nargs='+',type=Path)
    args.add_argument('--dest',type=Path,default=Path('build/skyway/dawn/eyes'))
    args.add_argument('--rooms',type=Path,default=Path('build/skyway/dawn/rooms.bin'))
    args.add_argument('--guard',type=int,default=2)
    args.add_argument('--overlap',type=Path,action='append',default=[])
    opt=args.parse_args()
    combine(opt.captures,opt.dest,opt.rooms,opt.guard,opt.overlap)
