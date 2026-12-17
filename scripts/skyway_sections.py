"""Split the released A380 drawing book into independently loadable assets.

No Blender run or original project cache needed. Only reads the Light edition.
Run from the repository root with .venv/bin/python scripts/skyway_sections.py.
"""
from pathlib import Path
import base64
import hashlib
import io
import json
import re
import zlib

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/skyway/sections'
SOURCE = ROOT / 'output/A380 Light/A380 Drawings.html'
written = {}


def write(name, data):
    dest = OUT / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.read_bytes() != data:
        dest.write_bytes(data)
    written[name] = len(data)


def packed(name, data):
    encoded = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    write(name + '.bin', zlib.compress(encoded.encode('utf-8'), 7))


def tiles(key, records):
    for i, t in enumerate(records):
        data = base64.b64decode(t.pop('image'), validate=True)
        assert data[8:12] == b'WEBP'
        t['image'] = f'{key}-{i}.webp'
        write(t['image'], data)


def unpack(dense, row):
    n = row['segments']
    transposed = np.frombuffer(zlib.decompress(dense), dtype='u1').reshape(20, n)
    lines = transposed.T.copy().view('<i4')
    np.cumsum(lines, axis=0, out=lines, dtype='<i4')
    assert hashlib.sha256(lines).hexdigest() == row['hash']
    assert len(np.unique(lines[:, 0])) == row['objects']
    return lines


def preview(lines, row, quantum):
    """Small, monochrome drag previews keep scrubbing independent of network latency."""
    u, v = lines[:, 1::2], lines[:, 2::2]
    x0, x1, y0, y1 = [float(a / quantum) for a in (u.min(), u.max(), v.min(), v.max())]
    row['bounds'] = [x0, y0, x1, y1]
    scale = min(3480 / (x1 - x0), 756 / (y1 - y0), 58)
    px = np.rint((u / quantum - x0) * scale + 1).astype('int32')
    py = np.rint((y1 - v / quantum) * scale + 1).astype('int32')
    im = Image.new('1', (int(px.max()) + 2, int(py.max()) + 2))
    arr = np.zeros((im.height, im.width), dtype='u1')
    arr[py, px] = 1
    im = Image.fromarray(arr * 255).convert('1')
    pen = ImageDraw.Draw(im)
    for k in np.flatnonzero((np.abs(px[:, 1]-px[:, 0]) > 1) | (np.abs(py[:, 1]-py[:, 0]) > 1)):
        pen.line((int(px[k, 0]), int(py[k, 0]), int(px[k, 1]), int(py[k, 1])), fill=1)
    image = im.convert('L').point(lambda p: int(p > 0), mode='P')
    image.putpalette([0, 0, 0, 168, 215, 255])
    buf = io.BytesIO()
    image.save(buf, format='PNG', bits=1, transparency=0, compress_level=4)
    return scale, buf.getvalue()


def thumbnails(plates, rows):
    """The compact drawing switcher requests this one image only when opened."""
    menu = Image.new('RGBA', (300, 6 * 162))

    def put(slot, sheet, cx, cy, ppm):
        panel = menu.crop((0, slot*162, 300, (slot+1)*162))
        for t in sheet['tiles']:
            x = round(150 + (t['x'] - cx)*ppm)
            y = round(81 + (cy - t['y'])*ppm)
            right = round(150 + (t['x'] + t['w'] - cx)*ppm)
            bottom = round(81 + (cy - t['y'] + t['h'])*ppm)
            if right <= 0 or x >= 300 or y >= 162 or bottom <= 0:
                continue
            with Image.open(OUT / t['image']) as tile:
                im = tile.convert('RGBA').crop((2, 2, tile.width-2, tile.height-2))
                panel.alpha_composite(im.resize((right-x, bottom-y), Image.Resampling.LANCZOS,
                                                reducing_gap=2), (x, y))
        menu.paste(panel, (0, slot*162))

    put(0, next(r for r in rows if r['mm']==24064), 0, 5.85, 14)
    put(1, plates['Profile'], 36.4, 12.05, 3.92)
    put(2, plates['Front'], 0, 12.05, 3.62)
    put(3, plates['Plan'], 36.4, 0, 1.96)
    for k, offset in [('Upper', -11), ('Main', 0), ('Lower', 11)]:
        put(4, plates[k], 29, offset, 4.86)
    put(5, plates['Stations'], 0, 6.53, 8.86)
    buf = io.BytesIO()
    menu.save(buf, format='WEBP', quality=92)
    write('drawings.webp', buf.getvalue())


