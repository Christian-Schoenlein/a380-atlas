"""Derive the vegetation index of the approach from 2.4 m NAIP overviews.

Only the red and near-infrared bands are used. The neighbouring luminance
files (coast_sources.py) are already checked against coast.sha256.
"""
import hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio

from coast_sources import NJ


def index(data, key):
    path = data / (key + ".ndvi")
    if not path.exists():
        source = NJ.replace("/nj", "/ny") if key.startswith(("4007431_ne", "4007432_nw")) else NJ
        url = source.format("60cm", key) + ".tif"
        with (
            rasterio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_TIMEOUT="60",
                GDAL_HTTP_MAX_RETRY="3",
                GDAL_HTTP_RETRY_DELAY="2",
            ),
            rasterio.open(url) as ds,
        ):
            assert ds.count == 4 and ds.res[0] == 0.6
            red, nir = ds.read(
                [1, 4],
                out_shape=(2, round(ds.height / 4), round(ds.width / 4)),
                resampling=rasterio.enums.Resampling.bilinear,
            ).astype("f")
        quotient = (nir - red) / np.maximum(nir + red, 1)
        foliage = np.uint8(np.clip(255 * quotient + 0.5, 0, 255))
        temp = path.with_suffix(".ndvi.part")
        foliage.tofile(temp)
        temp.replace(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest + "  " + path.name


def vegetation(data, names):
    # The outer aerial layer stays unchanged. Select only photos covering
    # the 19.2 km of the local house survey.
    selected = []
    for key in sorted(names):
        with np.load(data / (key + ".npz")) as f:
            a, b, c, d = f["bounds"]
        if a < 571300 and c > 552100 and b < 4516000 and d > 4496800:
            selected.append(key)
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(lambda key: index(data, key), selected))


def check(data, keys):
    expected = Path(__file__).with_name("canopy.sha256").read_text().splitlines()
    if vegetation(data, keys) != expected:
        raise ValueError("NAIP vegetation overviews have changed. Check canopy.sha256.")


def tree_cover(data, key, lum, uv):
    """Distinguish uneven canopy from fields and painted surfaces."""
    import cv2 as cv

    path = data / (key + ".ndvi")
    if not path.exists():
        return 0
    ndvi = np.fromfile(path, "B").reshape(lum.shape).astype("f")
    grey = lum.astype("f")
    green = np.clip((ndvi - 28) / 108, 0, 1)
    detail = np.abs(grey - cv.GaussianBlur(grey, (0, 0), 1.75))
    irregular = np.clip(cv.blur(detail, (7, 7)) / 19, 0, 1)
    dark = np.clip((135 - grey) / 82, 0, 1)
    cover = green * (0.32 + 0.39 * dark + 0.29 * irregular)
    return cv.remap(np.uint8(255 * cover + 0.5), *uv, cv.INTER_LINEAR)
