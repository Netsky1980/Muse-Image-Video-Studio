from __future__ import annotations
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv('MUSE_STUDIO_DATA_DIR', ROOT / 'data')).resolve()
ASSET_DIR = DATA_DIR / 'assets' / 'images'
OUTPUT_DIR = DATA_DIR / 'outputs'
JOBS_FILE = DATA_DIR / 'jobs.json'
ASSETS_FILE = DATA_DIR / 'assets.json'

META_API_BASE_URL = os.getenv('META_API_BASE_URL', 'https://api.meta.ai/v1').rstrip('/')
META_IMAGE_MODEL = os.getenv('MUSE_IMAGE_MODEL', 'muse-image-2.0')
META_VIDEO_MODEL = os.getenv('MUSE_VIDEO_MODEL', 'muse-video-2.0')
META_API_KEY = os.getenv('MODEL_API_KEY', '')

SEEDANCE_API_BASE_URL = os.getenv('SEEDANCE_API_BASE_URL', 'https://api.seedance.nz').rstrip('/')
SEEDANCE_VIDEO_MODEL = os.getenv('SEEDANCE_MUSE_VIDEO_MODEL', 'zhenzhen-video-muse2')
SEEDANCE_API_KEY = os.getenv('SEEDANCE_API_KEY', '')

HOST = os.getenv('MUSE_STUDIO_HOST', '127.0.0.1')
PORT = int(os.getenv('MUSE_STUDIO_PORT', '8765'))
AUTH_TOKEN = os.getenv('MUSE_STUDIO_AUTH_TOKEN', '')
LOOPBACK_HOSTS = {'127.0.0.1', '::1', 'localhost'}
REQUEST_TIMEOUT = int(os.getenv('MUSE_STUDIO_REQUEST_TIMEOUT', '120'))
MAX_IMAGE_BYTES = int(os.getenv('MUSE_STUDIO_MAX_IMAGE_BYTES', str(30 * 1024 * 1024)))
MAX_DOWNLOAD_MB = int(os.getenv('MUSE_STUDIO_MAX_DOWNLOAD_MB', '512'))
MAX_DOWNLOAD_BYTES = MAX_DOWNLOAD_MB * 1024 * 1024
MAX_SEEDANCE_TOTAL_IMAGE_BYTES = 11 * 1024 * 1024
ALLOWED_IMAGE_MIME = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp'}

for p in (DATA_DIR, ASSET_DIR, OUTPUT_DIR):
    p.mkdir(parents=True, exist_ok=True)
