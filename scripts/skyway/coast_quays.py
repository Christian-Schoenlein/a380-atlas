"""Make the lower Hudson shoreline overlay from 4.8 m NAIP overviews.

Input is public USDA-FPAC-BC aerial photography. See docs/Terrain.txt.
The asset contains a water/vegetation index and the contrast of rooftops
and pavement. It has no dependency on imagery services at run time.
"""

import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

import cv2 as cv
import numpy as np
import rasterio
from PIL import Image

ROOT = "https://naipeuwest.blob.core.windows.net/naip/v002/"
ORIGIN = np.array([585000, 4511000])
SIZE = (2048, 3072)
SCALE = 7.5


def tile(data, key, checksum):
    file = data / (Path(key).stem + ".npz")
    if not file.exists():
        fgdc = (ROOT + key).replace("_60cm_", "_fgdc_").replace(".tif", ".txt")
        metadata = urlopen(fgdc, timeout=30).read().decode("latin1")
        if not metadata.split("Use_Constraints:")[1].strip().startswith("None."):
            raise ValueError(fgdc)
        with (
            rasterio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_TIMEOUT="40",
                GDAL_HTTP_MAX_RETRY="3",
                GDAL_HTTP_RETRY_DELAY="2",
            ),
            rasterio.open(ROOT + key) as ds,
        ):
            assert ds.crs.to_epsg() in (26918, 32618) and ds.res[0] == 0.6
            rgba = ds.read(
                [1, 2, 3, 4],
                out_shape=(4, round(ds.height / 8), round(ds.width / 8)),
                resampling=rasterio.enums.Resampling.bilinear,
            )
            np.savez(file, pic=rgba.transpose(1, 2, 0), bounds=np.fromiter(ds.bounds, "d"))
    with np.load(file) as arrays:
        image = arrays["pic"]
        if hashlib.sha256(image.tobytes()).hexdigest() != checksum:
            raise ValueError("Aerial overview has changed: " + key)
        return image, arrays["bounds"]


def corners():
    w, h = SIZE
    e = (np.arange(w) - w / 2 + 0.5) * SCALE
    n = (h / 2 - np.arange(h) - 0.5) * SCALE
    return e, n


def aerial(data):
    e, n = corners()
    mosaic = np.zeros((*SIZE[::-1], 4), "f")
    weight = np.zeros(SIZE[::-1], "f")
    records = Path(__file__).with_name("harbour.sha256").read_text().splitlines()
    for record in records:
        checksum, key = record.split()
        pic, (x0, y0, x1, y1) = tile(data, key, checksum)
        h, w = pic.shape[:2]
        sx = w * ((e + ORIGIN[0] - x0) / (x1 - x0)) - 0.5
        sy = h * ((y1 - ORIGIN[1] - n) / (y1 - y0)) - 0.5
        left, right = np.searchsorted(sx, [1, w - 2])
        top, bottom = np.searchsorted(sy, [1, h - 2])
        xx, yy = np.meshgrid(sx[left:right].astype("f"), sy[top:bottom].astype("f"))
        extent = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
        band = np.clip(extent / 30, 0, 1)
        src = cv.GaussianBlur(pic, (3, 3), 0.55)
        region = np.s_[top:bottom, left:right]
        mosaic[region] += cv.remap(src, xx, yy, cv.INTER_LINEAR) * band[..., None]
        weight[region] += band
    if np.min(weight) <= 0:
        raise ValueError("Missing pixels in the NAIP mosaic")
    return mosaic / weight[..., None]


def chart(pic, terrain):
    e, n = corners()
    distant = cv.imread(str(terrain / "harbour.webp"))
    blue = distant[:, :, 0].astype("f") - distant[:, :, 2].astype("f")
    sea = np.clip((blue - 38) / 125, 0, 1)
    u, v = np.meshgrid(0.5 + np.arctan(e / 21000) / 2.56, 0.5 - np.arctan((n + 3000) / 21000) / 2.56)
    water = cv.remap(sea, *(z.astype("f") * len(sea) - 0.5 for z in (u, v)), cv.INTER_LINEAR)
    red, green, blue, nir = cv.split(pic)
    grey = 0.299 * red + 0.587 * green + 0.114 * blue
    # The green and near-infrared channels separate pier heads, boats
    # and breakwaters from the coarser water mask of the regional survey.
    ndwi = (green - nir) / np.maximum(green + nir, 1)
    # The two flight strips have different infrared gains. In both of
    # them the river is green relative to red, dark and locally smooth.
    level = np.clip((green - red - 7) / 12, 0, 1)
    smooth = np.clip((17 - np.abs(grey - cv.blur(grey, (5, 5)))) / 13, 0, 1)
    dark = np.clip((138 - red) / 49, 0, 1)
    index = np.maximum(0.55 + (ndwi - 0.23) * 5, 1.15 * level * smooth)
    index *= np.clip((ndwi + 0.21) * 9, 0, 1) * dark
    outer = cv.dilate(water, np.ones((17, 17), "B"))
    inner = cv.erode(water, np.ones((13, 13), "B"))
    sea = np.clip(outer * index + 0.19 * water + 0.88 * inner, 0, 1)
    sea = cv.medianBlur(sea, 3)
    # The 3D decks cast their own silhouettes. Follow the open channels
    # either side of the photographed road to uncover the water beneath.
    for x, y, angle, start, end in [
        (-201, -1388, -0.789, -225, 247),
        (305, -1255, -1.156, -245, 239),
        (1820, -512, -0.374, -225, 257),
        (3289, 4243, -0.498, -387, -171),
        (3289, 4243, -0.498, 93, 262),
    ]:
        s, c = np.sin(angle), np.cos(angle)
        centre = np.array([x, y - 3000])
        ends = centre + np.outer([start, end], [c, s])
        pixels = np.int32(np.rint(ends * np.array([1, -1]) / SCALE + np.array(SIZE) / 2 - 0.5))
        cv.line(sea, pixels[0], pixels[1], 1, 7)

    trees = np.clip(((nir - red) / np.maximum(nir + red, 1) - 0.08) * 2.44, 0, 1)
    detail = grey - cv.GaussianBlur(grey, (0, 0), 2.9)
    # Centre shadows and bare concrete around middle grey. Discard
    # most of the survey's frozen lighting and all offshore noise.
    detail = np.clip(124 + detail * 1.31 + 0.44 * (grey - 101), 20, 230)
    luma = detail * (1 - sea) + 108 * sea
    land = np.clip(111 - trees * 100 + sea * 144, 0, 255)
    return np.uint8(np.dstack((land, luma, luma)) + 0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("build/harbour"))
    parser.add_argument("--terrain", type=Path, default=Path("viewer/skyway/flight/terrain"))
    args = parser.parse_args()
    args.data.mkdir(parents=True, exist_ok=True)
    pixels = chart(aerial(args.data), args.terrain)
    dest = args.terrain / "quays.webp"
    Image.fromarray(pixels).save(dest, quality=70, method=5)
    print(dest, dest.stat().st_size)


if __name__ == "__main__":
    main()
