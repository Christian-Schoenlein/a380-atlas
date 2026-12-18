"""Compare representative files from an A380 Flight static host to a release."""
import argparse
import gzip
import hashlib
from pathlib import Path
from urllib.parse import quote, urljoin
from urllib.request import Request, urlopen

# The web server may compress text on the wire. The binary files already
# have an internal format. Test the bytes Fetch, imports and media see.
def read(url, mime, *, span=None, total=0):
    headers = {'Accept-Encoding': 'gzip' if not span else 'identity'}
    if span:
        a, b = span
        headers['Range'] = f'bytes={a}-{b}'
    with urlopen(Request(url, headers=headers), timeout=45) as res:
        if span:
            if res.status != 206 or res.headers.get('Content-Range') != f'bytes {a}-{b}/{total}':
                raise ValueError(f'Host does not support seeking in {url}')
        elif res.status != 200:
            raise ValueError(f'Failed to fetch {url}')
        kind = res.headers.get_content_type()
        if mime and kind not in mime:
            raise ValueError(f'Unexpected MIME type {kind} for {url}')
        data = res.read()
        return gzip.decompress(data) if res.headers.get('Content-Encoding') == 'gzip' else data


def check(folder, url):
    root = folder.resolve(strict=True)
    remote = url if url.endswith('/') else url + '/'
    js = {'application/javascript', 'text/javascript'}
    targets = {
        '': {'text/html'}, 'app.js': js, 'ui.css': {'text/css'},
        'model.html': {'text/html'}, 'model.js': js,
        'air/air-worker.js': js, 'air/print-worker.js': js, 'details/decoder.js': js,
        'cinema/index.json': {'application/json'}, 'air/cruise.jet': None,
        'air/world.webp': {'image/webp'}, 'details/cabin.mesh': None,
        'air/tail.bin': None, 'sections/silhouettes.bin': None,
        'dawn/freewalk.bin': None, 'dawn/corridor/plan.bin': None, 'dawn/route.bin': None,
        'details/aisle.mesh': None, 'details/galley.mesh': None, 'details/washroom.mesh': None,
        'Panoramas/Entrance.jpg': {'image/jpeg'}, 'cinema/thumb/01-16.webp': {'image/webp'},
        'Atlas/stream/01-16.webp': {'image/webp'},
        'decks/decks.bin': None, 'decks/light.webp': {'image/webp'},
        'details/cargo.mesh': None, 'details/crew.mesh': None,
        'entertainment/alps.webp': {'image/webp'}, 'line/through/bed-1A.webp': {'image/webp'},
        'Atlas/stream/catalogue.bin': None, 'share.jpg': {'image/jpeg'}
    }
    for sound in (root / 'air').glob('flight-deck-*.flac'):
        targets[sound.relative_to(root).as_posix()] = {'audio/flac', 'audio/x-flac'}
    for name in sorted((root / 'code').glob('*.js'))[:2]:
        targets[name.relative_to(root).as_posix()] = js
    has_takes = (root / 'takes.html').is_file()
    if has_takes:
        targets.update({
            'takes.html': {'text/html'}, 'takes.js': js, 'takes.css': {'text/css'},
            'Panoramas/Welcome.jpg': {'image/jpeg'}, 'Panoramas/Stairs.jpg': {'image/jpeg'},
            'Panoramas/Saloon.jpg': {'image/jpeg'}, 'cinema/thumb/01-19.webp': {'image/webp'},
            'Atlas/stream/01-19.webp': {'image/webp'}, 'line/01-19.webp': {'image/webp'}
        })
    for name, mime in targets.items():
        local = root / (name or 'index.html')
        suffix = '?flight=2' if name.endswith('.jet') else '?pack=3' if name.endswith('.bin') else ''
        data = read(urljoin(remote, quote(name)) + suffix, mime)
        if hashlib.sha256(data).digest() != hashlib.sha256(local.read_bytes()).digest():
            raise ValueError(f'Host differs from {local}')
    clips = sorted(root.glob('*.mp4'))
    if len(clips) != 4:
        raise ValueError('Missing films')
    directory = root / 'entertainment'
    clips += sorted(directory.glob('*.mp4')) + sorted(directory.glob('*.m4a'))
    if len(clips) != 12:
        raise ValueError('Missing on-board media')
    if has_takes:
        clips.extend(root / 'takes' / f'{n}.mp4' for n in range(11))
    for movie in clips:
        mime = {'audio/mp4','audio/x-m4a'} if movie.suffix == '.m4a' else {'video/mp4'}
        name = movie.relative_to(root).as_posix()
        size = movie.stat().st_size
        with movie.open('rb') as fp:
            for start in [0, size // 2, size - 4096]:
                fp.seek(start)
                actual = read(urljoin(remote, quote(name)), mime,
                              span=(start, start + 4095), total=size)
                if actual != fp.read(4096):
                    raise ValueError(f'Bad video bytes for {movie.name}')
    print(f'{len(targets)} files match the web build. {len(clips)*3} byte ranges matched across all {len(clips)} media files.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('url', help='HTTP(S) URL of the directory containing index.html')
    options = parser.parse_args()
    check(options.folder, options.url)
