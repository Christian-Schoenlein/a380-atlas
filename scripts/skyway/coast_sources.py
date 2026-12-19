"""Source snapshots for coast.py. Downloads happen only when rebuilding the assets.

See docs/Terrain.txt. Contains modified Copernicus Sentinel data (2024).
The .luma digests identify decoded NAIP overview pixels, not entire COG files.
NYC Open Data, USGS and OurAirports update in place. To deliberately use a
newer version inspect the change and update the corresponding digest.
"""

import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import cv2 as cv
import numpy as np
import rasterio

NJ = "https://naipeuwest.blob.core.windows.net/naip/v002/nj/2019/nj_{}_2019/40074/m_{}"


def source(name):
    if name == "towers.json":
        query = urlencode(
            {
                "$select": "the_geom,height_roof,bin",
                "$where": "height_roof > 82",
                "$order": "height_roof DESC,bin ASC",
                "$limit": "16000",
            }
        )
        return "https://data.cityofnewyork.us/resource/5zhs-2jue.json?" + query
    if name == "runways.csv":
        return "https://davidmegginson.github.io/ourairports-data/runways.csv"
    if name.startswith("tl_2025_"):
        return "https://www2.census.gov/geo/tiger/TIGER2025/ROADS/" + name
    if name.startswith("USGS_1_"):
        tile = Path(name).stem.split("_")[-1]
        return f"https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current/{tile}/{name}"
    tile, layer = name.split("-")
    return (
        "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/"
        f"18/T/{tile[3:]}/2024/9/S2A_{tile}_20240903_0_L2A/{layer}"
    )


def fetch_county(data, key):
    path = data / (key + ".npz")
    if not path.exists():
        source = NJ.replace("/nj", "/ny") if key.startswith(("4007431_ne", "4007432_nw")) else NJ
        fgdc = source.format("fgdc", key) + ".txt"
        meta = urlopen(fgdc, timeout=30).read().decode("latin1")
        use = meta.split("Use_Constraints:")[1].split("Point_of_Contact:")[0].strip()
        if not use.startswith("None."):
            raise ValueError(fgdc + ": " + use)
        url = source.format("60cm", key) + ".tif"
        with (
            rasterio.Env(
                GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                GDAL_HTTP_TIMEOUT="60",
                GDAL_HTTP_MAX_RETRY="2",
                GDAL_HTTP_RETRY_DELAY="1",
            ),
            rasterio.open(url) as ds,
        ):
            assert ds.crs.to_epsg() in (26918, 32618) and ds.res[0] == 0.6
            img = ds.read(
                [1, 2, 3],
                out_shape=(3, round(ds.height / 4), round(ds.width / 4)),
                resampling=rasterio.enums.Resampling.bilinear,
            )
            # Take only the optical contrast of the 2.4 m overview.
            # Sentinel supplies the colours and large-scale land cover.
            lum = cv.cvtColor(img.transpose(1, 2, 0), cv.COLOR_RGB2GRAY)
            np.savez(path, img=lum, bounds=np.fromiter(ds.bounds, "d"))
        (data / (key + ".txt")).write_text(meta)
    with np.load(path) as arrays:
        digest = hashlib.sha256(arrays["img"].tobytes()).hexdigest()
    return digest


def sources(data):
    data.mkdir(parents=True, exist_ok=True)
    records = Path(__file__).with_name("coast.sha256").read_text().splitlines()

    def acquire(record):
        checksum, name = record.split()
        if name.endswith(".luma"):
            digest = fetch_county(data, Path(name).stem)
        else:
            dest = data / name
            if not dest.exists():
                tmp = dest.with_suffix(dest.suffix + ".tmp")
                subprocess.run(
                    ["curl", "-sLSf", "--max-time", "640", "--retry", "2", "-o", tmp, source(name)],
                    check=True,
                )
                tmp.replace(dest)
            with dest.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
        if checksum != digest:
            raise ValueError(f"Changed data for {name}. Expected {checksum}, got {digest}.")
        return name

    with ThreadPoolExecutor(4) as pool:
        files = list(pool.map(acquire, records))
    keys = [Path(name).stem for name in files if name.endswith(".luma")]
    paths = [data / name for name in files if name.endswith("_roads.zip")]
    return keys, paths
