"""Rebuild the Alpenglow relief from Mapzen Terrain Tiles and IGN LiDAR (see SOURCES.md)."""
import gzip
import hashlib
from pathlib import Path
from urllib.request import urlopen

import cv2
import numpy as np

from skyway.bossons import refine

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'build' / 'skadi'
OUTPUT = ROOT / 'viewer/skyway/flight/terrain/mont-blanc.dem'
SOURCES = {
    'N45E006': '6b9699a7d05ad3cf36af7bb1ddbf35f2a465e9236953675afec8552018825651',
    'N45E007': '8f98a452476e0c0af474649d59ebd3c5c40211b2d189ad1fb748ada01b953e6f',
    'N46E006': 'ec8d18d39b5ca9fb3b30be57e0faced23ff44860b196a70c8e6fa3a6c4d09834',
    'N46E007': 'cf790a87057dfdf126f9b314d9ec71d407afdedbe71c79e2b14c903d024ce0b9',
}


def tile(key):
    file = CACHE / (key + '.hgt.gz')
    if file.exists():
        data = file.read_bytes()
    else:
        url = f'https://s3.amazonaws.com/elevation-tiles-prod/skadi/{key[:3]}/{file.name}'
        with urlopen(url, timeout=60) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != SOURCES[key]:
        raise ValueError(f'Unexpected tile {key}')
    file.write_bytes(data)
    return np.frombuffer(gzip.decompress(data), dtype='>i2').reshape(3601, 3601)[:-1, :-1]


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    heights = np.block([[tile('N46E006'), tile('N46E007')],
                        [tile('N45E006'), tile('N45E007')]]).astype('float32')
    # Local east/south axes in metres about 45°49′58″N, 6°51′53″E.
    # Sample the central 28 km at 25 m, distant ranges at 150 m.
    index = np.arange(-832, 832, dtype='float32')
    metres = index * 25 + np.sign(index) * np.maximum(0, abs(index) - 560) * 125
    x, y = np.meshgrid(3113 + (metres - 7000) / 21.584,
                       4202 + (metres - 10000) / 30.875)
    chart = cv2.remap(heights, x, y, cv2.INTER_CUBIC)
    if chart.min() < 0 or chart.max() > 5000:
        raise ValueError('Missing or invalid elevations')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    refine(chart, ROOT / 'build' / 'lidar-hd', OUTPUT.with_name('bossons.webp'))
    # Mixed differences of whole metres, byte planes separated for deflate.
    q = np.rint(chart).astype('<i2')
    q[:, 1:] -= q[:, :-1]
    q[1:] -= q[:-1]
    planes = q.view('uint8').reshape(-1, 2).T
    OUTPUT.write_bytes(gzip.compress(planes.tobytes(), compresslevel=9, mtime=0))


if __name__ == '__main__':
    main()
