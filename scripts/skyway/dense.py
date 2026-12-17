"""Lossless publishing pass for the larger 3D assets.

Works entirely in a second directory. An interrupted bake can be resumed.
Each emitted stream is inflated again and compared with its original.
The package step checks both digests before using a smaller file.
"""
import argparse
import ctypes as c
from ctypes.util import find_library
import hashlib
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import struct
import zlib


def setup(level):
    global compress, engine
    lib = c.CDLL(find_library("deflate") or "/opt/homebrew/lib/libdeflate.dylib")
    lib.libdeflate_alloc_compressor.restype = c.c_void_p
    engine = lib.libdeflate_alloc_compressor(level)
    if not engine:
        raise MemoryError("Cannot allocate libdeflate compressor")
    compress = lib.libdeflate_zlib_compress
    compress.argtypes = [c.c_void_p, c.c_char_p, c.c_size_t, c.c_void_p, c.c_size_t]
    compress.restype = c.c_size_t


def raw(blob):
    stream = zlib.decompressobj()
    data = stream.decompress(blob)
    if not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError("Not a single complete zlib stream")
    return data


def dense(blob):
    data = raw(blob)
    buf = c.create_string_buffer(len(blob))
    n = compress(engine, data, len(data), buf, len(buf))
    return buf[:n] if n and n < len(blob) else blob


def unpack(blob, mesh):
    if not mesh:
        return (raw(blob),)
    n, size1, size2 = struct.unpack_from("<III", blob)
    geo, light = raw(blob[12:12+n]), raw(blob[12+n:])
    if len(geo) != size1 or len(light) != size2:
        raise ValueError("Incorrect geometry or lighting size")
    return geo, light


def shrink(blob, mesh):
    if not mesh:
        return dense(blob)
    n, size1, size2 = struct.unpack_from("<III", blob)
    geo, light = dense(blob[12:12+n]), dense(blob[12+n:])
    return struct.pack("<III", len(geo), size1, size2) + geo + light


def encode(job):
    source, dest, key = job
    f = dest / key
    original = source.read_bytes()
    mesh = source.name.startswith("mesh-")
    if not mesh and original[:2] not in (b"\x78\x9c", b"\x78\xda", b"\x78\x5e", b"\x78\x01"):
        return key, None
    data = f.read_bytes() if f.exists() else shrink(original, mesh)
    if len(data) >= len(original):
        return key, None
    if unpack(original, mesh) != unpack(data, mesh):
        raise ValueError(f"{key} changed")
    if not f.exists():
        part = f.with_suffix(".part")
        part.write_bytes(data)
        part.rename(f)
    return key, [hashlib.sha256(v).hexdigest() for v in (original, data)] + [len(original), len(data)]


def bake(config):
    work, dest = config.work, config.destination
    source = work / "transfer/Atlas/transfer"
    index = json.loads((source / "index.json").read_text())
    jobs = []
    for group, folder in (("transfer", source), ("stream", work / "compact/Atlas/stream")):
        (dest / "Atlas" / group).mkdir(parents=True, exist_ok=True)
        for f in folder.glob("*.bin"):
            if group == "stream" and (f.stem in index or f.stem in {"catalogue", "samples"}):
                continue
            if f.stem != "travel-light" and f.stat().st_size >= 16384:
                jobs.append((f, dest, f"Atlas/{group}/{f.name}"))
    jobs.sort(key=lambda t: -t[0].stat().st_size)
    results = {}
    with ProcessPoolExecutor(config.jobs, initializer=setup, initargs=(config.level,)) as pool:
        for i, (key, stats) in enumerate(pool.map(encode, jobs), 1):
            if stats:
                results[key] = stats
            if i % 50 == 0 or i == len(jobs):
                print(i, "of", len(jobs), "read,", len(results), "smaller, bytes saved",
                      sum(v[2]-v[3] for v in results.values()), flush=True)
    (dest / "verified.json").write_text(json.dumps(results, sort_keys=True, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--work", type=Path, default=Path("build/skyway"))
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--level", type=int, default=12, choices=range(1, 13))
    bake(parser.parse_args())
