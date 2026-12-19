"""Mont Blanc relief corrections from IGN MNT LiDAR HD, Open Licence 2.0.

Four Géoplateforme 3 m terrain windows. Keep the 25 m base independent
of the optional 5 m detail, including where the French coverage ends.
"""

import hashlib
import time
from urllib.request import urlopen

import cv2 as cv
import numpy as np
from PIL import Image
from pyproj import Transformer

URL = (
    "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&"
    "LAYERS=IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93&STYLES=normal&CRS=EPSG:2154"
)
TILES = {
    (985000, 6540000): "79af39447c8a6a515ddd50a4528cfa57ee4a3283b6f35b0677c71306f30f3fa4",
    (994000, 6540000): "3cbb3870c4ca95fe59a2bd298f9ca1d2172f20f5428846f0b518880d28377179",
    (985000, 6531000): "1a444ba7231b679ae5f771969f68c97da264b65d68dd6bb1ad7b0c076a145e07",
    (994000, 6531000): "a6721dd748eee3ab577508e4776cfd97f4174457d2eebeb724dafa5f6b234780",
}


def lidar(cache):
    cache.mkdir(parents=True, exist_ok=True)
    pixels = np.empty((6000, 6000), dtype="float32")
    last = -2
    for (x, y), checksum in TILES.items():
        path = cache / f"lid-{x}-{y}.bil"
        if path.exists():
            data = path.read_bytes()
        else:
            url = (
                URL + f"&BBOX={x},{y},{x + 9000},{y + 9000}"
                "&WIDTH=3000&HEIGHT=3000&FORMAT=image/x-bil%3Bbits%3D32"
            )
            # One request per second on the public WMS.
            time.sleep(max(0, last + 1.1 - time.monotonic()))
            last = time.monotonic()
            with urlopen(url, timeout=120) as response:
                data = response.read()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(f"Unexpected IGN elevations: {path.name}")
        if not path.exists():
            path.write_bytes(data)
        i, j = (x - 985000) // 3, (6540000 - y) // 3
        pixels[j:j+3000, i:i+3000] = np.frombuffer(data, "<f4").reshape((3000, 3000))
    return pixels


def project(pixels):
    # Local east, north in metres. Convert each 5 m point into Lambert-93,
    # including the half pixel from the tile boundary to its first sample.
    grid = np.arange(3200) * 5
    lon = 6 + (3113 + (grid - 14000) / 21.584) / 3600
    lat = 47 - (4202 + (grid - 15000) / 30.875) / 3600
    t = Transformer.from_crs(4326, 2154, always_xy=True)
    result = np.empty((3200, 3200), dtype="float32")
    smooth = cv.GaussianBlur(pixels, (5, 5), .59)
    for row in range(0, len(grid), 200):
        east, north = t.transform(*np.meshgrid(lon, lat[row:row+200]))
        u = ((east - 985000) / 3 - .5).astype("float32")
        v = ((6549000 - north) / 3 - .5).astype("float32")
        result[row:row+200] = cv.remap(smooth, u, v, cv.INTER_LINEAR)
    return result


def refine(chart, cache, out):
    heights = project(lidar(cache))
    # Feather into Skadi inside a quarter kilometre of the edge or missing
    # data. Leave a guard band for the filter kernel on the Italian side.
    valid = ((heights > 400) & (heights < 5000)).astype("uint8")
    valid[[0, -1], :] = valid[:, [0, -1]] = 0
    distance = cv.distanceTransform(valid, cv.DIST_L2, 5)
    u = np.clip((distance - 10) / 50, 0, 1)
    w = u * u * (3 - 2 * u)
    if w.mean() < .80:
        raise ValueError("Missing LiDAR coverage")
    # 16 x 16 km about (-6, 7) km. Preserve one extra row and column
    # during interpolation so the coarse mesh agrees exactly with GLSL.
    patch = chart[632:1273, 552:1193]

    def linear():
        return cv.resize(np.rint(patch), None, fx=5, fy=5, interpolation=cv.INTER_LINEAR)[2:3202, 2:3202]

    base = linear()
    combined = base + w * (heights - base)
    mean = cv.GaussianBlur(combined, (15, 15), 1.34)
    patch[:-1, :-1] += (w * (mean - base))[::5, ::5]
    # Signed residuals against the exact bilinear, metre-rounded surface.
    # We keep a single linear channel so minification averages actual height.
    error = combined - linear()
    packed = np.clip(np.rint(error * 5 + 128), 0, 255).astype("uint8")
    Image.fromarray(packed).save(out, quality=82, method=5)
