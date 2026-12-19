"""Sample New Jersey TIGER/Line highway paths for the road surface and traffic.

Same Python environment, source checksums and data cache as coast.py. No
imagery is needed to build this layer. Road centrelines are surveyed data.
Traffic direction, speed and density are visual approximations.
"""

import argparse
import hashlib
import subprocess
from itertools import pairwise
from pathlib import Path

import numpy as np
import shapefile
import shapely
from coast import LOOK, utm
from coast_sources import source

COUNTIES = (34003, 34013, 34017, 34023, 34027, 34031, 34035, 34039)
STEP = 30  # metres, almost constant arc length for interpolation on the GPU


def county_files(cache):
    cache.mkdir(exist_ok=True, parents=True)
    records = Path(__file__).with_name("coast.sha256").read_text().splitlines()
    expected = {name: digest for digest, name in (entry.split() for entry in records)}
    for county in COUNTIES:
        name = f"tl_2025_{county}_roads.zip"
        path = cache / name
        if path.exists():
            payload = path.read_bytes()
        else:
            payload = subprocess.check_output(
                ["curl", "-fsSL", "--retry", "2", "--max-time", "90", source(name)]
            )
        if hashlib.sha256(payload).hexdigest() != expected[name]:
            raise ValueError(f"{name} does not match the coast.py snapshot")
        if not path.exists():
            path.write_bytes(payload)
        yield path


def roads(paths):
    bucket = {"S1100": [], "S1200": [], "S1630": []}
    extent = shapely.Point(0, 0).buffer(14400, quad_segs=48)
    for county in paths:
        with shapefile.Reader(str(county)) as reader:
            for item in reader.iterShapeRecords(fields=["MTFCC", "FULLNAME"]):
                geometry, attr = item.shape, item.record
                if attr.MTFCC not in bucket or "Tunnel" in (attr.FULLNAME or ""):
                    continue
                for a, b in pairwise([*geometry.parts, len(geometry.points)]):
                    if b - a < 2:
                        continue
                    coords = np.array(utm.transform(*zip(*geometry.points[a:b]))).T - LOOK
                    path = shapely.LineString(coords).intersection(extent)
                    if path.length:
                        bucket[attr.MTFCC].append(path)

    # A stretch may be filed under several highway names. Dissolve aliases
    # and join county seams before sampling. Keep the two classes separate
    # so passing over an arterial cannot turn a freeway into a junction.
    for kind, lines in bucket.items():
        routes = shapely.line_merge(shapely.union_all(lines))
        tracks = []
        for line in shapely.get_parts(routes):
            if line.length >= (78 if kind == 'S1630' else 480):
                d = np.linspace(0, line.length, 1 + round(line.length / STEP))
                track = shapely.get_coordinates(shapely.line_interpolate_point(line, d))
                tracks.append(np.rint(track).astype("<i2"))
        yield tracks


def carriageways(tracks):
    # TIGER roads have no travel direction. On divided highways, infer
    # right-hand traffic from which side the parallel carriageway lies.
    # Count both express and local lanes across broad medians. Keep a
    # single centreline for both directions on an undivided road.
    lengths = [len(t) - 1 for t in tracks]
    route = np.repeat(np.arange(len(tracks)), lengths)
    centre = np.vstack([(t[:-1] + t[1:]) * 0.5 for t in tracks])
    direction = np.vstack([np.diff(t, axis=0) for t in tracks]).astype(float)
    direction /= np.maximum(1, np.linalg.norm(direction, axis=1, keepdims=True))
    points = shapely.points(centre)
    i, j = shapely.STRtree(points).query(points, predicate="dwithin", distance=78)
    delta = centre[j] - centre[i]
    tangent = direction[i]
    side = tangent[:, 0] * delta[:, 1] - tangent[:, 1] * delta[:, 0]
    nearby = (
        (route[i] != route[j])
        & (abs((tangent * direction[j]).sum(axis=1)) > 0.95)
        & (abs((tangent * delta).sum(axis=1)) < STEP / 2)
        & (abs(side) > 4)
    )
    votes = np.bincount(i[nearby], np.sign(side[nearby]), minlength=len(centre))
    scores = np.bincount(route, np.sign(votes)) / lengths
    for t, score in zip(tracks, scores):
        yield (t[::-1] if score < 0 else t), abs(score) > 0.32


def main():
    root = Path(__file__).resolve().parents[2]
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=root / "build/coast")
    cli.add_argument("--out", type=Path, default=root / "viewer/skyway/flight/terrain")
    args = cli.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    with (args.out / "traffic.bin").open("wb") as target:
        for kind, tracks in enumerate(roads(county_files(args.cache / "data")), 1):
            # Access ramps retain their line direction. Only the longer
            # highways and arterials carry simulated moving vehicles.
            pairs = ((t, True) for t in tracks) if kind == 3 else carriageways(tracks)
            for t, divided in pairs:
                # Signed road class, sample count, then pairs of metre
                # eastings and northings relative to the close-up origin.
                np.array([kind if divided else -kind, len(t)], "<i2").tofile(target)
                t.tofile(target)
            print("Highway", kind, len(tracks), "paths,", sum(map(len, tracks)), "samples")
        print(target.tell(), "bytes")


if __name__ == "__main__":
    main()
