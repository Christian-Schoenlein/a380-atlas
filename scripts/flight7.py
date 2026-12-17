"""Rebuild the Flight 7 browser code using verified, pre-rendered release data."""
import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.parse import quote
import http.client
import threading

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build' / 'flight7'
HOST = 'a380.christianschoenlein.de'
AGENT = 'A380-Atlas/7 (Flight asset installer; +https://github.com/Christian-Schoenlein/a380-atlas)'
workers = threading.local()

def download(name, target):
    # Reuse one HTTPS connection per worker across the many small assets.
    if not hasattr(workers, 'connection'):
        workers.connection = http.client.HTTPSConnection(HOST, timeout=120)
    conn = workers.connection
    try:
        conn.request('GET', '/' + quote(name), headers={'User-Agent': AGENT})
        with conn.getresponse() as response, target.open('wb') as out:
            if response.status != 200:
                raise OSError(f'HTTP {response.status} for {name}')
            shutil.copyfileobj(response, out, length=256*1024)
            if response.length:
                raise OSError(f'Incomplete transfer for {name}')
    except (OSError, http.client.HTTPException):
        conn.close()
        raise


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def restore(line, source):
    expected, name = line.split('  ', 1)
    target = OUT / name
    if not target.resolve().is_relative_to(OUT.resolve()) or target.is_symlink():
        raise ValueError(name)
    if target.is_file() and digest(target) == expected:
        return
    target.parent.mkdir(exist_ok=True, parents=True)
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
                copy = Path(tmp) / 'data'
                if source:
                    shutil.copyfile(source / name, copy)
                else:
                    download(name, copy)
                if digest(copy) != expected:
                    raise ValueError('Flight 7 asset checksum mismatch for ' + name)
                os.replace(copy, target)
            return
        except (OSError, http.client.HTTPException):
            if source or attempt == 2:
                raise
            time.sleep(2**attempt)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--from-folder', type=Path, help='Extracted Flight 7 site')
    source.add_argument('--download', action='store_true', help='Fetch about 4.5 GB from the public site')
    source.add_argument('--code-only', action='store_true', help='Recompile after an initial restore')
    args = parser.parse_args()
    if not args.code_only:
        files = (ROOT / 'docs/Flight7.sha256').read_text().splitlines()
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            jobs = pool.map(lambda line: restore(line, args.from_folder), files)
            for i, _ in enumerate(jobs, 1):
                if i % 250 == 0 or i == len(files):
                    print(f'{i}/{len(files)} assets verified', flush=True)
    env = dict(os.environ, FOLDER=str(OUT), FLIGHT7_ASSETS='1')
    for flag in ('DEBUG','TEST','PROOF','RUSHES'):
        env.pop(flag, None)
    subprocess.run(['node', 'viewer/skyway/build.mjs'], cwd=ROOT, env=env, check=True)

if __name__ == '__main__':
    main()