def build():
    raw = SOURCE.read_bytes()
    write('fflate-license.txt', (ROOT / 'viewer/node_modules/fflate/LICENSE').read_bytes())
    start = raw.index(b'<script>const book=') + len(b'<script>const book=')
    book = json.loads(raw[start:raw.index(b'</script>', start)])
    outlines = book.pop('outlines')
    for key, sheet in book['plates'].items():
        tiles('plates/' + key.lower(), sheet['tiles'])
    # The original book exported Stations using the camera target's X coordinate
    # (1 m forward). Looking aft, the image origin is -Y (0 m). See plate_views.py.
    stations = book['plates']['Stations']
    assert abs(sum(stations['bounds'][::2]) / 2 - 1) < .02
    for t in stations['tiles']:
        t['x'] -= 1
    for i in [0, 2]:
        stations['bounds'][i] -= 1
    for key, view in outlines.items():
        packed('plates/' + key.lower(), view['trace'])
    book['outlines'] = list(outlines)
    scan = book.pop('scan')
    write('profile.webp', base64.b64decode(scan.pop('thumb')))
    packed('export', scan.pop('cad'))
    rows = scan['stations']
    stream = re.finditer(rb'<script id="plane-(\d+)" type="application/json">(.*?)</script>', raw)
    seen, seats, frames = set(), set(), set()
    sprites = []
    for i, (row, match) in enumerate(zip(rows, stream, strict=True)):
        assert int(match[1]) == row['mm']
        record = json.loads(match[2])
        key = 'cuts/' + match[1].decode()
        assert record['tiles']
        tiles(key, record['tiles'])
        row['tiles'] = record['tiles']
        data = base64.b64decode(record['packed'], validate=True)
        write(key + '.bin', data)
        row['file'] = key + '.bin'
        lines = unpack(data, row)
        ids = np.unique(lines[:, 0])
        names = {scan['parts'][j][0].split(' · ')[0] for j in ids}
        assert set(row.get('seats', [])) <= names
        seen.update(ids)
        seats.update(row.get('seats', []))
        if row.get('frame'):
            frames.add(row['frame'])
        # Keep only the current preview decoded. The other cuts in the same
        # bundle remain 1-bit PNGs to bound the image cache on phones.
        ppm, cut = preview(lines, row, scan['units_per_m'])
        if i % 36 == 0:
            sprites.append(bytearray())
        row['preview'] = [len(sprites)-1, len(sprites[-1]), len(cut), ppm]
        sprites[-1].extend(cut)
    assert len(rows) == 267 and len(seen) == 3220 and len(frames) == 94
    assert len(seats) == 509 and seats == {s[0] for s in book['seats']}
    for i, sprite in enumerate(sprites):
        write(f'preview-{i}.bin', sprite)
    thumbnails(book['plates'], rows)
    packed('scan', scan)
    packed('book', book)
    print(f'{len(rows)} stations, {sum(x["segments"] for x in rows):,} lines checked against SHA-256, '
          f'{len(seats)} seats, {len(frames)} frames, {len(seen)} intersecting parts.')
    print(f'{len(written)} assets, {sum(written.values()):,} bytes. '
          f'Book {written["book.bin"]:,}, scan index {written["scan.bin"]:,}, '
          f'drag previews {sum(v for k,v in written.items() if k.startswith("preview-")):,} bytes.')


if __name__ == '__main__':
    build()
