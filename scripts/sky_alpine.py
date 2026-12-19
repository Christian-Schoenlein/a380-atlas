"""Rebuild the Alps cover map with numpy, pyproj, rasterio and OpenCV.

Contains modified Copernicus Sentinel data (2026), via Earth Search on AWS.
Only read the required windows of the four Sentinel-2A L2A COGs. Cache the
original pixels to make subsequent processing fully offline.
"""

import argparse
import gzip
import hashlib
from pathlib import Path

import cv2
import numpy as np
import pyproj
import rasterio

ROOT = Path(__file__).resolve().parents[1]
TERRAIN = ROOT / "viewer/skyway/flight/terrain"
BASE = (
    "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
    "32/T/LR/2026/7/S2A_32TLR_20260724_1_L2A/"
)
DIGESTS = {
    "B03": "ba9dd416f2373e87fcde162a6890eab391bac4681e943bd6bcdb45959e934ccf",
    "B04": "39284377dc9b8365c13d78ad62da05a379cd3f2ce2649ed59abbf63e932bccce",
    "B08": "e8d1387aafbb01dd83eb95b104b498acff5d044e85f98488c3826b37f9c95172",
    "B11": "af06e1b6b40aa3b1334719f125c60e6265241aac2af469a12eadd1c5ea03e078",
}
SIZE = 2048
AXIS = (np.arange(SIZE, dtype="float32") + 0.5) / SIZE * 28000 - 14000


def band(name, cache, east, north):
    # EPSG:32632, 30.2 km square with its NW corner at 312220,5099980.
    step = 20 if name == "B11" else 10
    file = cache / (name + ".npy")
    if file.exists():
        pixels = np.load(file)
    else:
        with (
            rasterio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_TIMEOUT="60",
            ),
            rasterio.open(BASE + name + ".tif") as ds,
        ):
            pixels = ds.read(1, window=ds.window(312220, 5069780, 342420, 5099980))
    if hashlib.sha256(pixels.astype("<u2").tobytes()).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Unexpected Sentinel window {name}")
    if not file.exists():
        np.save(file, pixels)
    return cv2.remap(
        pixels, (east - 312220) / step - 0.5, (5099980 - north) / step - 0.5, cv2.INTER_LINEAR
    ).astype("float32")


def projection():
    # Match sky_terrain.py exactly. Centre the 28 km chart at -7 km east,
    # 7 km north of Mont Blanc. Interpolate projected coordinates, not colours.
    grid = np.linspace(-21000, 7000, 257)
    lon, lat = np.meshgrid(6 + (3113 + grid / 21.584) / 3600, 47 - (4202 + grid / 30.875) / 3600)
    utm = pyproj.Transformer.from_crs(4326, 32632, always_xy=True).transform(lon, lat)
    uv = (AXIS + 14000) * 256 / 28000
    mx, my = np.meshgrid(uv, uv)
    return [cv2.remap(v, mx, my, cv2.INTER_LINEAR).astype("float32") for v in utm]


def elevation():
    raw = np.frombuffer(gzip.decompress((TERRAIN / "mont-blanc.dem").read_bytes()), dtype=np.uint8)
    h = raw.reshape(2, -1).T.copy().view("<i2").reshape(1664, 1664).cumsum(0).cumsum(1)

    def chart(p):
        return 832 + np.sign(p) * (
            np.minimum(14000, abs(p)) / 25 + np.maximum(0, abs(p) - 14000) / 150
        )

    x, y = np.meshgrid(chart(AXIS), chart(AXIS + 3000))
    return cv2.remap(h.astype("float32"), x, y, cv2.INTER_LINEAR)


def sat(x):
    return np.clip(x, 0, 1)


def blur(x, sigma):
    return cv2.GaussianBlur(x, (0, 0), sigma)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "build" / "sentinel-32TLR-20260724")
    cache = parser.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    east, north = projection()
    green, red, nir, swir = (band(k, cache, east, north) for k in DIGESTS)
    h = elevation()
    slope = np.hypot(*np.gradient(blur(h, 2.1), 28000 / SIZE))

    # The source has already applied the BOA offset. NDVI finds the forest
    # edge, NDSI picks out ice. Preserve local contrast across sun and shade.
    ndvi = (nir - red) / (nir + red + 1)
    ndsi = (green - swir) / (green + swir + 1)
    veg = sat((ndvi - 0.24) * 2.1)
    ice = sat((ndsi - 0.23) * 2.3) * sat((h - 1350) / 450)
    reflectance = np.log1p(red * 0.01)
    fine = reflectance - blur(reflectance, 6)
    rock = 0.145 * (reflectance - 2.1) + 0.26 * fine
    tone = 0.32 + 0.54 * ice + 0.15 * fine + 0.07 * (reflectance - 2.1) + 0.5 * rock * (1 - ice)
    density = np.log1p(nir * 0.002)
    tone += veg * (0.13 * (density - 1.91) + 0.38 * (density - blur(density, 7)))

    # Clusters of bright non-vegetated pixels on shallow valley floors
    # guide village lights. This is not a map of individual buildings.
    roof = sat((0.36 - ndvi) * 5) * sat((red - 450) / 650) * sat((nir - 740) / 600)
    roof *= sat((0.39 - slope) * 5) * sat((1700 - h) / 330)
    town = roof * sat((blur(roof, 5) - 0.065) * 4)
    lamps = blur(town, 0.55)
    # Above the villages, reuse blue for actual firn and exposed rock.
    # Preserve the glacier's local tonal variation even where the white
    # plateau has saturated the vegetation map. Remove broad baked light
    # so the rolling shadow in the viewer can move across these channels.
    cut = reflectance - blur(reflectance, 1.68)
    detail = 0.53 + 0.095 * (reflectance - 3.08) + 0.269 * fine + 0.216 * cut
    upper = sat((h - 2440) / 370)
    tone += upper * (detail - tone)
    extent = sat(lamps * 1.35) + ice * sat((h - 1820) / 390)
    bgr = np.stack([sat(extent), sat(tone), veg], axis=2)
    pixels = np.round(bgr * 255).astype("uint8")
    if not cv2.imwrite(str(TERRAIN / "alpine.webp"), pixels, [cv2.IMWRITE_WEBP_QUALITY, 74]):
        raise OSError("Failed to write alpine.webp")


if __name__ == "__main__":
    main()
