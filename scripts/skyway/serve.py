"""Loopback HTTP origin for A380 Flight behind Tailscale Serve.
Production files are ordinary static assets. This host is optional.
"""
import gzip
import re
import sys
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

TYPES = {
    '.js': 'application/javascript; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
    '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
    '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
    '.webp': 'image/webp', '.json': 'application/json', '.mp4': 'video/mp4', '.m4a': 'audio/mp4', '.flac': 'audio/flac',
    '.pdf': 'application/pdf', '.wasm': 'application/wasm', '.vtt': 'text/vtt; charset=utf-8',
    '.jet': 'application/octet-stream', '.bin': 'application/octet-stream',
    '.mesh': 'application/octet-stream', '.dem': 'application/octet-stream'
}
TEXT = {'.js', '.html', '.css', '.txt', '.svg', '.json', '.vtt'}


@lru_cache(maxsize=48)
def compressed(path, stamp):
    return gzip.compress(path.read_bytes(), compresslevel=6, mtime=0)


class Site(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'Flight'
    sys_version = ''
    timeout = 45

    def log_message(self, *args):
        pass

    def do_GET(self):
        try:
            self.send_file(True)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    def do_HEAD(self):
        self.send_file(False)

    def send_file(self, body):
        try:
            url = unquote(urlsplit(self.path).path, errors='strict')
            key = 'index.html' if url == '/' else url[1:]
            if key == 'behind-the-build':
                key += '.html'
            if not url.startswith('/') or any(p.startswith('.') or not p for p in key.split('/')):
                return self.send_error(404)
            p = (self.server.root / key).resolve(strict=True)
            if self.server.root not in p.parents or not p.is_file() or p.suffix not in TYPES:
                return self.send_error(404)
            stat = p.stat()
        except (OSError, ValueError):
            return self.send_error(404)
        ranges = self.headers.get('Range', '') if body else ''
        can_encode = p.suffix in TEXT and stat.st_size > 540
        encoding = self.headers.get('Accept-Encoding', '')
        zipped = can_encode and not ranges and bool(re.search(r'\bgzip\b(?!\s*;\s*q=0(?:\.0*)?\s*(?:$|,))', encoding))
        tag = '"%x-%x-%d"' % (stat.st_mtime_ns, stat.st_size, zipped)
        unchanged = tag in self.headers.get('If-None-Match', '').split(', ')
        payload = compressed(p, stat.st_mtime_ns) if zipped and not unchanged else None
        size = len(payload) if payload else stat.st_size
        lo, hi = 0, size - 1
        status = 200
        match = re.fullmatch(r'bytes=(\d{0,18})-(\d{0,18})', ranges)
        if unchanged:
            status = 304
        elif match and any(match.groups()) and self.headers.get('If-Range', tag) == tag:
            first, last = match.groups()
            if first:
                lo = int(first)
                hi = min(hi, int(last)) if last else hi
            else:
                lo = max(size - int(last), 0)
            if not 0 <= lo <= hi < size:
                self.send_response(416)
                self.send_header('Content-Range', 'bytes */%d' % size)
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            status = 206
        cache = 'no-cache' if p.suffix in TEXT else 'private, max-age=86400'
        if key.startswith('code/'):
            cache = 'private, max-age=31536000, immutable'
        self.send_response(status)
        self.send_header('ETag', tag)
        self.send_header('Cache-Control', cache)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if can_encode:
            self.send_header('Vary', 'Accept-Encoding')
        if status == 304:
            self.end_headers()
            return
        if status == 206:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (lo, hi, size))
        if zipped:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Length', str(hi - lo + 1))
        self.send_header('Content-Type', TYPES[p.suffix])
        self.end_headers()
        if not body:
            return
        if payload:
            self.wfile.write(payload)
            return
        with p.open('rb') as f:
            f.seek(lo)
            remaining = hi - lo + 1
            while remaining:
                data = f.read(min(remaining, 262144))
                if not data:
                    self.close_connection = True
                    break
                self.wfile.write(data)
                remaining -= len(data)


if __name__ == '__main__':
    root = Path(sys.argv[2]).resolve(strict=True)
    if not (root / 'index.html').is_file():
        raise SystemExit('Missing index.html')
    ThreadingHTTPServer.request_queue_size = 128
    with ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), Site) as server:
        server.root = root
        server.serve_forever()
