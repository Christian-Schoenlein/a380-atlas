"""Small mip levels for apron surfaces during the first interactive pass."""
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[2] / 'build' / 'skyway'
out = root / 'dawn'
out.mkdir(parents=True, exist_ok=True)
sizes = {'light': (768, 95), 'stand': (768, 91), 'sun': (1024, 97), 'noise': (512, 88)}
for src in sorted((root / 'Atlas' / 'stream').glob('apron-*.jpg')):
    w, quality = sizes[src.stem.split('-')[1]]
    with Image.open(src) as full:
        assert full.width == full.height and full.width >= w
        small = full.resize((w, w), Image.Resampling.LANCZOS)
    path = out / src.name
    small.save(path, quality=quality, optimize=True, subsampling=0)
    print(path.name, src.stat().st_size, path.stat().st_size)
