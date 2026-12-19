"""Cache FEMA/ORNL USA Structures in the approach region, EPSG:32618.

Fetches outlines, building type and published heights only. No addresses.
The ArcGIS layer, its attribution and CC BY 4.0 link are in docs/Terrain.txt.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import gzip
import json
import subprocess
import time
from urllib.parse import urlencode

URL = ('https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/'
       'USA_Structures_View/FeatureServer/0/query')
EAST, NORTH = 561700, 4506400


def fetch(root, i, j, distant=False):
    step = 4800 if distant else 1600
    x, y = EAST + step * i, NORTH + step * j
    key = "river" if distant else "structures"
    tile = root / f'{key}-{x}-{y}.json.gz'
    if tile.exists():
        return
    query = dict(where='1=1', geometry=f'{x},{y},{x+step},{y+step}',
                 geometryType='esriGeometryEnvelope', inSR=32618, outSR=32618,
                 returnGeometry='true', f='json', geometryPrecision=1,
                 outFields='OBJECTID,HEIGHT,OCC_CLS', orderByFields='OBJECTID')
    if distant:
        query.update(where="HEIGHT>=11 OR SQMETERS>=730",
                     outFields="OBJECTID,HEIGHT,OCC_CLS,STATE_FIPS")
    results = []
    while True:
        params = dict(query, resultOffset=len(results))
        for attempt in range(4):
            try:
                raw = subprocess.check_output([
                    'curl', '--compressed', '-fsSL', '--max-time', '42',
                    URL + '?' + urlencode(params, safe=',')])
                response = json.loads(raw)
                if 'features' not in response:
                    raise ValueError(response.get('error', 'No building data'))
                break
            except (subprocess.CalledProcessError, ValueError):
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
        page = response['features']
        if page and results and page[0]['attributes']['OBJECTID'] <= results[-1]['attributes']['OBJECTID']:
            raise ValueError('Incorrect pagination')
        results.extend(page)
        if not page or not response.get('exceededTransferLimit'):
            break
    raw = json.dumps(results, separators=(',', ':')).encode()
    tile.with_suffix('.tmp').write_bytes(gzip.compress(raw, 4, mtime=0))
    tile.with_suffix('.tmp').replace(tile)
    print(tile.name, len(results), flush=True)


def tiles():
    # Visit the nadir first. The outer districts bake into the light map.
    return sorted(((i, j) for i in range(-6, 6) for j in range(-6, 6)
                   if (i+.5)**2+(j+.5)**2 < 6.35**2),
                  key=lambda p: (p[0]+.5)**2+(p[1]+.5)**2)


def river():
    # The airport, Port Newark and the high-rises facing Manhattan.
    return sorted(((i, j) for i in range(-3, 5) for j in range(-3, 4)
                   if not (-1 <= i < 1 and -1 <= j < 1)),
                  key=lambda p: (p[0]-3)**2+(p[1]-.5)**2)


def wings(contour, rings, x, y, a, b, angle):
    """Fit the wings and open courtyards of large schools and warehouses."""
    import math
    import cv2 as cv
    import numpy as np

    dx = max(24, int(round(a / 4)))
    dy = max(5, int(round(b / 4)))
    rad = math.radians(angle)
    c, s = math.cos(rad), math.sin(rad)
    basis = np.array([[c, -s], [s, c]])
    size = np.array([a, b])
    mask = np.zeros((dy, dx), "B")

    def fit(ring):
        p = ((ring - [x, y]) @ basis) / size + 0.5
        return np.rint(16 * (p * [dx, dy] - 0.5)).astype("i")

    cv.fillPoly(mask, [fit(contour)], 1, shift=4)
    for hole in rings[1:]:
        cv.fillPoly(mask, [fit(np.array(hole)[:, :2] - [EAST, NORTH])], 0, shift=4)
    pieces = []
    limit = min(16, 3 + int(a * b / 1100))
    full = mask.sum()
    for _ in range(limit):
        # Largest rectangular patch in the remaining footprint.
        score, best = 0, None
        row = [0] * (dx + 1)
        for j, points in enumerate(mask.tolist()):
            stack = []
            for i, v in enumerate(points + [0]):
                row[i] = row[i] + 1 if v else 0
                first = i
                while stack and stack[-1][1] > row[i]:
                    first, height = stack.pop()
                    area = (i - first) * height
                    if area > score and i - first >= 2 and height >= 2:
                        score, best = area, (first, j + 1 - height, i, j + 1)
                if not stack or stack[-1][1] < row[i]:
                    stack.append((first, row[i]))
        if not best or score < 6:
            break
        left, top, right, bottom = best
        mask[top:bottom, left:right] = 0
        center = np.array([(left + right) / (2 * dx), (top + bottom) / (2 * dy)])
        cx, cy = basis @ ((center - 0.5) * size) + [x, y]
        pieces.append((cx, cy, a * (right - left) / dx, b * (bottom - top) / dy))
        if mask.sum() < full * 0.047:
            break
    return pieces


def footprints(root):
    """Metres from the near-map origin. Approximate roofs by oriented prisms."""
    import math
    import cv2 as cv
    import numpy as np

    seen = set()
    parts = []
    homes = []
    rng = np.random.default_rng(907)
    local = [root / f"structures-{EAST + 1600*i}-{NORTH + 1600*j}.json.gz"
             for i, j in sorted(tiles())]
    banks = [root / f"river-{EAST + 4800*i}-{NORTH + 4800*j}.json.gz"
             for i, j in river()]
    for path in local + banks:
        with gzip.open(path) as file:
            for lot in json.load(file):
                info = lot["attributes"]
                if info.get("STATE_FIPS", "34") != "34" or info["OBJECTID"] in seen:
                    continue
                seen.add(info["OBJECTID"])
                shape = lot["geometry"]["rings"][0]
                contour = (np.asarray(shape)[:, :2] - [EAST, NORTH]).astype("f")
                area = cv.contourArea(contour)
                if area < 52:
                    continue
                (x, y), (a, b), angle = cv.minAreaRect(contour)
                if a < b:
                    a, b = b, a
                    angle += 90
                radius = math.hypot(x, y)
                if b < 3.4 or a > 520 or radius > 26500 or max(abs(x), abs(y)) > 25000:
                    continue
                distant = radius > 9600
                if distant and (info["HEIGHT"] or 0) < 11 and area < 730:
                    continue
                # A footprint often includes a small porch or several wings.
                # Pull the bounding box back to the area occupied by the roof.
                k = max(0.56, math.sqrt(min(1.0, area / (a * b))))
                height = info["HEIGHT"] or 0
                pitched = info["OCC_CLS"] == "Residential" and a * b < 650
                if not 2.8 < height < 128:
                    height = rng.uniform(5.1, 8.6) if pitched else rng.uniform(5.0, 10.1)
                building = (x, y, a * k, b * k, angle % 180, height, pitched and height < 11)
                if not distant:
                    homes.append(building)
                if area > 670 and (k < (0.78 if distant else 0.976) or a > 249):
                    extra = wings(contour, lot["geometry"]["rings"], x, y, a, b, angle)
                    if extra:
                        for e, n, w, d in extra:
                            parts.append((e, n, w, d, angle % 180, height, 0))
                        continue
                parts.append(building)
    return np.array(homes, "f"), np.array(parts, "f")


def buildings(homes):
    import numpy as np

    x, y, a, b, angle, height, pitched = homes.T
    # Four u16 words per house, in 400 m cells for frustum rejection.
    # Metre positions, whole-metre spans and heights, 256 bearings.
    def span(size):
        return np.clip(np.rint(size), 3, 255)

    return np.column_stack((
        32768 + np.rint(x),
        32768 + np.rint(y),
        span(a) + 256 * span(b),
        np.rint(angle / 180 * 256) % 256 + 256 * np.rint(height) + 32768 * pitched,
    )).astype("<u2")


def compile_tiles(records):
    import numpy as np

    xy = (records[:, :2].astype("i") - 32768) // 400
    order = np.lexsort((records[:, 0], records[:, 1], xy[:, 1], xy[:, 0]))
    return records[order].astype("<u2")


def survey(root, dest):
    root.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as workers:
        for _ in workers.map(lambda offset: fetch(root, *offset), tiles()):
            pass
        for _ in workers.map(lambda offset: fetch(root, *offset, True), river()):
            pass
    homes, parts = footprints(root)
    records = compile_tiles(buildings(parts))
    records.tofile(dest / "boroughs.bin")
    print(len(homes), "local buildings,", len(records), "sections including the riverfront")
    return homes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    survey(args.cache, args.out)
