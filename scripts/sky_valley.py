"""Optional high-frequency surface detail for the Mont Blanc flyover.

Source: IGN, BD ORTHO®, Haute-Savoie 2025, via the Géoplateforme WMS.
See docs/Terrain.txt. Source digests are for the December 2026 mosaic.
"""

import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

import cv2 as cv
import numpy as np
from PIL import Image
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]

BASE = (
    "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&"
    "LAYERS=ORTHOIMAGERY.ORTHOPHOTOS.BDORTHO&STYLES=normal&CRS=EPSG:2154"
)
DIGESTS = {
    "983000-6544000.jpg": "5348b3be4a698a5c5b223b9886caba4548102afb89a6446779d2997bd72b89a1",
    "990000-6544000.jpg": "2146cd8a0d12cb6ceb3901bbaadaf8c21fae364aeae2d43d2622d9b2cbef58dc",
    "997000-6544000.jpg": "eb5b850c6b48375cd8fb87d7ef75b1df6825229198193e49154019470ad8c5eb",
    "983000-6537000.jpg": "2444f742d494c91dc39877001c3d6aecc19ed23eb602c03e9ba40cb3b0b47038",
    "990000-6537000.jpg": "df2c01fdcd7c32ffaf10f76fc1e5c1af1d36df63f44d5d04b40753592251d4f8",
    "997000-6537000.jpg": "6acdba0547b8fbf53cbabdafcc47e6909f14d90377b08145ff3a9adf559a319a",
    "983000-6530000.jpg": "306833a8ee20a4baae9179c4be7dc082bc6b6e1f54670c37068cde0c8441cd60",
    "990000-6530000.jpg": "9b2d9bac7bfebaac9557c08e4dd36d8dc9ccb83f249c2e4143e04414e8c5db8f",
    "997000-6530000.jpg": "adb4f352691a335e31d3ce8349561b6fcac456a6ee44b0c48542819bf2e10dd2",
}


def aerial(cache):
    cache.mkdir(exist_ok=True, parents=True)
    survey = np.zeros((10500, 10500), "uint8")
    for j in range(3):
        for i in range(3):
            x, y = 983000 + i * 7000, 6544000 - j * 7000
            name = f"{x}-{y}.jpg"
            tile = cache / name
            if tile.exists():
                raw = tile.read_bytes()
            else:
                url = (
                    BASE
                    + f"&BBOX={x},{y},{x + 7000},{y + 7000}&WIDTH=3500&HEIGHT=3500&FORMAT=image/jpeg"
                )
                with urlopen(url, timeout=80) as f:
                    raw = f.read()
            if hashlib.sha256(raw).hexdigest() != DIGESTS[name]:
                raise ValueError(f"IGN mosaic changed: {name}")
            img = cv.imdecode(np.frombuffer(raw, "B"), cv.IMREAD_GRAYSCALE)
            if img is None or img.shape != (3500, 3500):
                raise ValueError(f"Incomplete IGN image: {name}")
            if not tile.exists():
                tile.write_bytes(raw)
            survey[j * 3500 : (j + 1) * 3500, i * 3500 : (i + 1) * 3500] = img
    return survey


def slopes(photo, size=4096):
    # Reproject into a variable-pitch grid. One sample covers roughly 2.4 m
    # directly beneath the aircraft and more towards the Italian border.
    lon = np.linspace(-16600, 3000, 350)
    lat = np.linspace(-17500, 5200, 380)
    x, y = np.meshgrid(6 + (3113 + lon / 21.584) / 3600, 47 - (4202 + lat / 30.875) / 3600)
    east, north = Transformer.from_crs(4326, 2154, always_xy=True).transform(x, y)
    axis = (np.arange(size) + 0.5) / size
    e = 4200 * np.tan((axis - 0.5) * 2.26) - 7000
    s = 5000 * np.tan((axis - 0.435) * 2.09) - 10000
    u, v = np.meshgrid(
        np.interp(e, lon, np.arange(len(lon))).astype("f"),
        np.interp(s, lat, np.arange(len(lat))).astype("f"),
    )
    col = (cv.remap(east, u, v, cv.INTER_LINEAR).astype("f") - 983000) * 0.5 - 0.5
    row = (6551000 - cv.remap(north, u, v, cv.INTER_LINEAR).astype("f")) * 0.5 - 0.5
    assert min(col.min(), row.min()) > 0 and max(col.max(), row.max()) < 10500
    # Match the aerial pixel footprint to the satellite field at the boundary.
    del u, v
    grid = cv.remap(photo, col, row, cv.INTER_CUBIC)
    px = cv.remap(cv.GaussianBlur(photo, (5, 5), 0.94), col, row, cv.INTER_LINEAR)
    fx = np.gradient(e)[None, :]
    fy = np.gradient(s)[:, None]
    radius = np.sqrt(fx * fy)
    fade = np.clip((radius - 2.85) * 0.264, 0, 1).astype("f")
    lum = np.log1p((grid * (1 - fade) + px * fade) * 0.021)

    def blur(a, w):
        return cv.GaussianBlur(a, (0, 0), w)

    # Avoid introducing unrelated illumination into the relit mountains.
    valid = (grid > 3) & (grid < 254)
    strength = np.clip((blur(valid.astype("f"), 5) - 0.69) * 5.0, 0, 1)
    strength *= np.clip((axis * (1 - axis) - 0.009) * 14.0, 0, 1)[None, :]
    strength *= np.clip((axis * (1 - axis) - 0.009) * 14.0, 0, 1)[:, None]
    high = lum - blur(lum, 1.18)
    textures = lum - blur(lum, 6.4)
    detail = high * 0.58 + textures * 0.85 + (lum - 1.11) * 0.19
    return np.clip(128.5 + detail * 204 * strength, 0, 255).astype("B")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "build/ign-74-2025")
    parser.add_argument("--out", type=Path, default=ROOT / "viewer/skyway/flight/terrain")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    cv.setNumThreads(4)
    detail = slopes(aerial(args.cache))
    pixels = cv.resize(detail, (3584, 3584), interpolation=cv.INTER_AREA)
    Image.fromarray(pixels).save(args.out / "chamonix.webp", quality=58, method=5)


if __name__ == "__main__":
    main()
