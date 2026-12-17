"""Reduce the existing sparse exterior irradiance grids for the first paint."""
import zlib
import numpy as np
from pathlib import Path

base = Path(__file__).resolve().parents[2] / "build" / "skyway"
source = base / "Atlas" / "stream"
out = base / "dawn"


def mip(data):
    header = np.frombuffer(data, '<f4', 32).copy()
    w, h, d, z = (int(v) for v in header[:4])
    size = header[8:11].astype(int)[::-1]
    assert size[0] == z and (d - z) % 25 == 0
    rgba = np.frombuffer(data, 'B', offset=128).reshape(4, d, h, w).transpose(1, 2, 3, 0)
    tiles = rgba[:z, :size[1], :size[2]]
    probes = rgba[z:].reshape(-1, 5, 5, h // 5, 5, w // 5, 5, 4)
    probes = probes.transpose(0, 3, 5, 2, 4, 6, 1, 7).reshape(-1, 5, 5, 5, 20)
    # Pad the world grid with unoccupied samples. Interpolated SH must
    # keep the neutral point in the signed bands while validity fades.
    half = (size + 1) // 2
    field = np.zeros((*((half * 4 + 1) * 2), 20), np.uint8)
    field[..., 4:18] = 128
    occupied = np.zeros(half, bool)
    for k, j, i in zip(*np.nonzero(tiles[..., 3])):
        x, y, b = tiles[k, j, i, :3].astype(int)
        cell = probes[(b * (h // 5) + y) * (w // 5) + x]
        field[4*k:4*k+5, 4*j:4*j+5, 4*i:4*i+5] = cell
        occupied[k//2, j//2, i//2] = True
    down = field[::2, ::2, ::2].astype(np.uint16)
    for i, j, k in np.ndindex(2, 2, 2):
        if i or j or k:
            down += field[i::2, j::2, k::2]
    grid = ((down + 4) // 8).astype('B')
    n = occupied.sum()
    # Balance the atlas dimensions to fit WebGL's minimum 256^3 limits.
    rows = 24
    planes = (n + rows**2 - 1) // rows**2
    width, height, depth = 5 * rows, 5 * rows, half[0] + 25 * planes
    assert max(width, height, depth) <= 256
    result = np.zeros((depth, height, width, 4), 'B')
    for index, (k, j, i) in enumerate(zip(*np.nonzero(occupied))):
        b, f = divmod(index, rows**2)
        y, x = divmod(f, rows)
        result[k, j, i] = (x, y, b, 255)
        v = grid[k*4:k*4+5, j*4:j*4+5, i*4:i*4+5]
        start = half[0] + 25 * b
        result[start:start+25, y*5:y*5+5, x*5:x*5+5] = (
            v.reshape(5, 5, 5, 5, 4).transpose(3, 0, 1, 2, 4).reshape(25, 5, 5, 4))
    header[:4] = width, height, depth, half[0]
    header[4:7] += header[7] * .5
    header[7] *= 2
    header[8:11] = half[::-1]
    header[11] = .5
    return header.tobytes() + result.transpose(3, 0, 1, 2).tobytes()


if __name__ == '__main__':
    out.mkdir(exist_ok=True)
    for file in sorted(source.glob('bounce-*.bin')):
        bits = zlib.compress(mip(zlib.decompress(file.read_bytes())), 8)
        (out / file.name).write_bytes(bits)
        print(file.name, file.stat().st_size, len(bits), flush=True)
