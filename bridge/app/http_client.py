from __future__ import annotations
import json
import mimetypes
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any
from . import config
from .config import REQUEST_TIMEOUT

class ProviderError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None, payload: Any = None):
        super().__init__(message)
        self.status = status
        self.payload = payload

def request_json(method: str, url: str, headers: dict[str, str], payload: dict[str, Any] | None = None, timeout: int = REQUEST_TIMEOUT) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req_headers = dict(headers)
    if body is not None:
        req_headers.setdefault('Content-Type', 'application/json')
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            if not raw:
                return {}
            return json.loads(raw.decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode('utf-8', errors='replace')
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = raw[:2000]
        raise ProviderError(f'HTTP {exc.code}: {detail}', status=exc.code, payload=detail) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f'Network error: {exc}') from exc
    except json.JSONDecodeError as exc:
        raise ProviderError(f'Provider returned invalid JSON: {exc}') from exc

def request_bytes(
    method: str,
    url: str,
    headers: dict[str, str],
    timeout: int = REQUEST_TIMEOUT,
    max_bytes: int = config.MAX_DOWNLOAD_BYTES,
) -> bytes:
    req = urllib.request.Request(url, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            declared = response.headers.get('Content-Length') if getattr(response, 'headers', None) else None
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise ProviderError(f'Download exceeds {max_bytes // (1024 * 1024)} MiB limit')
            chunks: list[bytes] = []
            total = 0
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ProviderError(f'Download exceeds {max_bytes // (1024 * 1024)} MiB limit')
                chunks.append(chunk)
            return b''.join(chunks)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')
        raise ProviderError(f'HTTP {exc.code}: {detail[:2000]}', status=exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f'Network error: {exc}') from exc

def upload_multipart(url: str, headers: dict[str, str], path: Path, field_name: str = 'file', extra_fields: dict[str, str] | None = None) -> dict[str, Any]:
    boundary = '----MuseStudio' + uuid.uuid4().hex
    chunks: list[bytes] = []
    for key, value in (extra_fields or {}).items():
        chunks.append(f'--{boundary}\r\n'.encode())
        chunks.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
    chunks.append(f'--{boundary}\r\n'.encode())
    chunks.append(f'Content-Disposition: form-data; name="{field_name}"; filename="{path.name}"\r\n'.encode())
    chunks.append(f'Content-Type: {mime}\r\n\r\n'.encode())
    chunks.append(path.read_bytes())
    chunks.append(f'\r\n--{boundary}--\r\n'.encode())
    body = b''.join(chunks)
    req_headers = dict(headers)
    req_headers['Content-Type'] = f'multipart/form-data; boundary={boundary}'
    req = urllib.request.Request(url, data=body, headers=req_headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')
        raise ProviderError(f'Upload HTTP {exc.code}: {detail[:2000]}', status=exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f'Upload network error: {exc}') from exc
