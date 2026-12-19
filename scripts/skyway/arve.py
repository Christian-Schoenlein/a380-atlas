"""Rebuild Chamonix road lighting from IGN BD TOPO®, Open Licence 2.0.

See docs/Terrain.txt. Requires NumPy, pyproj and Shapely 2.1.
Only the alignments are surveyed. Lamp placement, traffic and schedules
are illustrative. Do not light paths, unopened roads or tunnels.
"""

import argparse
import gzip
import hashlib
import itertools
import json
import struct
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
from pyproj import Transformer
from shapely import line_merge
from shapely.geometry import MultiLineString

ROOT = Path(__file__).resolve().parents[2]
TERRAIN = ROOT / "viewer/skyway/flight/terrain"
DIGEST = "7055e7870486e018c76c839dbd771121d430a2e7da119edae532b5fc2ba60b93"
TO_WGS = Transformer.from_crs(2154, 4326, always_xy=True).transform
URL = "https://data.geopf.fr/wfs/ows?"


def roads(cache):
    cache.mkdir(exist_ok=True, parents=True)
    records = {}
    start = 0
    while True:
        path = cache / f"route-{start}.json.gz"
        if path.exists():
            page = json.loads(gzip.decompress(path.read_bytes()))
        else:
            query = {
                "SERVICE": "WFS",
                "REQUEST": "GetFeature",
                "VERSION": "2.0.0",
                "TYPENAMES": "BDTOPO_V3:troncon_de_route",
                "SRSNAME": "EPSG:2154",
                "BBOX": "983000,6535000,1004000,6551000,EPSG:2154",
                "COUNT": 5000,
                "STARTINDEX": start,
                "OUTPUTFORMAT": "application/json",
                "PROPERTYNAME": (
                    "cleabs,nature,importance,fictif,position_par_rapport_au_sol,"
                    "etat_de_l_objet,sens_de_circulation,urbain,geometrie"
                ),
            }
            with urlopen(URL + urlencode(query), timeout=120) as source:
                raw = source.read()
            page = json.loads(raw)
            path.write_bytes(gzip.compress(raw, 4))
        for feature in page["features"]:
            p = feature["properties"]
            records[p["cleabs"]] = feature
        print(start, page["numberReturned"], page["numberMatched"], len(records), flush=True)
        if not page["numberReturned"]:
            raise ValueError(f"WFS omitted page at {start}")
        start += page["numberReturned"]
        if start >= page["numberMatched"]:
            break
    if len(records) != page["numberMatched"]:
        raise ValueError("The WFS omitted or repeated road records")
    return records


def streets(records):
    # WFS metadata is volatile. Hash the sorted, decimetre centre lines
    # and road classifications actually used by the renderer.
    selected = []
    for key, feature in sorted(records.items()):
        p = feature["properties"]
        if p["nature"] not in {
            "Route à 1 chaussée",
            "Route à 2 chaussées",
            "Rond-point",
            "Bretelle",
            "Type autoroutier",
        }:
            continue
        if (
            p["fictif"]
            or p["position_par_rapport_au_sol"].startswith("-")
            or p["etat_de_l_objet"] != "En service"
        ):
            continue
        path = np.rint(np.array(feature["geometry"]["coordinates"])[:, :2] * 10).astype(np.int32)
        selected.append(
            (key, int(p["importance"]), p["urbain"], p["sens_de_circulation"], path.tolist())
        )
    digest = hashlib.sha256(json.dumps(selected, separators=(",", ":")).encode()).hexdigest()
    if digest != DIGEST:
        raise ValueError(
            f"Check the updated IGN road survey before rebuilding. New digest {digest}"
        )
    return selected


def chart(path):
    x, y = np.array(path).T * 0.1
    lon, lat = TO_WGS(x, y)
    east = ((lon - 6) * 3600 - 3113) * 21.584
    north = ((lat - 47) * 3600 + 4202) * 30.875
    return np.column_stack((east, north))


def uniform(line, spacing):
    dist = np.r_[0, np.hypot(*np.diff(line, axis=0).T).cumsum()]
    length = dist[-1]
    count = round(length / spacing)
    t = np.linspace(0, length, count + 1)
    return np.column_stack([np.interp(t, dist, axis) for axis in line.T])


def lights(data):
    rng = np.random.default_rng(746)
    bulbs = []
    groups = {True: [], False: []}
    for _, rank, urban, sense, path in data:
        if not urban and rank > 3:
            continue
        line = chart(path)
        # Uniformly space lamps, with occasional unlit stretches. Vary hue
        # on a street scale so a junction may mix sodium and LED fittings.
        spacing = (48 if rank <= 3 else 62 if rank == 4 else 77) * (1 if urban else 2.7)
        points = uniform(line, spacing)
        hue = rng.uniform(0.09, 0.95) ** 1.5
        for first, last in itertools.pairwise(points):
            if rng.random() < (0.11 if rank < 5 else 0.52):
                continue
            normal = (last - first)[::-1] * [1, -1]
            x, y = 0.5 * (first + last) + normal * (5 if rank <= 2 else 3) / max(
                1, np.linalg.norm(normal)
            )
            power = (
                rng.uniform(0.51, 1)
                * (1 if rank <= 3 else 0.85 if rank == 4 else 0.61)
                * (1 if urban else 0.52)
            )
            bulbs.append((round(x), round(y), round(power * 255), round(255 * hue)))
        if rank <= 2:
            groups[sense == "Double sens"].append(line[::-1] if sense == "Sens inverse" else line)
    # Merge through two-way junctions but preserve the orientation of
    # divided carriageways. Tag two-way sections for opposing headlamps.
    streams = []
    km = 0
    for both, lines in groups.items():
        routes = line_merge(MultiLineString(lines), directed=not both)
        for route in sorted(routes.geoms, key=lambda r: r.length, reverse=True):
            if route.length < 93:
                continue
            points = np.rint(uniform(np.asarray(route.coords), 7)).astype("<i2")
            streams.append(struct.pack("<HH", len(points), int(both)) + points.tobytes())
            km += route.length * 0.001
    print(
        len(data),
        "road sections,",
        len(bulbs),
        "lights,",
        len(streams),
        "routes across",
        round(km, 2),
        "km",
    )
    return (
        struct.pack("<HH", len(bulbs), len(streams))
        + b"".join(struct.pack("<hhBB", *p) for p in bulbs)
        + b"".join(streams)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "build/arve")
    parser.add_argument("--out", type=Path, default=TERRAIN / "arve.bin")
    args = parser.parse_args()
    args.out.write_bytes(lights(streets(roads(args.cache))))
    print(args.out.name, args.out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
