from __future__ import annotations
import base64
import mimetypes
from pathlib import Path
from typing import Any
from .. import config
from ..http_client import ProviderError, request_bytes, request_json

class SeedanceMuse2Provider:
    """Third-party Seedance.nz adapter. This is not the Meta-native API."""
    name = 'seedance'

    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        self.api_key = api_key if api_key is not None else config.SEEDANCE_API_KEY
        self.base_url = (base_url or config.SEEDANCE_API_BASE_URL).rstrip('/')
        if not self.api_key:
            raise ProviderError('SEEDANCE_API_KEY is not configured')

    @property
    def headers(self) -> dict[str, str]:
        return {'Authorization': f'Bearer {self.api_key}'}

    @staticmethod
    def to_data_uri(path: Path) -> str:
        mime = mimetypes.guess_type(path.name)[0] or 'image/png'
        encoded = base64.b64encode(path.read_bytes()).decode('ascii')
        return f'data:{mime};base64,{encoded}'

    def create_video(
        self,
        prompt: str,
        image_paths: list[Path],
        duration: int = 8,
        ratio: str = '9:16',
        previous_video_url: str | None = None,
    ) -> dict[str, Any]:
        total_bytes = sum(path.stat().st_size for path in image_paths)
        if total_bytes > config.MAX_SEEDANCE_TOTAL_IMAGE_BYTES:
            raise ProviderError('Seedance Muse Video 2 image references exceed 11 MiB total')
        body: dict[str, Any] = {
            'model': config.SEEDANCE_VIDEO_MODEL,
            'prompt': prompt,
            'aspect_ratio': ratio,
            'duration': duration,
            'resolution': '720p',
            'audio': True,
            'n': 1,
        }
        if previous_video_url:
            if image_paths:
                raise ProviderError('Seedance extend mode cannot be combined with local image refs in this adapter')
            body['generation_type'] = 'extend'
            body['metadata'] = {'video_url': [previous_video_url]}
        elif image_paths:
            body['images'] = [self.to_data_uri(path) for path in image_paths]
            body['generation_type'] = 'frame' if len(image_paths) == 1 else 'reference'
        return request_json('POST', f'{self.base_url}/v1/video/generations', self.headers, body)

    def get_video(self, task_id: str) -> dict[str, Any]:
        return request_json('GET', f'{self.base_url}/v1/video/generations/{task_id}', self.headers)

    def download_video_url(self, url: str, output_path: Path) -> Path:
        if not isinstance(url, str) or not url.startswith('https://'):
            raise ProviderError('Refusing to download video from a non-HTTPS URL')
        raw = request_bytes('GET', url, {})
        if not raw:
            raise ProviderError('Seedance video URL returned an empty file')
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(raw)
        return output_path
