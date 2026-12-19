"""Bake the 360° storm environment with C++17, NumPy and Pillow.

Run ``python3 scripts/skyway/storm.py`` to build the Flight 7 texture.
The renderer works in linear RGB. Use --cells to build the optional storm
depth field for lightning.
"""

import argparse
from io import BytesIO
import os
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageFilter

SOURCE = Path(__file__).with_suffix(".cpp").resolve()
OUTPUT = SOURCE.parents[2] / "build" / "flight7" / "air" / "storm.webp"
CELLS = SOURCE.parents[2] / "viewer/skyway/flight/terrain/cells.webp"
WIDTH = 4096
SAMPLES = 6


def develop(radiance):
    """Compress bright edges with a smooth shoulder before encoding to sRGB."""
    if not np.isfinite(radiance).all() or radiance.min() < 0:
        raise ValueError("Invalid storm radiance")
    x = radiance * 0.62
    linear = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    srgb = np.where(linear < 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055)
    rgb = np.rint(srgb * 255).clip(0, 255).astype(np.uint8)

    # Pad the longitude seam before restoring fine detail for linear sampling.
    height, width = rgb.shape[:2]
    pad = 20
    wrapped = np.pad(rgb, ((0, 0), (pad, pad), (0, 0)), mode="wrap")
    image = Image.fromarray(wrapped).filter(ImageFilter.UnsharpMask(1.3, 29, 2))
    image = image.filter(ImageFilter.UnsharpMask(3.65, 36, 2))
    return image.crop((pad, 0, pad + width, height))


def encode(image):
    data = BytesIO()
    image.save(data, format="WEBP", quality=98, method=6)
    return data.getvalue()


def bake(directory, threads, cells=False):
    renderer = directory / "storm"
    raw = directory / "radiance.rgb"
    flags = ["-O3", "-std=c++17", "-ffast-math", "-pthread"]
    if platform.machine() == "arm64":
        flags.append("-mcpu=native")
    subprocess.run([os.environ.get("CXX", "c++"), *flags, SOURCE, "-o", renderer], check=True)
    width = WIDTH // 2 if cells else WIDTH
    command = [renderer, str(width), str(4 if cells else SAMPLES), str(threads), raw]
    if cells:
        command.append("--cells")
    subprocess.run(command, check=True)
    pixels = np.fromfile(raw, dtype=np.float32).reshape(width // 2, width, 3)
    if cells:
        values = np.uint8(np.rint(pixels.clip(0, 1) * 255))
        return encode(Image.fromarray(values))
    return encode(develop(pixels))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--cells", action="store_true", help="Build depth and exposure for the moving lightning")
    parser.add_argument("--threads", type=int, choices=range(1, 6), default=min(5, os.cpu_count() or 1))
    args = parser.parse_args()
    args.out = args.out or (CELLS if args.cells else OUTPUT)
    width = WIDTH // 2 if args.cells else WIDTH
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="storm-") as directory:
        data = bake(Path(directory), args.threads, args.cells)
    args.out.write_bytes(data)
    print(f"{args.out}  {width}×{width // 2}  {len(data):,} bytes")


if __name__ == "__main__":
    main()
