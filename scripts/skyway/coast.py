"""Rebuild New York Harbor and New Jersey scenery. Sources and credits in docs/Terrain.txt.

Requires Python 3.11+, numpy, opencv-python-headless, pyproj, rasterio, pillow,
pyshp 3+, shapely 2.1+, curl and a C++17 compiler. The downloads are cached.
The viewer needs only the finished binary and WebP files.
"""

import argparse
import csv
import json
import math
import os
import struct
import subprocess
import tempfile
from itertools import pairwise
from pathlib import Path

import cv2 as cv
import numpy as np
import rasterio
import shapefile
import shapely
from coast_homes import survey
from coast_sources import sources
from coast_trees import check, tree_cover
from PIL import Image
from pyproj import Transformer
from shapely.geometry import shape

# EPSG:32618, origin in the harbour. The arctangent projection keeps a high
# density of samples over the bridges, while the suburbs fade into the haze.
ORIGIN = np.array([585000, 4508000])
SCALE = 21000.0
SPAN = 2.56
SIZE = 4096
utm = Transformer.from_crs(4326, 32618, always_xy=True)
LOOK = np.array([561700, 4506400])
RADIUS = 8000.0
ANGLE = 2.30


def pixels(e, n, size=SIZE):
    return (
        (np.arctan((e - ORIGIN[0]) / SCALE) / SPAN + 0.5) * size - 0.5,
        (0.5 - np.arctan((n - ORIGIN[1]) / SCALE) / SPAN) * size - 0.5,
    )


def terrain(data):
    # Remap each scene independently. Overlap is sampled on the same UTM
    # grid. Supersample narrow rivers and use area averages for distant land.
    n = SIZE * 2
    grid = SCALE * np.tan(((np.arange(n) + 0.5) / n - 0.5) * SPAN)
    colour = np.zeros((n, n, 3), "uint8")
    water = np.zeros((n, n), "uint8")
    for tile in ["18TWK", "18TXK", "18TWL", "18TXL"]:
        for layer in ["TCI", "SCL"]:
            with rasterio.open(data / f"{tile}-{layer}.tif") as ds:
                assert ds.crs.to_epsg() == 32618
                u = (grid + ORIGIN[0] - ds.bounds.left) / ds.res[0] - 0.5
                v = (grid + ds.bounds.top - ORIGIN[1]) / ds.res[1] - 0.5
                i, j = np.searchsorted(u, [0, ds.width - 1])
                k, l = np.searchsorted(v, [0, ds.height - 1])
                src = ds.read()
                if layer == "SCL":
                    src = np.uint8(src[0] == 6) * 255
                    dst = water
                else:
                    src = cv.GaussianBlur(src.transpose(1, 2, 0), (3, 3), 0.61)
                    dst = colour
                xx, yy = np.meshgrid(u[i:j].astype("f"), v[k:l].astype("f"))
                dst[k:l, i:j] = cv.remap(src, xx, yy, cv.INTER_LINEAR)
                del xx, yy, src
        print(tile, flush=True)

    def reduce(x):
        return cv.resize(x, (SIZE, SIZE), interpolation=cv.INTER_AREA)

    rgb, wet = reduce(colour), reduce(water)
    del colour, water
    # Cloud shadows in the classification layer also include individual
    # dark roofs. Preserve canals, but reject tiny isolated water pixels.
    wet = cv.medianBlur(wet, 3)
    wet = np.minimum(wet, cv.blur(wet, (9, 9)).astype("f") * 3).astype("uint8")
    return rgb, wet


