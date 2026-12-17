"""Lossless palette for light travelling with each undercarriage component."""
from pathlib import Path
import zlib
import struct
import json
import numpy as np

root = Path(__file__).resolve().parents[2] / "build" / "skyway"
stream = root / "Atlas" / "stream"


def bake():
    info = json.loads(zlib.decompress((stream / "radiance.bin").read_bytes()))["travelLight"]
    n = info["n"]
    x, y, z = info["grid"]
    columns = x*y + y*z + z*x
    blob = zlib.decompress((stream / "travel-light.bin").read_bytes())
    header = 2*columns + 6*n
    assert len(info["frames"]) == 16 and info["countBytes"] == 1
    assert not any(blob[header-n:header])  # link numbers fit in eight bits
    # Canonical ordering groups neighbouring lights with similar curves.
    raw = np.frombuffer(blob, 'B', offset=header).reshape(16, 4, n)
    streams = raw.transpose(2, 0, 1).copy().reshape(n, 64).view('V64').ravel()
    cases, links = np.unique(streams, return_inverse=True)
    words = cases.view('<u4')
    values, distinct = np.unique(words, return_inverse=True)
    assert len(values) <= 65536 and columns + n + 32768 + 4*len(cases) < 1 << 24
    channels = values.view('B').reshape(-1, 4)
    code = np.zeros(len(values), '<u4')
    for j in range(8):
        for k in range(4):
            code |= (((channels[:, k] >> j) & 1).astype('<u4') << (4*j + k))
    order = np.argsort(code)
    ids = np.argsort(order).astype('<u2')[distinct].reshape(-1, 16)
    assert np.array_equal(values[order][ids].view('V64').ravel()[links], streams)
    # Store RGB and solar visibility, reversing the input colour predictor.
    palette = channels[order].copy()
    palette[:, 0] += palette[:, 1]
    palette[:, 2] += palette[:, 1]
    delta = np.diff(ids, axis=1, prepend=np.uint16(0)).view('<i2')
    predicted = ((delta << 1) ^ (delta >> 15)).astype('<u2')
    mapping = links.astype('<u4').view('B').reshape(-1, 4)[:, :3].T.tobytes()
    data = (struct.pack('<4I', columns, n, len(values), len(cases)) + blob[:header-n] +
            mapping + palette.tobytes() + predicted.view('B').T.tobytes())
    encoded = struct.pack('<I', len(data)) + zlib.compress(data, 9)
    target = root / "dawn" / "carriage.bin"
    target.write_bytes(encoded)
    print("directions", columns, "surfaces", n, "palette", len(values),
          "curves", len(cases), "working bytes", len(data), "packet", len(encoded))


if __name__ == "__main__":
    bake()
