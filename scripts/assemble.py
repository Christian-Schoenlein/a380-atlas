"""One repeatable build of the 23 linked exhibits plus the source assembly.

Run with the system Python from the project directory. A release must pass the
reopen, placement, door-sweep and topology checks before it can be installed.
"""
import argparse,json,os,re,shutil,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)

def run(logfile,*args,**opt):
    print('Running',*args,flush=True)
    env=dict(os.environ,**opt)
    with logfile.open('w') as log:
        proc=subprocess.run(['scripts/blender',*args],stdout=log,stderr=subprocess.STDOUT,env=env)
    lines=logfile.read_text()
    if proc.returncode:
        print(lines[-2400:])
        proc.check_returncode()
    return lines

def install(src,dest):
    temp=dest.parent/(dest.name+'.new')
    shutil.copyfile(src,temp)
    temp.replace(dest)

def main(opt):
    version=opt.label
    assert re.fullmatch('[a-zA-Z0-9_-]+',version)
    for folder in ('output','build','qa'):Path(folder).mkdir(exist_ok=True)
    master=Path('build/pack'+version+'.blend')
    name='pack'+version
    raw='build/combined'+version+'.blend'
    if not opt.check_only:
        run(Path('qa/build'+version+'.log'),'-P','build.py','-P','scripts/inventory.py','-P','package.py',
            '--','--save',raw,SAVE=str(master),CHECK='review'+version)
    checks=['verify_package','interiors','door_sweep','door_fit','lift_fit','clearance','topology']
    args=[v for c in checks for v in ('-P','scripts/'+c+'.py')]
    out=run(Path('qa/package_qa'+version+'.log'),str(master),*args,CHECK=name)
    metrics=Path('qa')/name/'measurements.json'
    stats=json.loads(metrics.read_text())
    assert all(abs(q-v)<.015 for q,v in zip(stats['dimensions'],[72.73,79.75,24.10]))
    views=json.loads(master.with_suffix('.json').read_text())
    count=sum(map(len,views.values()))
    assert f'Checked {count} camera marks' in out
    assert 'CLEARANCE END' in out and 'affected 0 []' in out
    assert 'Submicron or degenerate patches 0 on 0 meshes' in out
    assert not re.findall(r'^[#].* [1-9][0-9]* contacts$',out,re.M)
    assert stats['ids']==509 and not stats['unpacked'] and stats['door_leaves']==19
    print(master,master.stat().st_size,'bytes',count,'camera marks',stats['triangles'],'triangles',flush=True)
    if opt.publish:
        install(metrics,Path('assets/measurements.json'))
        for ext in ('.json','.blend'):install(master.with_suffix(ext),Path('output/A380-841'+ext))
        print('Published Blender project',flush=True)
        if opt.portable:
            run(Path('qa/portable'+version+'.log'),'output/A380-841.blend','-P','scripts/portable.py')
            run(Path('qa/seatcameras'+version+'.log'),'-P','scripts/seat_cameras.py')
            run(Path('qa/eyes'+version+'.log'),'output/Seat views.blend','-P','scripts/check_eyes.py')
            print('Published portable model and seat companion',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('label')
    parser.add_argument('--check-only',action='store_true')
    parser.add_argument('--publish',action='store_true')
    parser.add_argument('--portable',action='store_true')
    main(parser.parse_args())