def network(data, paths):
    # Rasterise carriageways at twice the chart resolution. Source records
    # can include multiple disconnected strips belonging to the same road.
    s = SIZE * 2
    matrix = np.zeros((s, s), "uint8")
    rng = np.random.default_rng(375801)
    buckets = {1: [], 2: [], 3: [], 4: []}
    near = {i: [] for i in buckets}
    for path in paths:
        with shapefile.Reader(str(path)) as roads:
            parts, classes = [], []
            for item in roads.iterShapeRecords(fields=["MTFCC", "FULLNAME"]):
                geom, attr = item.shape, item.record
                kind = {"S1100": 4, "S1200": 3, "S1400": 1, "S1630": 2, "S1640": 2, "S1780": 1}.get(
                    attr.MTFCC
                )
                if not kind or "Tunnel" in (attr.FULLNAME or ""):
                    continue
                ends = list(geom.parts) + [len(geom.points)]
                for a, b in pairwise(ends):
                    if b - a > 1:
                        parts.append(geom.points[a:b])
                        classes.append(kind)
            if not parts:
                continue
            lon, lat = np.array([p for part in parts for p in part]).T
            e, n = utm.transform(lon, lat)
            local = np.rint(np.stack((e - LOOK[0], n - LOOK[1]), axis=1) * 16).astype("i")
            x, y = pixels(e, n, s)
            points = np.rint(np.stack((x, y), axis=1) * 16).astype("i")
            start = 0
            for part, kind in zip(parts, classes):
                end = start + len(part)
                buckets[kind].append(points[start:end])
                if max(abs(local[start])) < 18400 * 16:
                    near[kind].append(local[start:end])
                start = end
    print("Local roads, ramps, secondary, primary", *map(len, buckets.values()), flush=True)
    for k, (width, lo, hi) in enumerate(
        [(1, 30, 154), (1, 70, 202), (2, 107, 223), (2, 180, 255)], 1
    ):
        for line, level in zip(buckets[k], rng.integers(lo, hi + 1, len(buckets[k]))):
            cv.polylines(matrix, [line], False, int(level), width, cv.LINE_AA, shift=4)
    for row in csv.DictReader((data / "runways.csv").read_text().splitlines()):
        if (
            row["airport_ident"] not in {"KJFK", "KEWR", "KLGA", "KTEB", "KHPN", "KMMU", "KFRG"}
            or row["closed"] == "1"
        ):
            continue

        def end(side, row=row):
            return np.array(
                utm.transform(
                    float(row[side + "_longitude_deg"]), float(row[side + "_latitude_deg"])
                )
            )

        a, b = end("le"), end("he")
        normal = (b - a) / np.linalg.norm(b - a)
        edge = normal[::-1] * [31, -31]

        def point(p):
            return tuple(np.rint(pixels(*p, s)).astype("i"))

        cv.line(matrix, point(a), point(b), 0, 11)
        for side in (-1, 1):
            cv.line(matrix, point(a + side * edge), point(b + side * edge), 238, 1, cv.LINE_AA)
        for side, threshold in ((-1, a), (1, b)):
            cv.line(
                matrix, point(threshold), point(threshold + side * normal * 376), 255, 2, cv.LINE_AA
            )
    return cv.resize(matrix, (SIZE, SIZE), interpolation=cv.INTER_AREA), near


