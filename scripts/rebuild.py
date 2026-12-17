"""Recreate the self-contained Blender model from the distributed sources.

    python scripts/rebuild.py --work build/Replica
    python scripts/rebuild.py --work build/Replica --resume

The source tree stays unchanged. All intermediate data, companions, the checked
model and detailed logs are inside the named working directory. Reuse an
interrupted build only while its sources and Blender version stay the same.
"""
from pathlib import Path
import argparse, os, sys, json, shutil, hashlib, subprocess, time

root=Path(__file__).resolve().parents[1]
def inputs():
    yield from (root/name for name in ('SOURCES.md','requirements.txt','package.py','build.py'))
    for folder in ('src','assets','scripts','inspector'):
        for p in sorted((root/folder).rglob('*')):
            if p.is_file() and p.name!='.DS_Store' and '__pycache__' not in p.parts:yield p

def jobs(extensive=True):
    # id, command-line arguments, environment changes, expected artifacts.
    py=[sys.executable,'-u']
    def script(k):return py+['scripts/'+k+'.py']
    def b(k,src=None):
        opts=['scripts/blender']
        if src:opts.append(src)
        return opts+['-P','scripts/'+k+'.py']
    seed=['output/A380-841.blend','output/A380-841.glb','build/catalogue.json',
          'output/Seat views.blend','output/Seat views.json','output/A380-841.json','build/cuts.glb']
    yield 'airframe',script('assemble')+['source','--publish','--portable'],{},seed
    for name in ('cruise','twilight','night'):
        yield 'sky-'+name,script('flight_sky'),{'LIGHT':name,'THREADS':'4','PASSES':'6' if name=='night' else '4'},[f'build/skies/{name}.hdr']
    # Each invocation uses a fresh process. Flight data needs the original
    # location of the saved companion. Motion sampling changes driver mute bits.
    flight='output/In flight.blend'
    night='output/Night flight.blend'
    controls='output/Aircraft controls.blend'
    rotor='output/Trent 970.blend'
    specs=[
        ('flight',None,[flight]),
        ('flight_data',flight,['build/flight.json','output/In flight.json','build/flight.glb']),
        ('night',None,[night]),
        ('night_data',night,['build/night.json','build/night.glb']),
        ('gear_study',None,['output/Landing gear.blend']),
        ('travel_data','output/Landing gear.blend',['build/gear-poses.npz','build/travel.json',
                                                  'build/travel.glb','output/Portable/Landing gear.glb']),
        ('controls',None,[controls]),
        ('motion_data',controls,['build/motion.json','build/rig.glb']),
        ('motion_truth',controls,['build/poses.npz']),
        ('rotor',None,[rotor]),
        ('rotor_data',rotor,['build/rotor.json','build/rotor.glb','output/Portable/Trent 970.glb'])]
    for name,src,out in specs:yield name,b(name,src),{},out
    yield 'walk_map',script('walk_map'),{},['build/walk.json','build/passages/margins.npy']
    yield 'walk_path',script('walk_path'),{},['build/walk_path.json']
    yield 'walk_camera',b('walk_camera'),{},['output/Cabin walk.blend']
    yield 'localize',b('localize'),{},['build/local.blend','build/atlas-aliases.json']
    yield 'bind',b('bind','build/local.blend'),{},['build/atlas.blend']
    yield 'sections',b('section_data','build/atlas.blend'),{},['build/anatomy.json','build/anatomy.glb']
    yield 'explode',b('mount','build/atlas.blend'),{'ASSEMBLY_FILE':'build/spread.blend'},['build/spread.blend','build/separation.json']
    yield 'beds',b('dress','build/spread.blend'),{'SLEEP_FILE':'build/sleep.blend'},['build/sleep.blend']
    final='output/A380.blend'
    yield 'workshop',b('shop_install','build/sleep.blend'),{'WORKSHOP_FILE':'build/workshop.blend'},['build/workshop.blend']
    yield 'rig',b('install_rig','build/workshop.blend'),{'RIGGED_FILE':'build/rigged.blend'},['build/rigged.blend']
    yield 'departure',b('takeoff','build/rigged.blend'),{'DEPARTURE_FILE':final},[final]
    reports=['Scenes','Aircraft','Rig','Departure']
    if extensive:reports.extend(['Beds 46','Beds 47','Workshop'])
    yield 'validate',b('verify_atlas',final),{
        'EXTENSIVE':str(int(extensive)),'EXPECT_SCENES':'50','BED_AUDIT':'output/Checks',
        'AUDIT':'output/Checks/Scenes.json','MEASURE':'output/Checks/Aircraft.json',
        'WORKSHOP_QA':'output/Checks/Workshop.json','RIG_AUDIT':'output/Checks/Rig.json',
        'CLIMB_AUDIT':'output/Checks/Departure.json'
    },['output/Checks/'+k+'.json' for k in reports]
    yield 'inspector',b('inspector_test',final),{},[]
    if extensive:
        yield 'wing-wells',b('airclear',final),{
            'STRICT':'1','STEPS':'11','AIRCLEAR':'output/Checks/Wing clearances.json'
        },['output/Checks/Wing clearances.json']
        yield 'flap-root',b('cove_fit',final),{
            'SUB':'2','STEPS':'49','COVE_REPORT':'output/Checks/Flap root.json'
        },['output/Checks/Flap root.json']

    camera='output/A380 Sections.blend'
    yield 'section-camera',b('section_camera'),{},[camera]
    yield 'section-test',b('scan_check',camera),{
        'STATION_REPORT':'output/Checks/Section camera.json'
    },['output/Checks/Section camera.json']
    with (root/'assets/station_stops.json').open()as stream:
        stops=json.load(stream)['stations']
    records=['build/native-cuts/%05d.z'%q['mm']for q in stops]
    yield 'section-lines',b('stations',final),{},['build/stations/index.json','build/native-cuts/index.json',*records]
    if extensive:
        yield 'section-edges',b('scan_edges',camera),{},['build/native-cuts/native.npz']
        yield 'section-match',script('station_match'),{
            'EDGES_REPORT':'output/Checks/Section edges.json'
        },['output/Checks/Section edges.json']

