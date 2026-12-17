"""Package the upper landing without modifying the original or the M1 lobby.

The 24 fps walk is split into independent GOPs. Only frames 1–288 need
rendering. Keep all later chapters, including the M1 return, bit-exact.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from PIL import Image, ImageChops, ImageOps

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
CACHE = ROOT / 'build/skyway'
PREVIOUS = CACHE / 'landing'
WORK = CACHE / 'landing-6'
SITE = WORK / 'site'
STILLS = set("""
01-17 01-19 01-20 01-21 03-01 03-02 03-03 03-04 03-05 04-01 04-02 04-03 04-04
05-01 05-02 05-03 05-07 27-12 27-14 27-25 41-01 41-02 41-03 41-04 41-06 41-07
""".split())
SPHERES = ('Saloon', 'Stairs', 'Welcome')


def image(path, size):
    with Image.open(path) as src:
        assert src.mode == 'RGB' and src.size == size, (path, src.size)
        return Image.frombytes('RGB', size, src.tobytes())


def save(pic, name, **options):
    dest = SITE / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.partial' + dest.suffix)
    pic.save(tmp, **options)
    with Image.open(tmp) as check:
        check.load()
        assert check.size == pic.size and not check.getexif()
        if options.get('lossless'):
            assert not ImageChops.difference(check, pic).getbbox()
    tmp.replace(dest)


def panorama():
    for key in SPHERES:
        pic = image(WORK / 'spheres' / (key + '.png'), (6144, 3072))
        save(pic, f'Panoramas/{key}.jpg', quality=96, subsampling=0, optimize=True, progressive=True)
        print('Sphere', key, flush=True)


def gallery():
    rows = json.loads((CACHE / 'cinema/index.json').read_text())['gallery']
    pictures = {item['id']:item for item in rows if item['id'] in STILLS}
    assert set(pictures) == STILLS
    for key, row in sorted(pictures.items()):
        title = row['title']
        prefix = {'27': f'Night {int(key[-2:])} • ', '41': f'41.{key[-2:]} • '}.get(key[:2], '')
        stem = key[:2]+' '+prefix+title
        raw = WORK / 'raw' / (stem + '.png')
        if 'print' in row:
            pic = image(raw, (3840, 2208))
            save(pic, Path(row['print']).with_suffix('.webp'), lossless=True, method=5)
            pic = pic.resize((1920, 1104), Image.Resampling.LANCZOS)
        else:
            pic = image(raw, (1920, 1104))
        save(pic, row['file'], quality=95, subsampling=0, optimize=True, progressive=True)
        with Image.open(SITE / row['file']) as jpeg:
            save(jpeg.resize((480, 276), Image.Resampling.LANCZOS), f'cinema/thumb/{key}.webp', quality=82)
            # The inspector has its own smaller filmstrip, also used in search.
            tile = ImageOps.fit(jpeg, (242, 139), method=Image.Resampling.LANCZOS)
            save(tile, f'Atlas/stream/{key}.webp', quality=83, method=4)
        print(key, title, flush=True)


def packets(movie):
    """Compare compressed pictures, ignoring the container's new file offsets."""
    data = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'packet=pts,data_hash', '-show_data_hash', 'sha256',
        '-of', 'csv=p=0', movie
    ], text=True)
    return sorted((int(t), h) for t, h in (row.split(',') for row in data.splitlines()))


def walk():
    sys.path.insert(0, str(ROOT / 'scripts'))
    os.environ.update(WALK_REEL=str(WORK / 'walk'), KEEP='1', WIDTH='1920')
    import walk_movie as film

    original = PREVIOUS / 'walk'
    film.movie = SITE / 'A380 - Cabin walk.mp4'
    film.movie.parent.mkdir(parents=True, exist_ok=True)
    reels = []
    for first in range(1, film.n+1, 48):
        stop = min(first+48, film.n+1)
        dst = film.form(first, stop)
        if first > 288:
            src = original / dst.name
            assert src.is_file()
            if not dst.exists():
                dst.symlink_to(src)
            assert src.samefile(dst)
        else:
            assert not dst.is_symlink()
            if not dst.exists():
                for no in range(first, stop):
                    assert film.rm.test(no), f'Missing frame {no}'
            film.chunk(first, stop)
        reels.append(dst)
    film.assemble(reels, json.loads(film.sections.read_text()))
    old, new = packets(PREVIOUS / 'site' / film.movie.name), packets(film.movie)
    assert len(old) == len(new) == film.n
    assert [t for t, _ in old] == [t for t, _ in new]
    assert old[288:] == new[288:], 'Unchanged walk chapters were re-encoded'
    assert all(old[i] != new[i] for i in [96, 174, 237])
    print('Preserved all timestamps and', film.n - 288, 'video packets after the upper landing.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tasks', nargs='+', choices=('panorama','gallery','walk'))
    for task in parser.parse_args().tasks:
        {'panorama':panorama, 'gallery':gallery, 'walk':walk}[task]()