def skyline(data, dest):
    """Metres relative to the chart, angle in milliradians, scale in 1/256."""
    towers = json.loads((data / "towers.json").read_text())
    shapes = shapely.transform(
        np.array([shape(i["the_geom"]) for i in towers]), utm.transform, interleaved=False
    )
    # The observer is west of Manhattan. Draw near blocks first, to prevent
    # a distant building from showing through a closer, cloud-veiled one.
    blocks = []
    details = np.random.default_rng(83)
    rng = np.random.default_rng(433)
    for record, lot in zip(towers, shapes):
        h = float(record["height_roof"]) * 0.3048
        points = np.array(lot.minimum_rotated_rectangle.exterior.coords)[:4]
        x, y = np.mean(points, axis=0) - ORIGIN
        edges = np.diff(points, axis=0)
        w, d = np.linalg.norm(edges[:2], axis=1)
        if min(w, d) < 3 or max(abs(x), abs(y)) > 32000 or not 24 < h < 600:
            continue
        angle = math.atan2(*edges[0, ::-1])
        if w < d:
            w, d, angle = d, w, angle + math.pi / 2
        angle %= math.pi
        # The footprint includes lower retail floors and annexes. Recover
        # an approximate central shaft instead of extruding the entire lot.
        width = min(w, math.sqrt(lot.area * 1.6), 85.0)
        depth = min(d, lot.area / width, 65.0)

        def segment(z0, z1, a, b, k=1.0, kind=0, *, x=x, y=y, angle=angle):
            if round(z1) <= round(z0):
                return
            values = [x, y, a, b, z0, z1, angle * 1000, max(1, round(k * 256)) + kind * 512]
            blocks.append((math.hypot(x + 23300, y), struct.pack("<8h", *map(round, values))))

        code = str(record["bin"])
        if code == "1088469":  # One World Trade Center
            segment(0, 58, 62, 62)
            segment(58, h, 63, 63, 0.68, 1)
            segment(h, 446, 26, 26, 0.76, 1)
            segment(446, 541, 8, 8, 0.50, 2)
        elif code == "1015862":  # Empire State Building
            for z0, z1, a, b in [
                (0, 80, 123, 54),
                (80, 240, 74, 45),
                (240, 305, 56, 40),
                (305, 336, 37, 29),
                (336, 370, 23, 19),
                (370, 381, 12, 12),
            ]:
                segment(z0, z1, a, b, 0.94, 1 if z0 >= 305 else 0)
            segment(381, 443, 7, 7, 0.6, 2)
        elif code in ("1090180", "1023728", "1035787", "1088817"):
            # Slender towers on 57th Street, above wider street frontages.
            a, b = {
                "1090180": (46, 27),
                "1023728": (23, 18),
                "1035787": (19, 10),
                "1088817": (31, 30),
            }[code]
            segment(0, 42, width, depth)
            segment(42, h, a, b, 0.67 if code == "1023728" else 1.0, 1)
        else:
            width *= rng.uniform(0.72, 0.99)
            depth *= rng.uniform(0.82, 1.0)
            if h < 146:
                if h > 67 and details.random() < 0.53:
                    # Small service roofs catch the high sun. Reserve the
                    # reported top elevation when adding an upper level.
                    cap = min(h * 0.06, 5)
                    segment(0, h - cap, width, depth)
                    segment(h - cap, h, width * 0.57, depth * 0.42)
                else:
                    segment(0, h, width, depth)
                continue
            ratio = rng.uniform(0.68, 0.85)
            upper = rng.uniform(0.66, 0.93)
            lit = int(h > 239 or rng.random() > 0.8)
            segment(0, h * ratio, width, depth)
            segment(h * ratio, h, width * upper, depth * upper, 0.93 if lit else 1.0, lit)
    path = dest / "skyline.bin"
    path.write_bytes(b"".join(block for _, block in sorted(blocks)))
    records = np.fromfile(path, "<i2").reshape(-1, 8)
    print(
        "Buildings",
        np.count_nonzero(records[:, 4] == 0),
        "sections",
        len(blocks),
        "bytes",
        path.stat().st_size,
    )


def blur(a, r):
    return cv.GaussianBlur(a, (0, 0), r)


def aerial(rgb, wet, side=2560):
    # Desaturate the shadows, preserve field colour and recover the small
    # scale contrast lost in reduction. Use blue excess as a water mask.
    earth = cv.resize(rgb, (side, side), interpolation=cv.INTER_AREA).astype("f")
    mask = cv.resize(wet, (side, side), interpolation=cv.INTER_AREA).astype("f")[:, :, None] / 255
    earth += (earth - blur(earth, 1.23)) * 0.6
    earth += (blur(earth, 1.23) - blur(earth, 7.5)) * 0.23
    earth = np.clip(earth, 7, 239)
    earth[:, :, 2] = np.minimum(earth[:, :, 2], earth[:, :, 0] + 25)
    water = np.array([4, 64, 207], dtype="f") + 0.44 * earth[:, :, :1]
    return np.clip(0.5 + earth + (water - earth) * mask, 0, 255).astype("B")


