"""Package the annotated cutaway for Skyway without a runtime 3D catalogue.

Use .venv/bin/python scripts/skyway_plate.py. Serve the resulting plate/
alongside the original JPEG pyramid and lossless hit tiles in Atlas/Cutaway/.
"""
from pathlib import Path
import base64
import json
import re
import zlib

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/skyway/plate'
ATLAS = ROOT / 'output/A380 Light/Atlas'
SOURCE = ATLAS / 'Cutaway'


def tidy(text):
    text = re.sub(r'^\d{2}(?:\s{2,}| • )', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def name(item):
    title = tidy(item.get('title') or item['name'])
    title = re.sub(r'^P41 E(\d) [LR] +', r'Engine \1 · ', title)
    return re.sub(r'^EQ (LH|RH) \d+ • ', '', title)


def thumbnails(meta):
    """Small crops of the actual landmarks for the list, on demand only."""
    w, h = meta['width']//4, meta['height']//4
    image = Image.new('RGB', (w, h), (38, 61, 79))
    for key in meta['image']:
        level, i, j = map(int, key.split('_'))
        if level != 2:
            continue
        x, y = i*meta['unit'], j*meta['unit']
        with Image.open(SOURCE / (key+'.jpg')) as im:
            image.paste(im, (max(x-meta['pad'], 0), max(y-meta['pad'], 0)))
    sheet = Image.new('RGB', (128*5, 96*8))
    for i, marker in enumerate(meta['markers']):
        x, y = marker['x']/4, marker['y']/4
        size = min(390, 2400/marker['zoom'])
        patch = image.crop((round(x-size), round(y-size*.75), round(x+size), round(y+size*.75)))
        sheet.paste(patch.resize((128, 96), Image.Resampling.LANCZOS), (i%5*128, i//5*96))
    sheet.save(OUT/'landmarks.webp', quality=89)


def find_spots(meta):
    """Choose a guaranteed pickable point in each object, favouring the widest region.

    The silhouette comes from the same ID pass, downsampled by two to bound
    temporary memory. Full-size IDs are always used for the actual pointer.
    """
    u = meta['unit']
    mask = np.zeros((meta['height']//2, meta['width']//2), np.uint8)
    spots = {}
    locations = {}
    for key in meta['pick']:
        x, y = [int(k)*u for k in key.split('_')]
        raw = (SOURCE / f'H{key}.js').read_bytes()
        assert raw.startswith(f'window.a380Pick("{key}","'.encode()) and raw.endswith(b'")')
        codes = zlib.decompress(base64.b64decode(raw.split(b'"')[3], validate=True))
        ids = np.frombuffer(codes, '<u2').reshape(-1, u)
        assert ids.shape == (min(u, meta['height']-y), min(u, meta['width']-x))
        mask[y//2:(y+u)//2, x//2:(x+u)//2] = cv2.resize(
            (ids > 0).astype('u1')*255, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        for marker in meta['markers']:
            a, b = int(marker['x'])-x, int(marker['y'])-y
            if 0 <= a < u and 0 <= b < ids.shape[0]:
                assert int(ids[b, a]) == marker['index'], (key, marker)
        inside = ((cv2.erode(ids, np.ones((3, 3), 'u1')) == ids) &
                  (cv2.dilate(ids, np.ones((3, 3), 'u1')) == ids) & (ids > 0)).astype('u1')
        inside[[0,-1],:] = 0
        inside[:,[0,-1]] = 0
        radii = cv2.distanceTransform(inside, cv2.DIST_L2, 3).astype('<u2')
        # Sort by ID and descending distance in a single packed key.
        score = (radii.astype('<u8') << 20) + np.arange(ids.size, dtype='<u8').reshape(ids.shape)
        best = np.zeros(int(ids.max())+1, dtype='<u8')
        np.maximum.at(best, ids, score)
        for n in np.flatnonzero(np.bincount(ids.ravel())):
            code = int(n)
            if code == 0:
                continue
            value = int(best[n])
            pixel = value & ((1 << 20)-1)
            assert int(ids.flat[pixel]) == code
            locations.setdefault(code, []).append(key)
            if code not in spots or value > spots[code][0]:
                spots[code] = (value, x+pixel%u, y+pixel//u)
    assert len(spots) == meta['visible']
    mask[mask < 100] = 0
    contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    parts = []
    for path in contours:
        if cv2.contourArea(path) < 6:
            continue
        approx = cv2.approxPolyDP(path, .62, True).reshape(-1, 2)
        if len(approx) > 2:
            parts.append('M'+' '.join(f'{x},{y}' for x,y in (approx*2+1).tolist())+'Z')
    bounds = cv2.boundingRect(mask)
    meta['outline'] = ''.join(parts)
    meta['hull'] = (cv2.convexHull(np.vstack(contours)).reshape(-1, 2)*2+1).tolist()
    meta['bounds'] = [v*2 for v in bounds]
    return spots, locations


def build():
    cv2.setNumThreads(1)
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((SOURCE/'map.js').read_text().split('=',1)[1].rstrip(';\n'))
    assert len(meta['markers']) == 40
    assert (meta['width'], meta['height'], meta['unit']) == (24000, 13800, 1000)
    assert all((SOURCE/(key+'.jpg')).exists() for key in meta['image'])
    spots, locations = find_spots(meta)
    thumbnails(meta)
    encoded = (ATLAS/'catalogue.js').read_bytes().split(b'"', 2)[1]
    atlas = json.loads(zlib.decompress(base64.b64decode(encoded)))
    ids = atlas['scenes']['41']['items']
    for marker in meta['markers']:
        scene, frame = marker['view'].split('-')
        assert atlas['scenes'][scene]['cameras'][int(frame)-1]['frame'] == int(frame)
        assert marker['index'] in spots
    records = {}
    for code, (score, x, y) in spots.items():
        ident = ids[code-1]
        item = atlas['items'][ident]
        matrix = np.asarray(item['matrix']).reshape(4,4).T if 'matrix' in item else np.eye(4)
        bounds = np.asarray(atlas['meshes'][item['mesh']]['b']).reshape(2,3)
        centre = matrix @ np.r_[bounds.mean(axis=0), 1.]
        # This is an approximate station through the object centre. Seats
        # can instead target the exact seat-indexed cut in the drawing book.
        station = int(np.clip(round(centre[0]*1000), 0, 72730))
        seat = item.get('props',{}).get('seat_id')
        records[code] = [ident, name(item), ' · '.join(filter(None,map(tidy,item['path']))),
                         x,y,seat or station,locations[code],score>>20]
    meta['parts'] = records
    packed = zlib.compress(json.dumps(meta, separators=(',',':'), ensure_ascii=False).encode(), 9)
    (OUT/'plate.bin').write_bytes(packed)
    (OUT/'fflate-license.txt').write_bytes((ROOT/'viewer/node_modules/fflate/LICENSE').read_bytes())
    print('Captured', len(meta['markers']), 'landmarks,', len(records), 'parts,',
          len(meta['image']), 'images and', len(meta['pick']), 'lossless picking tiles.')
    print('Metadata', len(packed), 'bytes. Outline', len(meta['outline']), 'bounds', meta['bounds'])


if __name__ == '__main__':
    build()
