"""Order motion bits by visual importance, retaining every original float."""
import zlib
import numpy as np
from pathlib import Path
import json

root = Path(__file__).resolve().parents[2] / "build" / "skyway"
stream = root / "Atlas" / "stream"


def encode(name, data, kind):
    q = np.rint(data * 8192).astype('<i4')
    slope = np.diff(q, axis=0, prepend=np.int32(0))
    accel = np.diff(slope, axis=0, prepend=np.int32(0))
    assert np.abs(accel).max() < 32768
    estimate = (q.astype('<f4') / np.float32(8192))
    error = data.view('<i4') - estimate.view('<i4')
    assert np.array_equal(data.view('<i4'), estimate.view('<i4') + error)
    assert np.max(np.abs(data - estimate)) <= 1 / 16384
    for part, values, stride in [('pose', accel, 2), ('finish', error, 4)]:
        code = ((values << 1) ^ (values >> 31)).astype(f'<u{stride}')
        layers = code.view('B').reshape(*code.shape, stride).transpose(2, 1, 0)
        bits = zlib.compress(layers.tobytes(), level=9)
        target = root / "dawn" / (name + '-' + part + '.bin')
        target.write_bytes(bits)
        print(kind, part, values.shape, len(bits))


if __name__ == "__main__":
    meta = json.loads(zlib.decompress((stream / "catalogue.bin").read_bytes()))['data']['departure']
    a = zlib.decompress((stream / "samples.bin").read_bytes())
    animation = np.frombuffer(a, '<f4').reshape(meta['frames'], meta['width'])
    encode('wing', animation, 'departure')
