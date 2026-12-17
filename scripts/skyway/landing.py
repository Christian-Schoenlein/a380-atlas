"""Render the entrance from the master with the same stair geometry as the viewer.

Open A380.blend with scripts/blender and run this file with PANO, SHOTS, or
FRAMES as in the spherical, gallery, or walk renderer. Never save the master.
"""
from pathlib import Path
import json
import math
import os
import runpy
import sys
import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
os.chdir(ROOT)
portal = runpy.run_path(str(ROOT / 'viewer/skyway/inspector/landing/blender.py'))['apply']()
job = os.environ
dest = Path(job.setdefault('OUT', 'build/skyway/landing-6/raw'))
dest.mkdir(exist_ok=True, parents=True)
job.setdefault('RESUME', '1')
if 'PANO' in job:
    runpy.run_path(str(ROOT / 'scripts/panorama.py'), run_name='__main__')
elif 'SHOTS' in job:
    job.setdefault('WIDTH', '1920')
    job.setdefault('SAMPLES', '44')
    job.setdefault('NOISE', '.016')
    # Other chapters in the combined Atlas have action markers as well.
    for scene in bpy.data.scenes:
        for mark in list(scene.timeline_markers):
            if mark.camera is None:
                scene.timeline_markers.remove(mark)
    runpy.run_path(str(ROOT / 'scripts/tour.py'), run_name='__main__')
elif 'FRAMES' in job:
    # Render only the changed shots. Use the same physical camera, clock,
    # exposure and seed as scripts/walk_camera.py and scripts/walk_images.py.
    import rig
    project = runpy.run_path(str(ROOT / 'viewer/skyway/inspector/landing/route.py'))['pose']
    track = json.loads((ROOT / 'build/walk_path.json').read_text())
    assert track['fps'] == 24
    s = bpy.data.scenes[0]
    assert s.name.startswith('01') and portal.name in s.objects
    bpy.context.window.scene = s
    s.timeline_markers.clear()
    s.animation_data_clear()
    rig.configure(s, int(job.get('SAMPLES', 20)))
    s.cycles.adaptive_threshold = float(job.get('NOISE', '.034'))
    s.render.resolution_x = int(job.get('WIDTH', 1920))
    s.render.resolution_y = round(s.render.resolution_x * .575)
    s.view_settings.exposure = 1.74
    s.cycles.use_animated_seed = False
    cam = rig.camera(s.collection, 'Walk • entry', (6.7, -2.32, 6.7), (7, 0, 6.6), 16.7)
    cam.data.clip_start = .014
    s.camera = cam
    for part in job['FRAMES'].split(','):
        ends = list(map(int, part.split('-')))
        for frame in range(ends[0], ends[-1]+1):
            target = dest / f'{frame:04}.png'
            if target.exists() and job['RESUME'] == '1':
                continue
            x, y, z, az, pitch = project(track['positions'][frame-1], frame-1)
            cam.location = x, y, z
            cam.rotation_euler = math.pi/2 + pitch, 0., az - math.pi/2
            tmp = dest / f'.{frame:04}.png'
            s.render.filepath = str(tmp)
            bpy.ops.render.render(write_still=True, scene=s.name)
            assert s.camera == cam
            tmp.replace(target)
            print('Walk frame', frame, flush=True)
else:
    raise RuntimeError('Specify SHOTS, FRAMES or PANO')
