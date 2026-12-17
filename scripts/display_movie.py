"""One reversible revolution of the 60 groups. The held and mirrored
frames share the same Cycles images, so the join is exact.
"""
import os,json,subprocess as sp
from pathlib import Path
os.environ['REEL']=os.getenv('REEL','build/display-frames')
import render_motion as rm

rm.rig=Path(os.environ.get('ASSEMBLY_FILE','output/A380 Atlas.blend'))
rm.env.update(NOISE='.022')
rm.movie=Path(os.getenv('OUTPUT','output/A380 - Assembly.mp4'))
rm.frames=384
rm.env['REEL']=str(rm.directory)
rm.batch([17,56,96,136,176],script='scripts/display_frames.py')
if os.getenv('MODE')=='posters':raise SystemExit(0)
for i in range(17,177,rm.budget):
    rm.batch(range(i,min(177,i+rm.budget)),script='scripts/display_frames.py')
path=Path('build/display-loop')
path.mkdir(exist_ok=True,parents=True)
for i in range(384):
    f=max(17,min(176,193-min(i,384-i)))
    dest=path/f'{i+1:04d}.png'
    actual=rm.filename(f)
    if dest.exists() and dest.samefile(actual):continue
    dest.unlink(missing_ok=True)
    os.link(actual,dest)
rm.directory=path
rm.encode('Assembly','60 movable groups from the exploded view')