def lights(rgb, wet, roads):
    rng = np.random.default_rng(1974)
    h, w = wet.shape

    def rand(sz=w):
        v = rng.random((sz, sz), dtype="f")
        return v if sz == w else cv.resize(v, (w, h), interpolation=cv.INTER_CUBIC)

    cells = SCALE * np.tan(((np.arange(w, dtype="f") + 0.5) / w - 0.5) * SPAN)
    e = cells[None, :] / 1000
    n = -cells[:, None] / 1000
    water = wet.astype("f") / 255
    q = roads.astype("f") / 255

    # Do not light the Lincoln or Holland tunnels under the Hudson, or
    # the Battery and Queens–Midtown tubes. Bridges stay lit.
    def tunnel(lon, lat, radius):
        x, y = (utm.transform(lon, lat) - ORIGIN) / 1000
        q[((e - x) ** 2 + (n - y) ** 2 < radius**2) & (water > 0.28)] = 0

    tunnel(-74.0133, 40.765, 1.65)
    tunnel(-74.0233, 40.727, 1.46)
    tunnel(-74.015, 40.686, 1.27)
    tunnel(-73.968, 40.744, 0.75)
    urban = np.clip((rgb[:, :, 0].astype("f") - 39) / 92, 0, 1.6) * (1 - water)
    industry = np.clip((rgb[:, :, 0].astype("f") - 123) / 109, 0, 1) * (1 - water)
    built = blur(urban, 5)
    # Distant samples intercept more than one street or lamp.
    attenuation = np.maximum(0.25, 1 / np.sqrt(1 + (e * e + n * n) / 245))
    # Warm street lights and expressways with gaps between the fixtures.
    per_lamp = 0.24 + 1.53 * rand() ** 1.8
    avenue = (0.76 + rand(768) * 0.92) * (0.67 + rand(242) * 0.64)
    bulbs = ((0.024 + q) ** 0.91 - 0.024**0.91) * per_lamp * avenue
    bulbs *= 0.32 + 1.15 * np.minimum(1, built + 0.26) + 0.33 * water
    # Offices and homes. The densest concentrations of offices are in
    # Midtown and the Financial District. Loading yards are cooler.
    grid = np.exp(-((0.89 * e - 0.45 * n + 1.0) ** 2) * 0.65 - (n - 4.1) ** 2 * 0.093)
    grid += np.exp(-((e + 1.3) ** 2 + (n + 0.74) ** 2) * 0.79)
    windows = (urban * 0.185 + industry * 0.71) * rand() ** 3.8
    energy = (windows + bulbs) * (0.8 + 0.41 * grid) + grid * urban * rand() ** 3 * 0.62
    # Between the close-up and Manhattan, a texel can span a road but
    # only a fraction of a lamp interval. Keep the missed intervals dark,
    # particularly where the turnpike crosses the open marshes.
    west = np.clip((-e - 2.45) / 4.65, 0, 1)
    gap = np.clip((per_lamp - 0.41) * 1.66, 0.064, 1)
    street = np.minimum(bulbs * (0.53 + 0.07 * built) * gap, 1.34)
    homes = np.minimum(urban, 0.86) * np.random.default_rng(69249).random((w, w), dtype="f") ** 4.35 * 0.52
    energy += west * (street - bulbs + homes)
    energy *= attenuation
    # Small pools of scattered light, a handful of boats at anchor.
    energy += 0.134 * blur(energy, 1.2) + 0.052 * blur(energy, 6.0)
    energy += (rand() > 0.99994) * water * (0.14 + 0.68 * rand())
    return np.uint8(np.clip(255 * np.log1p(energy * 4.2) / 1.82 + 0.5, 0, 255))


def foothills(data, side):
    # USGS 3DEP 1 arc-second elevations. The tiles include a six-pixel
    # apron. Project the WGS84 grid into the underlying NAD83 coordinates.
    coord = SCALE * np.tan(((np.arange(side) + 0.5) / side - 0.5) * SPAN)
    e, n = np.meshgrid(coord + ORIGIN[0], ORIGIN[1] - coord)
    lon, lat = Transformer.from_crs(32618, 4269, always_xy=True).transform(e, n)
    dem = np.zeros((side, side), "f")
    total = np.zeros((side, side), "B")
    for key in ["n41w075", "n41w074", "n42w075", "n42w074"]:
        with rasterio.open(data / f"USGS_1_{key}.tif") as ds:
            assert ds.crs.to_epsg() == 4269
            u = ((lon - ds.bounds.left) / ds.res[0] - 0.5).astype("f")
            v = ((ds.bounds.top - lat) / ds.res[1] - 0.5).astype("f")
            valid = (u >= 0) & (u < ds.width - 1) & (v >= 0) & (v < ds.height - 1)
            total[valid] = 1
            r = cv.remap(np.clip(ds.read(1), 0, 1000), u, v, cv.INTER_LINEAR)
            dem[valid] = r[valid]
    assert np.min(total[np.abs(coord) < 65000, :][:, np.abs(coord) < 65000])
    dem = blur(dem, 1.3)
    # Low, inland ridges are illuminated from the south-east. Smooth the
    # profile used for ray displacement over several hundred metres to avoid
    # tearing along a steep escarpment when viewed edge-on.
    dzdy, dzdx = np.gradient(dem, coord, coord)
    slope = dzdy * 0.79 + dzdx * 0.61
    contrast = np.clip(1.0 - 1.65 * slope + (dem - blur(dem, 5)) * 0.011, 0.62, 1.37)
    form = blur(dem, 4)
    form *= np.clip((form - 15) / 42, 0, 1)
    return contrast, np.uint8(np.clip(96.5 + form * 0.25, 96, 255))


