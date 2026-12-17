"""Compare fingerprint.py outputs and two checked, independent Blender builds.

Example, from the project directory after rebuild.py has finished:
    FINGERPRINT=qa/fingerprint-published.json scripts/blender output/A380.blend -P scripts/fingerprint.py
    FINGERPRINT=qa/fingerprint-rebuilt.json scripts/blender build/Replica/output/A380.blend -P scripts/fingerprint.py
    python scripts/compare_builds.py build/Replica
"""
import argparse, hashlib, json
from pathlib import Path

def read(path):
    return json.loads(path.read_bytes())

def signature(obj):
    raw=json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')

def compare(a,b,out,work,revision,baseline=None):
    baseline=baseline or out.parent
    native=read(a)
    clone=read(b)
    assert native.keys()==clone.keys()
    hashes={}
    for key in native:
        master=native[key]
        twin=clone[key]
        if master!=twin:
            if isinstance(master,dict):
                changed=[item for item in set(master)|set(twin) if master.get(item)!=twin.get(item)]
                raise ValueError(f'{key}: {len(changed)} changed records including {sorted(changed)[:6]}')
            raise ValueError(f'{key}: {master} vs {twin}')
        hashes[key]=signature(master)
    checks=out/'Checks'
    log=read(work/'build/rebuild.json')
    assert log['extensive'] and len(log['done']) in (30,35) and log['version']=='Blender '+native['version']
    assert work.resolve()!=out.parent.resolve()
    includes_sections='section-match'in log['done']
    reports={}
    for p in sorted((work/'output/Checks').glob('*.json')):
        if p.name not in {'Aircraft.json','Beds 46.json','Beds 47.json','Departure.json','Flap root.json',
                          'Rig.json','Scenes.json','Wing clearances.json','Workshop.json'} and not (
                          includes_sections and p.name in {'Section camera.json','Section edges.json'}):continue
        one,two=read(checks/p.name),read(p)
        if one!=two:raise ValueError('Different checks in '+p.name)
        reports[p.name]=signature(one)
    assert len(reports)==(11 if includes_sections else 9)
    compare_files=['build/gear-poses.npz','build/poses.npz','build/travel.json','output/Portable/Landing gear.glb',
                   'build/skies/night.hdr','build/skies/cruise.hdr','build/skies/twilight.hdr']
    extras={}
    for rel in compare_files:
        prior=out/rel[7:] if rel.startswith('output/') else baseline/rel
        if prior.exists():
            sig=digest(prior)
            if sig!=digest(work/rel):raise ValueError('Different binary data in '+rel)
            extras[rel]=sig
    if includes_sections:
        source=baseline/'build/native-cuts'
        rebuilt=work/'build/native-cuts'
        index=read(source/'index.json')
        assert index==read(rebuilt/'index.json')
        cuts={}
        for row in index['stations']:
            name=f"{row['mm']:05d}.z"
            cuts[name]=digest(source/name)
            assert cuts[name]==digest(rebuilt/name)
        assert len(cuts)==267
        extras['build/native-cuts/index.json']=digest(source/'index.json')
        extras['267 compressed section records (digest of the sorted SHA-256 map)']=signature(cuts)
    files=[out/'A380.blend',work/'output/A380.blend']
    assert not files[0].samefile(files[1])
    summary=dict(Blender=native['version'],source_snapshot=revision or None,source_stamp=log['sha256'],
        stages=len(log['done']),delivered_sha256=digest(files[0]),rebuilt_sha256=digest(files[1]),
        comparison='Semantic equality of selected records. Blender container metadata can differ.',
        fields=['Mesh names, float32 coordinates, edges, loops, polygon boundaries, material slot assignments and smooth flags',
                'UV layers and all shape key vertex arrays', 'Names and SHA-256 hashes of packed artwork',
                'Scene names, frame ranges, fps, marker frames and camera bindings',
                'Scene 01 mesh world matrices at frame 1, rounded to seven decimal places, including stage geometry'],
        equal_records=dict(native['totals'],scenes=len(native['scenes']),packed_files=len(native['images']),
                           exterior_placements_including_stage=len(native['placements']),object_count=native['objects']),
        fingerprints=hashes,matching_reports=reports,identical_auxiliary_files=extras)
    if 'seat_optics' in native:
        summary['fields'].append('Seated eye placements, marker frames, camera rotations, lenses, shift, clipping and sensor widths in scenes 29–32')
        summary['equal_records']['seat_camera_bindings']=len(native['seat_optics'])
    assert summary['rebuilt_sha256']==log['done']['departure']['sha256']['output/A380.blend']
    print('Equal records',summary['equal_records'])
    print('Matching checks',len(reports),'byte-identical intermediates and companion files',len(extras),flush=True)
    write(checks/'Source build.json',log)
    write(checks/'Reproduction.json',summary)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('work',type=Path)
    ap.add_argument('--original',type=Path,default=Path('qa/fingerprint-published.json'))
    ap.add_argument('--rebuilt',type=Path,default=Path('qa/fingerprint-rebuilt.json'))
    ap.add_argument('--output',type=Path,default=Path('output'))
    ap.add_argument('--revision',default=None)
    ap.add_argument('--baseline',type=Path,help='Project folder whose build products accompany --output')
    ns=ap.parse_args()
    compare(ns.original,ns.rebuilt,ns.output,ns.work,ns.revision,ns.baseline)
