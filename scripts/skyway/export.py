"""Verify the standalone web tree and optionally build a root-level deployment ZIP.

The transport check and ZIP writer use only the standard library. --media
additionally compares all web prints and JPEGs with their master sources,
including the separately rendered forward landing.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
import zlib

TEXT = {'.html', '.css', '.js', '.svg', '.txt', '.json', '.vtt'}
ROOT = Path(__file__).resolve().parents[2]
LOCAL = re.compile(rb'/Users/|/home/[a-z][a-z0-9._-]+/|\.ts\.net\b|\.local\b',re.I)


def digest(source):
    h = hashlib.sha256()
    for b in iter(lambda: source.read(1024 * 1024), b''):
        h.update(b)
    return h.hexdigest()


def verify(root, manifest):
    entries = {}
    seen = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        h, name = line.split('  ', 1)
        if (not re.fullmatch('[a-f0-9]{64}', h)
                or name.casefold() in seen or name.startswith('/')
                or any(not part or part.startswith('.') for part in name.split('/'))):
            raise ValueError(f'Invalid manifest entry {name}')
        entries[name] = h
        seen.add(name.casefold())
    if not {'index.html','model.html','app.js','model.js','air/cruise.jet','cinema/index.json'}.issubset(entries):
        raise ValueError('Missing site entry point')
    tree = set()
    for f in root.rglob('*'):
        if f.is_symlink():
            raise ValueError(f'Symbolic link {f}')
        if not f.is_dir():
            tree.add(f.relative_to(root).as_posix())
    if set(entries) != tree:
        raise ValueError(str(tree.symmetric_difference(entries))[:500])
    size=0
    for name,h in entries.items():
        f = root/name
        with f.open('rb') as src:
            if digest(src) != h:
                raise ValueError(f'Transfer mismatch for {name}')
        size += f.stat().st_size
    print(len(entries), 'files,', f'{size:,}', 'bytes, SHA-256', hashlib.sha256(manifest.read_bytes()).hexdigest(), flush=True)
    return entries


def inspect(root, files):
    from PIL import Image, ImageChops
    from pypdf import PdfReader
    offline=ROOT/'output/A380 Light'
    overlays=[ROOT/'build/skyway'/key for key in ('landing-6','landing')]
    equal=jpg=lossless=0
    for name in sorted(files):
        f = root/name
        if f.suffix in ('.jpg','.png','.webp'):
            with Image.open(f) as im:
                if im.getexif() or LOCAL.search(str(im.info).encode()):
                    raise ValueError(f'Unexpected image metadata {name}')
                if name.startswith('line/'):
                    if im.mode!='RGBA' or im.getchannel('A').getextrema()!=(0,255):
                        raise ValueError(f'No silhouette {name}')
                if name.startswith('4K/'):
                    before=(offline/name).with_suffix('.png')
                    boarding=next((src for src in overlays if (src/'site'/name).is_file()),None)
                    if boarding:
                        before=boarding/'raw'/before.name
                        if before.name.startswith('41 '):
                            before,=before.parent.glob('41 41.* • '+before.name[3:])
                    lossless+=1
                elif f.suffix == '.jpg':
                    before=offline/name
                    before=next((src/'site'/name for src in overlays if (src/'site'/name).is_file()),before)
                    if name.startswith('Atlas/stream/'):
                        before=ROOT/'build/skyway/Atlas/stream'/f.name
                    if not before.is_file():
                        before=ROOT/'build/skyway'/name
                    jpg+=1
                else:
                    im.load()
                    continue
                with Image.open(before) as prior:
                    if prior.mode!=im.mode or prior.size!=im.size or ImageChops.difference(prior,im).getbbox() is not None:
                        raise ValueError(f'Pixels changed in {name}')
                    equal+=im.width*im.height
        elif f.suffix=='.pdf':
            doc=PdfReader(f)
            values = [str(doc.metadata), *(page.extract_text() for page in doc.pages)]
            if any(LOCAL.search(x.encode()) for x in values):
                raise ValueError(f'Local string in {name}')
        elif f.name in ('catalogue.bin','find.bin','radiance.bin','view.bin'):
            if LOCAL.search(zlib.decompress(f.read_bytes())):
                raise ValueError(f'Local string in {name}')
    gallery=json.loads((root/'cinema/index.json').read_text(encoding='utf-8'))['gallery']
    catalogue = json.loads(zlib.decompress((root/'Atlas/stream/catalogue.bin').read_bytes()))
    assert len(gallery)==len(catalogue['photos'])==485
    guides={f"line/{r['id']}.webp" for r in gallery}
    guides.add('line/through/walk-0.webp')
    data=catalogue['data']
    for kind,eyes in [('sit',data['eyes']),('bed',data['beds']['eyes'])]:
        guides.update(f"line/through/{kind}-{seat}.webp" for seat in eyes)
    assert len(guides)==1081 and guides=={n for n in files if n.startswith('line/')}
    for row in gallery:
        photo=catalogue['photos'][row['id']]
        assert row.get('print')==photo.get('print') and row['file']==photo['file'], row
        assert photo['thumb'] in files and f"cinema/thumb/{row['id']}.webp" in files, row
        for k in ('file','print'):
            if k in row:
                assert row[k] in files, row
    assert {row['print'] for row in gallery if 'print' in row}=={n for n in files if n.startswith('4K/')}
    print(f'{lossless} prints, {jpg} JPEGs, {equal:,} decoded pixels equal. {len(gallery)} gallery targets.')


def archive(root, entries, dest):
    if dest.exists():
        raise FileExistsError(dest)
    tmp = dest.with_name(dest.name+'.part')
    order = ['index.html'] + sorted(set(entries)-{'index.html'})
    with zipfile.ZipFile(tmp, 'x', allowZip64=True) as z:
        for name in order:
            f = root/name
            mode=zipfile.ZIP_DEFLATED if f.suffix in TEXT else zipfile.ZIP_STORED
            z.write(f,name,compress_type=mode,compresslevel=8 if mode==zipfile.ZIP_DEFLATED else None)
            # Unpack on hosts where the service runs under a different user.
            info=z.getinfo(name)
            info.create_system=3
            info.external_attr=0o100644 << 16
    with zipfile.ZipFile(tmp) as z:
        if order!=z.namelist():
            raise ValueError('Archive paths changed')
        for item in z.infolist():
            if item.external_attr >> 16 != 0o100644:
                raise ValueError(f'Unexpected file mode for {item.filename}')
            with z.open(item) as src:
                # Read every entry to EOF to validate the CRC and compare
                # every decompressed byte to the signed-off static files.
                if digest(src)!=entries[item.filename]:
                    raise ValueError('Archive mismatch in '+item.filename)
    tmp.rename(dest)
    with dest.open('rb') as src:
        sha=digest(src)
    print(f'{dest.name}  {dest.stat().st_size:,} bytes  SHA-256 {sha}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--media',action='store_true')
    parser.add_argument('--zip',type=Path)
    args=parser.parse_args()
    base=args.folder.resolve(strict=True)
    entries=verify(base,args.manifest or Path(str(base)+'.sha256'))
    if args.media:
        inspect(base,entries)
    if args.zip:
        archive(base,entries,args.zip)