def skyline_shadow(data, side):
    # Diffuse ambient occlusion below the taller blocks. The actual
    # facades and window lights use the moving sun in the vertex pass.
    shade = np.zeros((side, side), "uint8")
    for x, y, w, d, z0, z1, a, flags in np.fromfile(data / "skyline.bin", "<i2").reshape((-1, 8)):
        if z0 > 0 or w < 5 or z1 < 46:
            continue
        vector = math.sqrt(float(w) * d)

        def loc(s, x=x, y=y):
            e = x + ORIGIN[0] - 0.42 * s
            n = y + ORIGIN[1] + 0.62 * s
            return tuple(np.rint(pixels(e, n, side)).astype("i"))

        cv.line(
            shade,
            loc(0),
            loc(z1),
            round(255 * min(0.88, z1 / 202)),
            max(1, round(vector / 16)),
            cv.LINE_AA,
        )
    return blur(shade.astype("f") / 255, 1.16)


def relief(data, rgbs, wet, dest, side=2560):
    col = aerial(rgbs, wet, side).astype("f")
    grades, levels = foothills(data, side)
    ao = skyline_shadow(dest, side)
    # Preserve the blue water mask and temper glaring roofs. No need for
    # another sampler at runtime. The alpha byte stores the smoothed DEM.
    col *= np.expand_dims(grades * (1.0 - ao * 0.66), 2)
    result = np.dstack((np.uint8(np.clip(col + 0.5, 1, 255)), levels))

    Image.fromarray(result).save(dest / "harbour.webp", quality=77, method=5)


def township(data, keys, dest, size=3840):
    # Mosaic the 2.4m luminance overviews in UTM zone 18N. Round metre
    # differences between NAD83 and WGS84 are smaller than a sample.
    grid = RADIUS * np.tan(((np.arange(2 * size) + 0.5) / (2 * size) - 0.5) * ANGLE)
    coords = grid + LOOK[0], LOOK[1] - grid
    mosaic = np.zeros((2 * size, 2 * size), "uint8")
    vegetation = np.zeros_like(mosaic)
    for key in keys:
        with np.load(data / (key + ".npz")) as file:
            left, bottom, right, top = file["bounds"]
            im = file["img"]
        xs = (coords[0] - left) * (im.shape[1] / (right - left)) - 0.5
        ys = (top - coords[1]) * (im.shape[0] / (top - bottom)) - 0.5
        i, j = np.searchsorted(xs, [1, im.shape[1] - 1])
        k, l = np.searchsorted(ys, [1, im.shape[0] - 1])
        if i >= j or k >= l:
            continue
        uv = np.meshgrid(xs[i:j].astype("f"), ys[k:l].astype("f"))
        part = cv.remap(im, *uv, cv.INTER_CUBIC)
        valid = part > 3
        mosaic[k:l, i:j][valid] = part[valid]
        if (data / (key + ".ndvi")).exists():
            vegetation[k:l, i:j][valid] = tree_cover(data, key, im, uv)[valid]
    avg = cv.resize(mosaic, (size, size), interpolation=cv.INTER_AREA)
    cells = grid[::2].astype("f")
    radial = np.sqrt(cells[None, :] ** 2 + cells[:, None] ** 2)

    if np.any((avg == 0) & (radial < 14500)):
        raise ValueError("Unexpected gaps in the aerial mosaic")
    lum = avg.astype("f")

    def lowpass(r):
        return blur(lum, r)

    # Remove the soft colour contribution already provided by the wider
    # scene. Enlarge local contrast to preserve the relief after mipmapping.
    detail = lum - lowpass(3.88)
    detail += 0.61 * (lum - lowpass(0.92))
    detail += (lum - 107) * 0.16
    strength = np.clip((16000 - radial) / 2250.0, 0.0, 1.0)
    strength *= np.clip((lowpass(4.5) - 8.0) * 0.039, 0.0, 1.0)
    detail = np.clip(128.5 + detail * 1.22 * strength, 0, 255).astype("B")

    # The green channel carries the high-frequency detail through chroma
    # subsampling. Vegetation (red) can be filtered at a wider footprint.
    cover = cv.resize(vegetation, (size, size), interpolation=cv.INTER_AREA)
    cover = np.uint8(cover * np.clip((9500.0 - radial) / 1100, 0, 1))
    pack = cv.merge([cover, detail, detail])
    pack = cv.resize(pack, (3328, 3328), interpolation=cv.INTER_AREA)
    Image.fromarray(pack).save(dest / "canopy.webp", quality=62, method=5)
    return avg, cover


