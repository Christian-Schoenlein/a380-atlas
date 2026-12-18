"""Rebuild the starless night environment for Flight 7. No external imagery."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
DEST = HERE.parents[1] / "build/flight7/air/midnight.webp"
WIDTH = 4096
cv2.setNumThreads(3)


def blur(src, sigma):
    # Wrap the meridian but keep the horizon and nadir separate.
    pad = int(np.ceil(sigma * 3.8))
    rolled = cv2.copyMakeBorder(src, 0, 0, pad, pad, cv2.BORDER_WRAP)
    return cv2.GaussianBlur(rolled, (0, 0), sigma)[:, pad:-pad]


def scatter(src, scale):
    h, w = src.shape[:2]
    small = cv2.resize(src, (w // scale, h // scale), interpolation=cv2.INTER_AREA)
    glow = blur(small, 2.8)
    wrapped = cv2.copyMakeBorder(glow, 0, 0, 1, 1, cv2.BORDER_WRAP)
    enlarged = cv2.resize(wrapped, (w+2*scale, h), interpolation=cv2.INTER_LINEAR)
    return enlarged[:, scale:-scale]


def develop(radiance):
    # Same ACES approximation and display encoding as scripts/flight_sky.py.
    x = radiance * 3.8
    color = np.clip(x*(2.51*x+.03)/(x*(2.43*x+.59)+.14), 0, 1)
    return (.5+np.power(color, 1/2.2)*255).astype('uint8')


def composite(scratch, dest, quality=97):
    w = WIDTH
    sky = np.memmap(scratch/'clouds.raw', 'f', 'r', shape=(w//2, w, 4))
    terrain, lights = np.memmap(scratch/'cities.raw', 'f', 'r', shape=(2, w//4, w, 3))
    transmission = sky[w//4:, :, 3:]
    visible = transmission * lights
    radiance = sky[:, :, :3].copy()
    bottom = radiance[w//4:]
    bottom += transmission * terrain
    # Bright points, lens scatter, diffuse light reflected by the lower air,
    # and a broad upward glow that illuminates nearby cloud banks.
    bottom += .89*visible + .15*blur(visible, .86)
    bottom += .17*blur(visible, 2.4) + .19*scatter(visible, 3)
    bottom += .16*scatter(visible, 12) + .032*scatter(lights, 8)
    # Estimate the warm underside light beneath each cloud bank. The same
    # ground point projects to a lower elevation than the cloud above it.
    angle = (np.arange(w//4, dtype='f')+.5) * (2*np.pi/w)
    source = np.arctan2(10.72*np.sin(angle), 7.3*np.cos(angle)) * (w/(2*np.pi))
    rows = np.minimum(w//4-1, source.astype('i'))
    bounce = scatter(lights, 10)[rows]
    bottom += .29*bounce*(1-transmission)
    rgb = np.concatenate([develop(b) for b in np.array_split(radiance, 16)])
    # Keep narrow light trails and cloud ridges legible after texture filtering.
    lower = rgb[w//4:].astype('f')
    soft = blur(lower, 1.28)
    detail = lower - soft
    weight = np.minimum(angle/.057, 1)[:, None, None]
    lower += weight * (.33*detail + .15*(soft-scatter(lower, 4)))
    # Longitudes converge to a single direction at the nadir.
    cap = np.linspace(.0, 1., 16, dtype='f')[:, None, None]
    lower[-16:] += cap * (lower[-16:].mean(axis=1, keepdims=True)-lower[-16:])
    rgb[w//4:] = np.clip(lower+.5, 0, 255).astype('B')
    if not np.isfinite(radiance).all() or radiance.min()<0:
        raise ValueError('Night renderer produced an invalid sample')
    dest.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).save(dest, quality=quality, method=5)
    print(dest, dest.stat().st_size, "bytes", flush=True)


def render(scratch):
    for name in ('clouds', 'cities'):
        exe = scratch / name
        subprocess.run([os.environ.get('CXX', 'clang++'), '-O3', '-ffast-math',
                        '-std=c++17', '-pthread', HERE / f'night-{name}.cpp', '-o', exe],
                       check=True)
        args = ['8'] if name == 'clouds' else []
        subprocess.run([exe, str(WIDTH), *args, scratch / f'{name}.raw'], check=True)


if __name__ == '__main__':
    os.nice(max(0, 12-os.nice(0)))
    with TemporaryDirectory(prefix='a380-night-') as tmp:
        render(Path(tmp))
        composite(Path(tmp), DEST)
