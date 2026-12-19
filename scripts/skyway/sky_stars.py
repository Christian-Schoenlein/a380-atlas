"""Build the optional night sky chart. Run from the repository root.

NASA's Scientific Visualization Studio, Deep Star Maps 2020 and CGI Moon
Kit. See docs/Terrain.txt. Requires NumPy, OpenCV, OpenEXR 3.3+ and Pillow.
No live catalogue or location request is made by the viewer.
"""

from pathlib import Path
from urllib.request import urlopen
import argparse
import hashlib

import cv2 as cv
import numpy as np
import OpenEXR
from PIL import Image

BASE = "https://assets.science.nasa.gov/content/dam/science/cds/svs/a000000/"
SOURCES = {
    "stars.exr": (
        "a004800/a004851/starmap_2020_4k.exr",
        "69b841cd048c2ef35543eb1c5819b322530e78aa4b0cab97ec1de3ef56a4ddcd",
    ),
    "moon.tif": (
        "a004700/a004720/lroc_color_poles_2k.tif",
        "13b797422e8c4b8607ff2b2623ac3a046a6da0132d567c2d272d92fad7052c4a",
    ),
}


def inputs(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (key, digest) in SOURCES.items():
        path = folder / name
        raw = path.read_bytes() if path.exists() else urlopen(BASE + key, timeout=90).read()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Unexpected data in {key}")
        if not path.exists():
            path.write_bytes(raw)


def lune(path):
    # Pre-project the LROC near side to the tangent disc. Keep a narrow
    # apron outside the limb to avoid dark bilinear fringes on the Moon.
    albedo = cv.imread(str(path), cv.IMREAD_GRAYSCALE).astype("f")
    y, x = np.indices((256, 256), dtype="f") / 128 - (127.5 / 128)
    z = np.sqrt(np.maximum(0, 1 - x * x - y * y))
    u = (0.5 + np.arctan2(x, z) / (2 * np.pi)) * albedo.shape[1] - 0.5
    v = (0.5 + np.arcsin(y.clip(-1, 1)) / np.pi) * albedo.shape[0] - 0.5
    a = cv.remap(albedo, u, v, cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)
    a += 0.65 * (a - cv.GaussianBlur(a, (0, 0), 2))
    return np.uint8(np.rint(((a - 71) * 2.03).clip(0, 255)))


def band(rgb):
    # The diffuse lane crosses the equatorial chart twice and curls
    # towards its poles. Store it straight, with a wrap pixel at each end.
    # This orthonormal basis fits the bright band in the 4K source. It is
    # a texture frame shared with solar.glsl, not a catalogue conversion.
    x = np.array([-0.122385, -0.758146, -0.640497])
    y = np.array([0.473576, -0.611751, 0.633630])
    z = np.array([-0.872209, -0.225777, 0.433909])
    v, u = np.indices((1024, 766 * 4))
    a = (u + 0.5) * (2 * np.pi / (766 * 4)) - np.pi
    b = ((v + 0.5) / 1024 - 0.5) * 1.316
    # Suppress the brightest cores. Sample in linear space at four
    # locations along each axis before filtering to the final resolution.
    c, s, h = np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)
    e, f, g = (c * i + s * j + h * k for i, j, k in zip(x, y, z))
    p = (0.5 - np.arctan2(f, e) / (2 * np.pi)) * 4096 - 0.5
    q = np.arccos(g.clip(-1, 1)) * (2048 / np.pi) - 0.5
    glow = cv.remap(np.minimum(rgb, 0.135), p.astype("f"), q.astype("f"),
                    cv.INTER_LINEAR, borderMode=cv.BORDER_WRAP)
    glow = cv.resize(glow, (766, 256), interpolation=cv.INTER_AREA)
    glow = np.maximum(0, glow - 0.01)
    plate = np.clip(glow * 9.91, 0, 1) ** 0.82
    return np.uint8(np.rint(np.pad(plate, ((0, 0), (1, 1), (0, 0)), "wrap") * 255))


