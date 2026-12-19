"""Rebuild the optional Chamonix buildings from IGN BD TOPO®.

Run with Python 3, OpenCV, pyproj and NumPy. The first run reads only
footprints and roof heights via Géoplateforme WFS and caches the result.
IGN maintains this layer. Review a new digest before replacing the survey.
See docs/Terrain.txt for the extraction date and Open Licence 2.0 terms.
"""

import argparse
import gzip
import hashlib
import json
import math
import struct
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import cv2 as cv
import numpy as np
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
TO_WGS = Transformer.from_crs(2154, 4326, always_xy=True).transform
URL = "https://data.geopf.fr/wfs/ows?"
# The WFS response includes volatile timestamps. Pin the sorted,
# quantized features instead of checking the raw JSON envelope.
DIGEST = "419a4faa1e2eeb33ae7fc8d47c678482f9c87907b2e6fa2c716cfe8adeac5dbb"


def fetch(cache):
    # The same Lambert-93 mosaic as sky_valley.py. Features crossing a
    # cell boundary can appear twice, so use IGN's stable keys to merge.
    buildings = {}
    for y in range(6530000, 6551000, 7000):
        for x in range(983000, 1004000, 7000):
            start = 0
            while True:
                file = cache / f"{x}-{y}-{start}.json.gz"
                if not file.exists():
                    query = dict(
                        SERVICE="WFS", REQUEST="GetFeature", VERSION="2.0.0",
                        TYPENAMES="BDTOPO_V3:batiment", SRSNAME="EPSG:2154",
                        BBOX=f"{x},{y},{x+7000},{y+7000},EPSG:2154",
                        COUNT=5000, STARTINDEX=start, OUTPUTFORMAT="application/json",
                        PROPERTYNAME="cleabs,hauteur,geometrie",
                    )
                    with urlopen(URL + urlencode(query), timeout=80) as source:
                        raw = source.read()
                    page = json.loads(raw)
                    file.write_bytes(gzip.compress(raw, 4))
                else:
                    page = json.loads(gzip.decompress(file.read_bytes()))
                seen = len(buildings)
                for f in page["features"]:
                    buildings[f["properties"]["cleabs"]] = f
                start += page["numberReturned"]
                print(file.name, start, "of", page["numberMatched"], flush=True)
                if start >= page["numberMatched"]:
                    break
                if not page["numberReturned"] or (start > 5000 and len(buildings) == seen):
                    raise ValueError(f"WFS page repeated or missing at {file.name}")
    return buildings


def box(feature):
    # Fit the principal footprint. Long sheds and sports grounds do not
    # receive chalet roofs. Reduce the box area for L-shaped footprints.
    geom = feature["geometry"]
    rings = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    loops = [np.array(poly[0])[:, :2] - [992000, 6543000] for poly in rings]
    points = max((loop.astype("f") for loop in loops), key=cv.contourArea)
    area = cv.contourArea(points)
    if not 44 <= area <= 6200:
        return
    (x, y), (a, b), angle = cv.minAreaRect(points)
    if b > a:
        a, b, angle = b, a, angle + 90
    if b < 4 or a > 124 or area < a*b*.36:
        return
    h = feature["properties"]["hauteur"]
    if h is None or h <= 0:
        h = 6.5
    scale = math.sqrt(min(1., area/(a*b)))
    # Correct Lambert-93 grid north with a pair of local control points.
    theta = math.radians(angle)
    lon, lat = TO_WGS([x+992000, x+992000+20*math.cos(theta)],
                      [y+6543000, y+6543000+20*math.sin(theta)])
    east = ((lon[0]-6)*3600-3113)*21.584
    north = ((lat[0]-47)*3600+4202)*30.875
    bearing = math.atan2((lat[1]-lat[0])*30.875, (lon[1]-lon[0])*21.584)
    # 8 bytes per instance. XY metres, side lengths in half metres,
    # height in quarter metres and ridge azimuth in half turns.
    return struct.pack("<hhBBBB", round(east), round(north), round(2*a*scale),
                       round(2*b*scale), round(4*min(42, max(2.5, h))),
                       round(bearing*256/math.pi) % 256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "build/ign-topo-74")
    parser.add_argument("--out", type=Path, default=ROOT / "viewer/skyway/flight/terrain")
    args = parser.parse_args()
    args.cache.mkdir(exist_ok=True, parents=True)
    args.out.mkdir(exist_ok=True, parents=True)
    features = fetch(args.cache)
    records = (box(features[key]) for key in sorted(features))
    data = b"".join(tile for tile in records if tile)
    digest = hashlib.sha256(data).hexdigest()
    if digest != DIGEST:
        raise ValueError(f"Chamonix survey changed. Check the source before updating DIGEST. Got {digest}")
    (args.out / "chalets.bin").write_bytes(data)
    print(len(data)//8, "buildings", digest)


if __name__ == "__main__":
    main()