def run(where,resume=False,extensive=True):
    where=where.resolve()
    data=where/'build/rebuild.json'
    if where.exists() and any(where.iterdir()) and not (resume and data.exists()):
        raise SystemExit('Choose an empty workspace, or use --resume for a build made by this script.')
    for p in (root/'assets',root/'src',root/'scripts',root/'inspector'):
        if where==p or p in where.parents:
            raise SystemExit('Choose a workspace outside the source folders.')
    blender=os.environ.get('BLENDER') or shutil.which('blender')
    if not blender and sys.platform=='darwin':blender='/Applications/Blender.app/Contents/MacOS/Blender'
    if not blender:raise SystemExit('Add Blender to PATH or set BLENDER to its executable.')
    version=subprocess.check_output([blender,'--version'],text=True).splitlines()[0]
    source=list(inputs())
    stamp=hashlib.sha256(version.encode())
    for file in source:
        stamp.update(file.relative_to(root).as_posix().encode());stamp.update(file.read_bytes())
    for sub in ('build','qa','output/Portable','output/Checks','output/Tools'):
        (where/sub).mkdir(exist_ok=True,parents=True)
    state=dict(version=version,sha256=stamp.hexdigest(),extensive=extensive)
    if data.is_file():
        memo=json.loads(data.read_text())
        if not all(memo.get(k)==v for k,v in state.items()):
            raise SystemExit('Sources, test settings or Blender changed. Choose a fresh workspace.')
    else:memo=dict(**state,done={})
    for original in source:
        copy=where/original.relative_to(root)
        copy.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(original,copy)
    def digest(name):
        with (where/name).open('rb') as f:
            return hashlib.file_digest(f,'sha256').hexdigest()
    def save():
        tmp=data.with_suffix('.tmp')
        tmp.write_text(json.dumps(memo,indent=2)+'\n');tmp.replace(data)
    save()
    # Ignore any camera, debug, scene or path overrides left from interactive use.
    whitelist=('HOME','PATH','USER','LOGNAME','LANG','TMPDIR','BLENDER','A380_CPU','CXX',
               'SYSTEMROOT','DYLD_LIBRARY_PATH','LD_LIBRARY_PATH','CYCLES_METAL_DISABLE_BINARY_ARCHIVES')
    env={k:os.environ[k] for k in whitelist if k in os.environ}
    env.update(BLENDER=blender,OPENBLAS_NUM_THREADS='3',OMP_NUM_THREADS='3',VECLIB_MAXIMUM_THREADS='3')
    items=list(jobs(extensive))
    for j,(key,cmd,envs,files) in enumerate(items,1):
        tag=f'{j:02} / {len(items)}    {key:16}'
        if key in memo['done']:
            record=memo['done'][key]
            if set(record['files'])==set(files) and all(
                    (where/name).is_file() and (where/name).stat().st_size==size
                    and digest(name)==record['sha256'][name]
                    for name,size in record['files'].items()):
                print(tag,'checked',flush=True)
                continue
            raise SystemExit(f'An output of {key} has changed or is missing. Choose a fresh workspace.')
        started=time.monotonic()
        log=where/'qa'/('rebuild-'+key+'.log')
        print(tag,log,flush=True)
        with log.open('wb') as out:
            proc=subprocess.run(cmd,cwd=where,env=dict(env,**envs),stdout=out,stderr=subprocess.STDOUT)
        if proc.returncode:
            print(log.read_text(errors='replace')[-3200:],file=sys.stderr)
            proc.check_returncode()
        sizes={name:(where/name).stat().st_size for name in files}
        if not all(sizes.values()):raise RuntimeError('Empty output at '+key)
        if key=='validate' and 'All consolidated-file tests passed.' not in log.read_text():
            raise RuntimeError('Model checks did not finish')
        memo['done'][key]=dict(seconds=round(time.monotonic()-started,2),files=sizes,
                               sha256={name:digest(name) for name in files})
        save()
    for src,dst in [('A380_Inspector.py','Tools/A380_Inspector.py'),('Open A380.command','Open A380.command')]:
        shutil.copy2(where/'inspector'/src,where/'output'/dst)
    print('Verified',where/'output/A380.blend',flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work',type=Path,default=root/'build/Replica',help='Empty output folder')
    ap.add_argument('--resume',action='store_true',help='Continue a build with identical sources')
    ap.add_argument('--quick',action='store_true',help='Check selected frames after saving instead of every frame')
    opt=ap.parse_args()
    run(opt.work,opt.resume,not opt.quick)