def stellar_chart(path):
    with OpenEXR.File(str(path)) as exr:
        rgb = exr.channels()["RGB"].pixels.astype("f")
    y = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    # Separate the point sources from the optically unresolved background.
    # Measure each bright core in its own 5 x 5 patch. Reduce a saturated
    # plateau to one centre before projecting the source on the sphere.
    peak = cv.dilate(y, np.ones((3, 3), "B"))
    mask = np.uint8((y == peak) & (y > 0.144))
    points = cv.connectedComponentsWithStats(mask)[3][1:]
    j, i = np.rint(points.T[::-1]).astype("i")
    good = (j >= 2) & (j < 2046)
    i, j = i[good], j[good]
    u, v = np.mgrid[-2:3, -2:3].reshape(2, 1, -1)
    patches = rgb[j[:, None] + u, (i[:, None] + v) % 4096]
    flux = patches.mean(axis=2)
    flux = np.maximum(0, flux - np.min(flux, axis=1, keepdims=True))
    sum_flux = flux.sum(axis=1).clip(0.001)
    cx = (i + 0.5 + (flux * v).sum(axis=1) / sum_flux) / 4
    cy = (j + 0.5 + (flux * u).sum(axis=1) / sum_flux) / 4
    tint = (patches * flux[:, :, None]).sum(axis=1)
    hue = np.clip(np.rint(1.33 + 3.47 * (tint[:, 0] - tint[:, 2]) / tint[:, 1].clip(0.001)), 0, 3)
    latitude = np.sin(cy * (np.pi / 512))
    energy = sum_flux * latitude + 0.31 * y[j, i]
    power = np.log2(1 + 1.18 * energy) / 4.1
    print(len(i), "local maxima in the source map")
    intensity = np.rint(63 * np.clip(power, 0.016, 1)).astype("i")
    # Stereographic discs with a guard band across the equator. There is
    # no singularity at the pole. Every point keeps its circular footprint.
    angle = (0.5 - cx / 1024) * (2 * np.pi)
    z = np.cos(cy * (np.pi / 512))
    cx = np.cos(angle) * latitude
    cy = np.sin(angle) * latitude
    index = np.r_[np.where(z >= -0.009)[0], np.where(z <= 0.009)[0]]
    south = np.r_[np.zeros(np.sum(z >= -0.009)), np.ones(np.sum(z <= 0.009))]
    radius = 251 / (1 + z[index] * (1 - 2 * south))
    cx = 256 + 512 * south + radius * cx[index]
    cy = 256 + radius * cy[index]
    intensity, hue = intensity[index], hue[index]
    # Each cell holds the nearest point, extended into its neighbours.
    # Signed, quantised offsets ensure the position agrees exactly on
    # either side of a cell boundary. The last byte contains power and hue.
    result = np.zeros((768, 1024, 3), "B")
    offsets = np.mgrid[-1:2, -1:2].reshape(2, 1, -1)
    x = np.floor(cx[:, None]).astype("i") + offsets[1]
    y = np.floor(cy[:, None]).astype("i") + offsets[0]
    dx = np.rint(64 * cx[:, None]) - x * 64
    dy = np.rint(64 * cy[:, None]) - y * 64
    distance = np.hypot(dx - 32, dy - 32)
    score = distance - intensity[:, None] * 0.26
    key = y * 1024 + x
    order = np.lexsort((score.ravel(), key.ravel()))
    p = order[np.r_[True, np.diff(key.ravel()[order]) != 0]]
    p = p[(key.ravel()[p] >= 0) & (key.ravel()[p] < 524288) & (distance.ravel()[p] < 70)]
    entry = result.reshape(-1, 3)
    entry[key.ravel()[p], 0] = 96 + dx.ravel()[p]
    entry[key.ravel()[p], 1] = 96 + dy.ravel()[p]
    entry[key.ravel()[p], 2] = (4 * intensity + hue)[p // 9]
    result[512:, :768] = band(rgb)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("build/stars"))
    parser.add_argument("--terrain", type=Path, default=Path("viewer/skyway/flight/terrain"))
    args = parser.parse_args()
    inputs(args.data)
    page = stellar_chart(args.data / "stars.exr")
    page[512:, 768:] = lune(args.data / "moon.tif")[:, :, None]
    dest = args.terrain / "stars.webp"
    Image.fromarray(page).save(dest, lossless=True, method=6)
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    main()
