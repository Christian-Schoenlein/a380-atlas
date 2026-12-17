"""Rejoin the Blender node profiles to web_model's *actual* deduplicated finish IDs.

Run scripts/light_stages.py and scripts/coatings_nodes.py first, then
.venv/bin/python scripts/coatings.py before scripts/web_light.py.
"""
import base64
from itertools import product
import json
from pathlib import Path
import numpy as np
from PIL import Image
from gltf_read import File
from web_model import payload

DATA = Path('build/photometry')
QA = Path('qa/coatings')
SOURCES = [Path('output/A380-841.glb')] + [
    Path('build') / (name + '.glb') for name in
    ('cuts', 'rig', 'flight', 'night', 'rotor', 'anatomy', 'travel', 'turndown', 'shope', 'flight50g-flex')
]


def join(finishes):
    palette = {tuple(f): i for i, f in enumerate(finishes)}
    assert len(palette) == len(finishes)
    names = [set() for f in finishes]
    for path in SOURCES:
        glb = File(path)
        try:
            for mat in glb.materials:
                # The texture slot lives in the draw, not the finish.
                i = palette[tuple(payload(-1, mat))]
                names[i].add(mat['name'])
        finally:
            glb.map.close()
    assert all(names), [i for i, n in enumerate(names) if not n]
    return [sorted(n) for n in names]


def profile(f, m, extras):
    # Fail on a stale .blend / GLB combination rather than baking a plausible
    # surface onto a different pigment. Emissive maps store an untinted gain.
    for i, key in enumerate(('Roughness', 'Metallic', 'Coat Weight'), start=4):
        assert abs(m[key] - f[i]) < 1e-6, key
    rgb = [1., 1., 1.] if f[11] else m['Emission Color']
    assert all(abs(m['Emission Strength'] * x - y) < 1e-5 for x, y in zip(rgb, f[8:11]))
    if 'image' not in m:
        assert all(abs(x-y) < 1e-6 for x, y in zip(m['base'][:3], f[:3]))
    assert extras['sheenTint'] == [1, 1, 1]
    ior = m['IOR']
    f0 = ((ior - 1) / (ior + 1))**2 * 2 * m['Specular IOR Level']
    row = [m['Coat Roughness'], m['Sheen Weight'], m['Sheen Roughness'], f0]
    if 'glass' in m:
        # Blender Layer Weight / Facing uses blend*2 below .5.
        assert m['facing'] <= .5 and f[3] < 1
        return row + extras['transmission'] + [m['glass'], 0, 0, 0, 2 * m['facing'], 0, 0, 0, 0]
    assert f[3] == 1
    scale = m.get('noise', [0])[0]
    frequency = [scale * k for k in extras.get('mapping', [1., 1., 1.])]
    strength, distance = m.get('bump', (0., 0.))
    twill = 'twill.png' in extras.get('images', [])
    row += frequency + [(-1 if twill else 1) * strength * distance]
    if 'ramp' in extras:
        low, high = extras['ramp']
        for stop in (low, high):
            row += [stop[i+1] / f[i] if f[i] else 1. for i in range(3)] + [stop[0]]
    else:
        row += [1., 1., 1., 0., 1., 1., 1., 1.]
    return row


def encode(data):
    a = np.rint(255 * data).clip(0, 255).astype('u1')
    return base64.b64encode(a.tobytes()).decode('ascii')


def grain(size, cells):
    # Periodic gradient noise with a quintic fade. Eight voxels per noise
    # cell retain the first three octaves, then the GPU prefilters by footprint.
    rng = np.random.default_rng(380)
    grid = (np.moveaxis(np.indices((size,)*3), 0, -1) + .5) / size
    height = np.zeros((size,)*3)
    gradients = np.array([v for v in product((-1, 0, 1), repeat=3) if v.count(0) == 1])
    for n in (cells, 2*cells, 4*cells):
        lattice = gradients[rng.integers(len(gradients), size=(n,)*3)]
        base = (grid*n).astype(int)
        f = grid*n - base
        mix = f**3 * (f * (f * 6 - 15) + 10)
        for corner in product((0, 1), repeat=3):
            index = np.moveaxis((base + corner) % n, -1, 0)
            dot = (lattice[tuple(index)] * (f - corner)).sum(axis=-1)
            weight = np.where(corner, mix, 1. - mix).prod(axis=-1)
            height += weight * dot * cells / n
    height = (height - height.mean()) * (.090 / height.std())
    slopes = [(.5 + (np.roll(height, -1, a) - np.roll(height, 1, a)) * size / (4*cells)) for a in (2,1,0)]
    return encode(np.stack([*slopes, .5 + height], axis=-1))


def main():
    finishes = json.loads(Path('build/web/manifest.json').read_text())['finishes']
    swatches = json.loads((DATA / 'swatches.json').read_text())
    extra = json.loads((QA / 'nodes.json').read_text())
    names = join(finishes)
    rows = []
    for i, aliases in enumerate(names):
        try:
            profiles = {tuple(profile(finishes[i], swatches[n], extra[n])) for n in aliases}
            assert len(profiles) == 1, 'aliased materials have different surfaces'
        except (KeyError, AssertionError) as error:
            raise ValueError(f'Finish {i}, {aliases}: {error}') from error
        rows.append([float('%.7g' % x) for x in profiles.pop()])
    (QA / 'names.json').write_text(json.dumps(dict(enumerate(names)), ensure_ascii=False, indent=1))
    fabric = Image.open('assets/seats/twill.png').convert('L').resize((256,256), Image.Resampling.LANCZOS)
    data = dict(rows=rows, size=48, cells=6, grain=grain(48,6), weave=encode(np.asarray(fabric)[::-1]/255.))
    out = DATA / 'coatings.json'
    out.write_text(json.dumps(data, separators=(',', ':'), allow_nan=False))
    print(len(names), 'rows from', sum(map(len, names)), 'names,', out.stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
