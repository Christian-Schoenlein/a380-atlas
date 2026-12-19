"""Additional US NAIP contrast beneath the aircraft, from 1.2 m overviews.

Only luminance above the scale of the wide aerial layer is retained.
Run with the coast.py environment. Credits are in docs/Terrain.txt.
"""

import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

import cv2 as cv
import numpy as np
import rasterio as rio
from coast_sources import NJ
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
TILES = {
    "4007422_ne_18_060_20190830": "6d6502fdebbb08a2ada88164b99ad1fbfe25d73c3cf24ad33726a8a7af577981",
    "4007422_se_18_060_20190830": "5d012b21ea41ad077df65708f3f31e6c07bca54cdf265605d28d623fd2259b6d",
    "4007423_nw_18_060_20190917": "4c61d50ab79339e30bd7b3303a7e7835d845c8cee643ff6e6c0841ec8c416204",
    "4007423_sw_18_060_20190917": "0a53d63442471addcfbcdbba77c674226dbd68f53cede77b8192071aaad0f4eb",
}


def tile(key, data):
    path = data / (key + ".npz")
    if not path.exists():
        url = NJ.format("fgdc", key) + ".txt"
        with urlopen(url, timeout=40) as source:
            meta = source.read().decode("latin1")
        use = meta.split("Use_Constraints:")[1].split("Point_of_Contact:")[0].strip()
        if not use.startswith("None."):
            raise ValueError(url + ": " + use)
        with (
            rio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_TIMEOUT="60",
                GDAL_HTTP_MAX_RETRY="3",
                GDAL_HTTP_RETRY_DELAY="2",
            ),
            rio.open(NJ.format("60cm", key) + ".tif") as ds,
        ):
            assert ds.crs.to_epsg() in (26918, 32618) and ds.res[0] == 0.6
            m = ds.read(
                [1, 2, 3],
                out_shape=(3, round(ds.height / 2), round(ds.width / 2)),
                resampling=rio.enums.Resampling.bilinear,
            )
            image = np.uint8(np.rint(0.296 * m[0] + 0.591 * m[1] + 0.113 * m[2]))
            np.savez(path, img=image, bounds=np.fromiter(ds.bounds, "d"))
    with np.load(path) as a:
        pic = a["img"]
        bounds = a["bounds"]
    if hashlib.sha256(pic.tobytes() + bounds.tobytes()).hexdigest() != TILES[key]:
        raise ValueError(key + ": aerial pixels changed")
    return pic, bounds


def yards(data, size=3328):
    # The tangent projection holds most samples along the central pass.
    # Supersampling the outer parts keeps roofs from aliasing on approach.
    side = size * 2
    grid = 3100 * np.tan(((np.arange(side) + 0.5) / side - 0.5) * 2.02)
    photo = np.zeros((side, side), "B")
    for key in TILES:
        im, (left, bottom, right, top) = tile(key, data)
        u = (563050 + grid - left) * im.shape[1] / (right - left) - 0.5
        v = (top - 4506400 + grid) * im.shape[0] / (top - bottom) - 0.5
        x1, x2 = np.searchsorted(u, [1, im.shape[1] - 1])
        y1, y2 = np.searchsorted(v, [1, im.shape[0] - 1])
        local = np.meshgrid(u[x1:x2].astype("f"), v[y1:y2].astype("f"))
        warped = cv.remap(im, *local, cv.INTER_CUBIC)
        valid = warped > 3
        photo[y1:y2, x1:x2][valid] = warped[valid]
    avg = cv.resize(photo, (size, size), interpolation=cv.INTER_AREA)
    if np.any(avg == 0):
        raise ValueError("Missing coverage")
    a = avg.astype("f")
    coarse = cv.GaussianBlur(a, (0, 0), 2.27)
    # Discard the broad differences in exposure at aerial tile edges.
    tone = (a - coarse) * 0.74 + 0.79 * (a - cv.GaussianBlur(a, (0, 0), 0.88))
    return np.uint8(np.clip(128.5 + tone, 0, 255))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=ROOT / "build/yards")
    cli.add_argument("--out", type=Path, default=ROOT / "viewer/skyway/flight/terrain/yards.webp")
    args = cli.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    cv.setNumThreads(3)
    Image.fromarray(yards(args.cache)).save(args.out, quality=52, method=5)
    print(args.out.name, args.out.stat().st_size, "bytes")