def streetlights(data, buckets, overview, cover, homes, dest, size=3584):
    """Project individual sources. Don't trace paths as luminous lines."""
    rng = np.random.default_rng(69249)
    field = np.zeros((size, size), "f")
    colours = np.zeros_like(field)
    trees = cv.resize(cover, (size, size), interpolation=cv.INTER_AREA) / 255.0
    residential = cv.resize(rng.random((64, 64), dtype="f"), (size, size), interpolation=cv.INTER_CUBIC)
    lamp_type = cv.resize(rng.random((114, 114), dtype="f"), (size, size), interpolation=cv.INTER_CUBIC)

    def locate(pts):
        uv = (np.arctan(pts / RADIUS) / ANGLE * [1, -1] + 0.5) * size - 0.5
        uv = np.clip(uv, 0.0, size - 1.0001)
        return uv, tuple(np.rint(uv[:, ::-1]).astype("i").T)

    def illuminate(uv, level, white):
        base = uv.astype("i")
        t = uv - base
        for du in (0, 1):
            for dv in (0, 1):
                power = level * (1 - abs(t[:, 0] - du)) * (1 - abs(t[:, 1] - dv))
                coords = (base[:, 1] + dv, base[:, 0] + du)
                np.add.at(field, coords, power)
                np.add.at(colours, coords, power * white)

    for k in range(1, 5):
        intensity = (0.395, 0.49, 0.81, 0.96)[k - 1]
        spacing = (53.0, 55.0, 42.0, 46.0)[k - 1]
        parts = buckets[k]
        start = np.vstack([v[:-1] for v in parts]).astype("f") / 16
        end = np.vstack([v[1:] for v in parts]).astype("f") / 16
        vec = end - start
        length = np.linalg.norm(vec, axis=1)
        lengths = np.cumsum(length, dtype="d")
        count = int(lengths[-1] / spacing)
        offsets = np.arange(count) * spacing + rng.uniform(0, spacing * 0.43, count)
        ix = np.searchsorted(lengths, offsets)
        unit = vec[ix] / np.maximum(0.001, length[ix])[:, None]
        side = (np.where(rng.random(count) < 0.5, -1.0, 1.0) * (3 + 0.98 * k))[:, None]
        pts = end[ix] - unit * (lengths[ix] - offsets)[:, None] + side * unit[:, ::-1] * [1, -1]
        uv, pick = locate(pts)
        district = np.clip(residential[pick], 0, 1)
        duty = (0.22, 0.28, 0.51, 0.67)[k - 1] + district * (0.71 - 0.092 * k)
        level = (rng.random(count) < duty) * (0.42 + 1.62 * rng.random(count) ** 2)
        level *= 1 - trees[pick] * 0.81
        white = np.clip((lamp_type[pick] - 0.39) * 1.31 + rng.normal(0, 0.12, count), 0, 1)
        illuminate(uv, level * intensity, white)
        print(k, len(parts), count, flush=True)

    # Restore the three Newark runways on the local light map. Their
    # edge lights use discrete positions rather than solid glowing lines.
    for row in csv.DictReader((data / "runways.csv").read_text().splitlines()):
        if row["airport_ident"] != "KEWR" or row["closed"] == "1" or row["lighted"] != "1":
            continue
        def end(side):
            return np.array(utm.transform(float(row[side + "_longitude_deg"]),
                                          float(row[side + "_latitude_deg"]))) - LOOK

        a, b = end("le"), end("he")
        direction = (b-a) / np.linalg.norm(b-a)
        edge = direction[::-1] * [1, -1] * (float(row["width_ft"]) * 0.1524)
        line = np.linspace(a, b, 1 + round(np.linalg.norm(b-a) / 58))
        for sign in (-1, 1):
            illuminate(locate(line + sign * edge)[0], 1.16, 0.81)
        for sign, p in ((-1, a), (1, b)):
            approach = p + sign * np.arange(30, 416, 30)[:, None] * direction
            illuminate(locate(approach)[0], 1.45, 0.55)

    # A porch or a small shop front, well off the street centreline.
    # Preserve darkness on most parcels. A few industrial yards are bright.
    x, y, a, b, angle, _, pitched = homes.T
    normal = np.stack([np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))], 1)
    chosen = np.where(rng.random(len(homes)) > 0.5, 1, -1)
    pts = np.stack([x, y], 1) + normal * (chosen * (a / 2 + 2.4))[:, None]
    uv, pick = locate(pts)
    yard = np.clip((a * b - 235) / 830, 0, 1)
    bright = (0.069 + 0.456 * rng.random(len(pts))**3) * (1 + 1.94 * yard)
    level = (rng.random(len(pts)) < 0.47 + 0.37 * yard) * bright
    level *= 1 - trees[pick] * 0.74
    white = np.clip(rng.random(len(pts))**2 * 0.59 + 0.405 * (1 - pitched), 0, 1)
    illuminate(uv, level, white)

    built = cv.resize(overview, (size, size), interpolation=cv.INTER_AREA).astype("f")
    roofs = np.clip((built - 119) / 104, 0, 1)
    yard = roofs * rng.random(field.shape, dtype="f") ** 5.1 * 0.58
    field += yard
    colours += yard * 0.566
    # A narrow core in each lamp, with the wider spill falling on the
    # other side of a road or reflecting from the cloud ceiling.
    energy = 1.86 * field + 0.77 * blur(field, 0.78) + 0.41 * blur(field, 2.0)
    axis = RADIUS * np.tan(((np.arange(size, dtype="f") + 0.5) / size - 0.5) * ANGLE)
    reach = np.hypot(axis[None, :], axis[:, None])
    energy *= np.clip((16100.0 - reach) / 2100.0, 0.0, 1.0)
    energy /= 1.0 + reach**2 / 76000000
    power = np.uint8(np.clip(255 * np.log1p(energy * 4.2) / 1.82 + 0.5, 0, 255))
    white = (blur(colours, 1.64) + 0.014) / (blur(field, 1.64) + 0.046)
    hue = np.uint8(np.clip(white * 255 + 0.5, 0, 255))
    Image.fromarray(cv.merge([hue, power, power])).save(dest / "porches.webp", quality=73, method=5)


