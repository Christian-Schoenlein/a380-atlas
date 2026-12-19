"""Sample the local streets under the flight path.

Use the same TIGER/Line snapshot and environment as coast_traffic.py.
Only the alignments are surveyed. Pavement, parking and trees are drawn
in the viewer. No user positions, map server or online routing.
"""

import argparse
from itertools import pairwise
from pathlib import Path

import numpy as np
import shapefile
import shapely
from coast import LOOK, utm
from coast_traffic import county_files

RADIUS = 10600


def blocks(files):
    # Crop while reading. Arterials and ramps already have a separate,
    # animated surface and paths and trails should stay unpaved.
    segments = []
    limit = shapely.Point(0, 0).buffer(RADIUS, quad_segs=48)
    for county in files:
        with shapefile.Reader(str(county)) as reader:
            for item in reader.iterShapeRecords(
                fields=["MTFCC", "FULLNAME"], bbox=(-74.44, 40.59, -74.12, 40.85)
            ):
                geo, attr = item.shape, item.record
                if attr.MTFCC != "S1400" or "Tunnel" in (attr.FULLNAME or ""):
                    continue
                for a, b in pairwise([*geo.parts, len(geo.points)]):
                    if b - a < 2:
                        continue
                    coords = np.array(utm.transform(*zip(*geo.points[a:b]))).T - LOOK
                    shape = shapely.LineString(coords).intersection(limit)
                    if shape.length > 2:
                        segments.append(shape)
    # Dissolve shared alignments, split again at junctions. Keep the
    # midpoint error under a metre and follow the elevation every 74 m.
    streets = shapely.line_merge(shapely.union_all(segments))
    lines = shapely.get_parts(streets)
    lines = shapely.segmentize(shapely.simplify(lines, 0.79), 74)
    points, indices = shapely.get_coordinates(lines, return_index=True)
    valid = np.diff(indices) == 0
    pairs = np.column_stack((points[:-1], points[1:]))[valid]
    pairs = np.rint(pairs * 2).astype("<i2")
    span = np.linalg.norm(pairs[:, 2:] - pairs[:, :2], axis=1) * 0.5
    pairs = pairs[span > 1]
    print(
        len(lines),
        "streets,",
        round(span[span > 1].sum() * 0.001, 1),
        "km,",
        len(pairs),
        "segments",
    )
    # Keep nearby streets together so the viewer can skip whole areas.
    # A row spans 768 metres. Coordinates are stored in half-metres.
    mid = pairs[:, :2].astype("i4") + pairs[:, 2:]
    bins = mid // (4 * 768)
    return pairs[np.lexsort((bins[:, 0], bins[:, 1]))]


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=root / "build/coast")
    parser.add_argument("--out", type=Path, default=root / "viewer/skyway/flight/terrain")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    pairs = blocks(county_files(args.cache / "data"))
    pairs.tofile(args.out / "blocks.bin")
    print(pairs.nbytes, "bytes")
