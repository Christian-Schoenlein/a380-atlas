"""Verify every generated tile against the original camera, render and optional 4K file."""
import base64
import json
import zlib
from collections import Counter
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'output/A380 Light'
DEST = ROOT / 'build/skyway/cinema'
QA = ROOT / 'qa/skyway/cinema'


def verify():
    catalogue = (SRC / 'Atlas/catalogue.js').read_text().split('=', 1)[1]
    encoded = json.JSONDecoder().raw_decode(catalogue)[0]
    scenes = json.loads(zlib.decompress(base64.b64decode(encoded)))['scenes']
    cameras = {
        f"{scene}-{c['frame']:02d}": c['name']
        for scene, data in scenes.items() for c in data['cameras']
    }
    gallery = json.loads((DEST / 'index.json').read_text())['gallery']
    assert len(gallery) == len(cameras) == 485
    assert {row['id']: row['title'] for row in gallery} == cameras
    assert sum('print' in row for row in gallery) == 110
    for row in gallery:
        with Image.open(DEST / 'thumb' / (row['id'] + '.webp')) as im:
            assert im.format == 'WEBP' and im.size == (480, 276)
        with Image.open(SRC / row['file']) as im:
            assert im.size == (1920, 1104)
        if 'print' in row:
            with Image.open(SRC / row['print']) as im:
                assert im.size == (3840, 2208)
    print(len(cameras), 'cameras match', dict(Counter(row['group'] for row in gallery)))
    print(sum(f.stat().st_size for f in DEST.rglob('*') if f.is_file()), 'bytes')


def comparisons(width):
    tile_w, tile_h = (900, 563) if width == 1440 else (390, 844)
    for name in ('wall', 'gallery', 'films', 'player'):
        pair = Image.new('RGB', (2 * tile_w + 8, tile_h), '#08121f')
        for side, version in enumerate(('before', 'after')):
            with Image.open(QA / f'{version}-{name}-{width}.png') as im:
                assert im.width == width
                pair.paste(im.resize((tile_w, tile_h), Image.Resampling.LANCZOS),
                           (side * (tile_w + 8), 0))
        pair.save(QA / f'compare-{name}-{width}.jpg', quality=94, subsampling=0)


if __name__ == '__main__':
    verify()
    for size in (1440, 390):
        if (QA / f'after-player-{size}.png').is_file():
            comparisons(size)
