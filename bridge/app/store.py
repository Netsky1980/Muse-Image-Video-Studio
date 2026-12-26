from __future__ import annotations
import json
import os
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from . import config

_LOCK = threading.RLock()


@contextmanager
def _exclusive_lock():
    """Serialize access across threads (RLock) and processes (advisory file lock)."""
    with _LOCK:
        lock_path = config.DATA_DIR / '.store.lock'
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open('a+b') as fh:
            if fh.seek(0, os.SEEK_END) == 0:
                fh.write(b'\0')
                fh.flush()
            fh.seek(0)
            if os.name == 'nt':
                import msvcrt
                for attempt in range(40):
                    try:
                        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                        break
                    except OSError:
                        if attempt == 39:
                            raise
                        time.sleep(0.05)
                try:
                    yield
                finally:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def _read(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, list) else []
    except (OSError, json.JSONDecodeError):
        return []

def _write(path: Path, value: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)

def list_jobs() -> list[dict[str, Any]]:
    with _exclusive_lock():
        return sorted(_read(config.JOBS_FILE), key=lambda x: x.get('created_at', ''), reverse=True)

def get_job(job_id: str) -> dict[str, Any] | None:
    with _exclusive_lock():
        return next((x for x in _read(config.JOBS_FILE) if x.get('id') == job_id), None)

def save_job(job: dict[str, Any]) -> dict[str, Any]:
    with _exclusive_lock():
        jobs = _read(config.JOBS_FILE)
        found = False
        for i, old in enumerate(jobs):
            if old.get('id') == job.get('id'):
                jobs[i] = job
                found = True
                break
        if not found:
            jobs.append(job)
        _write(config.JOBS_FILE, jobs)
    return job

def create_job(record: dict[str, Any]) -> dict[str, Any]:
    record = dict(record)
    record.setdefault('id', 'job_' + uuid.uuid4().hex[:12])
    record.setdefault('created_at', now_iso())
    record.setdefault('updated_at', record['created_at'])
    return save_job(record)

def list_assets() -> list[dict[str, Any]]:
    with _exclusive_lock():
        return sorted(_read(config.ASSETS_FILE), key=lambda x: x.get('created_at', ''), reverse=True)

def get_asset(asset_id: str) -> dict[str, Any] | None:
    with _exclusive_lock():
        return next((x for x in _read(config.ASSETS_FILE) if x.get('id') == asset_id), None)

def save_asset(record: dict[str, Any]) -> dict[str, Any]:
    with _exclusive_lock():
        assets = _read(config.ASSETS_FILE)
        updated = False
        for index, old in enumerate(assets):
            if old.get('id') == record.get('id'):
                assets[index] = record
                updated = True
                break
        if not updated:
            assets.append(record)
        _write(config.ASSETS_FILE, assets)
    return record
