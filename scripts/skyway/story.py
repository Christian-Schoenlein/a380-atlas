"""Recreate the article's WebGL line packet from installed Flight 7 sections.

Run from the repository root with numpy installed. Coordinates are signed,
750 units per metre about station 36 m. The drawing looks aft, so positive
drawing X maps to negative aircraft Y. This inexpensive preview omits short
segments. The linked scan viewer always uses the complete data.
"""
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np


def main():
    site = Path(__file__).resolve().parents[2] / "build/flight7"
    folder = site / "sections"
    index = json.loads(zlib.decompress((folder / "scan.bin").read_bytes()))
    groups = index["groups"]
    families = np.array([groups[group][1] for _, group, *_ in index["parts"]])
    for i, (name, *_) in enumerate(index["parts"]):
        if name[0].isdigit() and " · " in name:
            families[i] = 9 if name.startswith("71A ") else 8
    stations = []
    for row in index["stations"]:
        raw = zlib.decompress((folder / row["file"]).read_bytes())
        lines = np.frombuffer(raw, dtype="u1").reshape(20, row["segments"]).T.copy().view("<i4")
        np.cumsum(lines, axis=0, out=lines, dtype="<i4")
        assert hashlib.sha256(lines).hexdigest() == row["hash"]
        coords = lines[:, 1:5] / index["units_per_m"]
        lengths = np.linalg.norm(coords[:, :2] - coords[:, 2:], axis=1)
        kind = families[lines[:, 0]]
        keep = (lengths >= np.where(kind == 0, .035, .092)) | ((kind == 8) & (lengths > .028))
        if row["mm"] in (28880, 24064):
            keep |= lengths > .002
        block = np.empty((int(np.sum(keep)), 2, 4), dtype="<i2")
        block[:, :, 0] = round((row["mm"] - 36000) * .75)
        block[:, :, 1:3] = np.rint(coords[keep].reshape(-1, 2, 2) * 750)
        block[:, :, 3] = kind[keep, None]
        stations.append(block)
    points = np.concatenate(stations).reshape(-1, 4)
    # Deinterleave bytes of coordinate deltas to improve deflate compression.
    points[1:] = np.diff(points, axis=0)
    body = zlib.compress(points.view("u1").T.tobytes(), level=9)
    target = site / "story/wire.bin"
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_bytes(body)
    print(len(stations), "stations,", len(points) // 2, "line segments,", len(body), "bytes")


if __name__ == "__main__":
    main()
