"""Bake the daylight cloud transport and the atmosphere table for the Sky panel."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("build/flight7/air"))
    parser.add_argument("--threads", type=int, default=3, choices=range(1, 9))
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as scratch:
        renderer = Path(scratch) / "daylight"
        source = Path(__file__).with_suffix(".cpp")
        subprocess.run([os.environ.get("CXX", "clang++"), "-std=c++17", "-O3",
                        "-ffast-math", source, "-o", renderer], check=True)
        for name, width in [("sky", 0), ("clouds", 4096)]:
            data = Path(scratch) / f"{name}.f32"
            subprocess.run([renderer, str(width), "4", str(args.threads), data], check=True)
            pack(data, args.out / f"{name}.webp", width)


def pack(data, out, width):
    shape = (width // 2, width, 3) if width else (1024, 768, 3)
    pixels = np.memmap(data, dtype="<f", mode="r", shape=shape)
    if not np.isfinite(pixels).all() or pixels.min() < 0:
        raise ValueError(f"Invalid light in {data}")
    if width:
        encoded = np.sqrt(pixels)
    else:
        # Keep each angular sample independent at the edges of all 64 tiles.
        encoded = np.log2(1 + 64 * pixels) / 9
    rgb = np.rint(255 * np.clip(encoded, 0, 1)).astype("B")
    Image.fromarray(rgb).save(out, method=6, quality=94, lossless=not width)
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