def cloud_deck(dest, threads):
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "cloud-deck"
        raw = Path(tmp) / "lighting.raw"
        subprocess.run(
            [
                os.environ.get("CXX", "c++"),
                "-std=c++17",
                "-O3",
                "-ffast-math",
                "-march=native",
                "-pthread",
                Path(__file__).with_suffix(".cpp"),
                "-o",
                binary,
            ],
            check=True,
        )
        subprocess.run([binary, "4096", "6", str(threads), raw], check=True)
        light = np.fromfile(raw, dtype="=f4").reshape((1024, 4096, 3))
        if not np.isfinite(light).all():
            raise ValueError("Non-finite cloud lighting")
        image = np.clip(light * 255 + 0.5, 0, 255).astype("B")
        Image.fromarray(image).save(dest / "cloud-deck.webp", quality=95, method=5)


def main():
    root = Path(__file__).resolve().parents[2]
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=root / "build/coast")
    cli.add_argument("--out", type=Path, default=root / "viewer/skyway/flight/terrain")
    cli.add_argument(
        "--threads", type=int, default=min(8, os.cpu_count() or 1), choices=range(1, 17)
    )
    args = cli.parse_args()
    cv.setNumThreads(min(4, args.threads))
    data = args.cache / "data"
    keys, paths = sources(data)
    dest = args.out
    dest.mkdir(exist_ok=True, parents=True)
    skyline(data, dest)
    rgb, wet = terrain(data)
    relief(data, rgb, wet, dest)
    roads, local = network(data, paths)
    Image.fromarray(lights(rgb, wet, roads)).save(dest / "streets.webp", quality=72, method=5)
    check(data, keys)
    homes = survey(args.cache / "districts", dest)
    overview, cover = township(data, keys, dest)
    streetlights(data, local, overview, cover, homes, dest)
    cloud_deck(dest, args.threads)


if __name__ == "__main__":
    main()
