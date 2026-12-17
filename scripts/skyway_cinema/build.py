"""Generate only the contact-sheet thumbnails and catalogue. Keep original media intact."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'output/A380 Light'
DEST = ROOT / 'build/skyway/cinema'
THUMBS = DEST / 'thumb'
OPENING = """25-21 25-15 37-02 45-01 46-01 24-14 27-02 41-02 25-26 25-03 01-43 50-10
    24-01 27-11 37-06 22-11 24-17 01-10 45-04 27-08 50-01 24-19 48-03 25-23""".split()
FILMS = [
    ('assembly', 'Assembly', '45-01', '0:16'),
    ('departure', 'Departure', '50-01', '0:24'),
    ('motion', 'In motion', '50-10', '0:55'),
    ('walk', 'Cabin walk', '01-43', '1:36'),
]


def category(key):
    scene, shot = map(int, key.split('-'))
    if (scene in (10, 11, 37, 38, 39, 40, 42) or scene == 1 and shot in (65, 66)
            or scene == 2 and shot == 8 or scene in (24, 25) and shot in (7, 25, 26)
            or scene == 48 and 7 <= shot <= 12 or key in ('45-16', '50-02')):
        return 'Engines'
    if (scene in (18, 19, 46, 47) or scene == 1 and 15 <= shot <= 63
            or scene in (24, 25) and 13 <= shot <= 20 or scene == 27 and 7 <= shot <= 25
            or key == '50-10'):
        return 'On board'
    if (scene in (12, 13, 14, 15, 16, 17, 22, 23, 26, 43, 44, 48)
            or scene == 1 and 64 <= shot <= 69 or scene == 50 and 3 <= shot <= 8):
        return 'Systems'
    if scene in (1, 2, 24, 25, 27, 50):
        return 'Exterior'
    return 'Structure'


def thumbnail(key):
    row = photos[key]
    file = SRC / row['file']
    assert file.is_file() and (not row.get('print') or (SRC / row['print']).is_file())
    thumb = THUMBS / f'{key}.webp'
    if not thumb.exists() or thumb.stat().st_mtime < max(file.stat().st_mtime, Path(__file__).stat().st_mtime):
        with Image.open(file) as im:
            im.draft('RGB', (480, 276))
            im.resize((480, 276), Image.Resampling.LANCZOS).save(thumb, quality=82)
    title = file.stem.removeprefix(key).strip()
    return dict(id=key, title=title, group=category(key), **{k: row[k] for k in ('file','print') if k in row})


if __name__ == '__main__':
    THUMBS.mkdir(parents=True, exist_ok=True)
    photos = json.JSONDecoder().raw_decode((SRC / 'Atlas/photos.js').read_text().split('=', 1)[1])[0]
    assert len(photos) == 485 and len(OPENING) == len(set(OPENING))
    keys = OPENING + sorted(set(photos) - set(OPENING))
    with ThreadPoolExecutor(max_workers=3) as pool:
        gallery = list(pool.map(thumbnail, keys))
    films = [dict(id=key, title=title, poster=poster, duration=duration, file=f'A380 - {title}.mp4')
             for key, title, poster, duration in FILMS]
    assert all(f['poster'] in photos for f in films)
    assert {f['file'] for f in films} == {p.name for p in SRC.glob('*.mp4')}
    (DEST / 'index.json').write_text(json.dumps(dict(gallery=gallery, films=films), separators=(',', ':')))
    print(len(gallery), 'images,', sum('print' in row for row in gallery), '4K,', len(films), 'films')
