from __future__ import annotations
import base64
import hmac
import json
import mimetypes
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import config, store
from .pipeline import (
    ValidationError, create_batch, create_video_job, refresh_job, retry_video_job, save_uploaded_asset,
)

STATIC_DIR = Path(__file__).resolve().parent / 'static'
TEMPLATE_DIR = Path(__file__).resolve().parent / 'templates'

class Handler(BaseHTTPRequestHandler):
    server_version = 'MuseStudio/1.7B'

    def log_message(self, fmt, *args):
        print('[MuseStudio] ' + fmt % args)

    def _send(self, status: int, body: bytes, content_type: str = 'application/json; charset=utf-8', extra_headers: dict[str, str] | None = None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value):
        self._send(status, json.dumps(value, ensure_ascii=False).encode('utf-8'))

    def _authorized(self) -> bool:
        token = config.AUTH_TOKEN
        if not token:
            return True
        header = self.headers.get('Authorization', '')
        expected = f'Bearer {token}'
        if hmac.compare_digest(header, expected):
            return True
        self._json(401, {'error': 'Unauthorized'})
        return False

    def _body(self):
        length = int(self.headers.get('Content-Length', '0'))
        if length < 0:
            raise ValueError('Invalid Content-Length')
        if length > 80 * 1024 * 1024:
            raise ValueError('Request body exceeds 80 MiB')
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode('utf-8')) if raw else {}
        except json.JSONDecodeError as exc:
            raise ValueError('Request body must be valid JSON') from exc

    def do_GET(self):
        if not self._authorized():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        if path == '/':
            self._serve_static(TEMPLATE_DIR / 'index.html', 'text/html; charset=utf-8')
            return
        if path.startswith('/static/'):
            name = Path(unquote(path[len('/static/'):])).name
            target = STATIC_DIR / name
            if not target.is_file():
                self._json(404, {'error': 'Static file not found'})
                return
            mime = mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
            self._serve_static(target, mime + ('; charset=utf-8' if mime.startswith('text/') or 'javascript' in mime else ''))
            return
        if path == '/api/health':
            self._json(200, {
                'ok': True, 'version': '1.7-B',
                'meta_image_key_configured': bool(config.META_API_KEY),
                'meta_video_key_configured': bool(config.META_API_KEY),
                'seedance_key_configured': bool(config.SEEDANCE_API_KEY),
                'providers': ['meta', 'seedance'],
            })
            return
        if path == '/api/assets':
            self._json(200, {'assets': store.list_assets()})
            return
        if path == '/api/jobs':
            self._json(200, {'jobs': store.list_jobs()})
            return
        m = re.fullmatch(r'/api/jobs/([\w-]+)', path)
        if m:
            job = store.get_job(m.group(1))
            self._json(200, job) if job else self._json(404, {'error': 'Job not found'})
            return
        m = re.fullmatch(r'/api/assets/([\w-]+)/file', path)
        if m:
            asset = store.get_asset(m.group(1))
            if not asset:
                self._json(404, {'error': 'Asset not found'})
                return
            data_dir = config.DATA_DIR.resolve()
            target = (data_dir / asset['path']).resolve()
            if not target.is_relative_to(data_dir) or not target.is_file():
                self._json(404, {'error': 'Asset file unavailable'})
                return
            mime = asset.get('mime_type', 'application/octet-stream')
            self._send(200, target.read_bytes(), mime, {'Content-Disposition': f'inline; filename="{Path(asset["name"]).name}"'})
            return
        m = re.fullmatch(r'/api/jobs/([\w-]+)/download', path)
        if m:
            job = store.get_job(m.group(1))
            if not job:
                self._json(404, {'error': 'Job not found'})
                return
            rel = job.get('video_path')
            if not rel:
                self._json(409, {'error': 'Video has not been downloaded locally', 'video_url': job.get('video_url')})
                return
            data_dir = config.DATA_DIR.resolve()
            target = (data_dir / rel).resolve()
            if not target.is_relative_to(data_dir) or not target.is_file():
                self._json(404, {'error': 'Local video file not found'})
                return
            self._send(200, target.read_bytes(), 'video/mp4', {'Content-Disposition': f'attachment; filename="{job["id"]}.mp4"'})
            return
        self._json(404, {'error': 'Not found'})

    def _serve_static(self, path: Path, content_type: str):
        self._send(200, path.read_bytes(), content_type)

    def do_POST(self):
        if not self._authorized():
            return
        path = urlparse(self.path).path
        try:
            body = self._body()
            if path == '/api/assets':
                asset = save_uploaded_asset(
                    str(body.get('name', 'image')), str(body.get('mime_type', 'image/png')),
                    str(body.get('data_base64', '')), body.get('tags') or [],
                )
                self._json(201, asset)
                return
            if path == '/api/jobs':
                job = create_video_job(body)
                self._json(201, job)
                return
            if path == '/api/batches':
                result = create_batch(body)
                self._json(207 if result['failed'] else 201, result)
                return
            m = re.fullmatch(r'/api/jobs/([\w-]+)/refresh', path)
            if m:
                self._json(200, refresh_job(m.group(1)))
                return
            m = re.fullmatch(r'/api/jobs/([\w-]+)/retry', path)
            if m:
                self._json(201, retry_video_job(m.group(1)))
                return
        except ValidationError as exc:
            self._json(400, {'error': str(exc)})
            return
        except Exception:
            traceback.print_exc()
            self._json(502, {'error': 'Internal server error; see Bridge logs for details'})
            return
        self._json(404, {'error': 'Not found'})

def main():
    if config.HOST not in config.LOOPBACK_HOSTS and not config.AUTH_TOKEN:
        raise SystemExit(
            'Refusing to bind a non-loopback address without MUSE_STUDIO_AUTH_TOKEN. '
            'Set MUSE_STUDIO_AUTH_TOKEN to a strong secret before exposing the Bridge.'
        )
    httpd = ThreadingHTTPServer((config.HOST, config.PORT), Handler)
    auth_note = ' (Bearer token authentication enabled)' if config.AUTH_TOKEN else ''
    print(f'Muse Image 2 × Muse Video 2 Studio V1.7-B: http://{config.HOST}:{config.PORT}{auth_note}')
    print('Press Ctrl+C to stop.')
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()

if __name__ == '__main__':
    main()
