from __future__ import annotations
import base64
import json
import os
from pathlib import Path
from typing import Any
from .. import config
from ..http_client import ProviderError, request_bytes, request_json, upload_multipart

class MetaMuseProvider:
    """Official Meta Model API adapter for Muse Image 2 + Muse Video 2."""
    name = 'meta'

    def __init__(self, api_key: str | None = None, base_url: str | None = None):
        self.api_key = api_key if api_key is not None else config.META_API_KEY
        self.base_url = (base_url or config.META_API_BASE_URL).rstrip('/')
        if not self.api_key:
            raise ProviderError('MODEL_API_KEY is not configured')

    @property
    def headers(self) -> dict[str, str]:
        return {'Authorization': f'Bearer {self.api_key}'}

    def generate_image(self, prompt: str, size: str = '720x1280', output_format: str = 'png', safety_identifier: str | None = None) -> bytes:
        body = {'model': config.META_IMAGE_MODEL, 'prompt': prompt, 'size': size, 'n': 1, 'output_format': output_format}
        if safety_identifier:
            body['safety_identifier'] = safety_identifier[:64]
        result = request_json(
            'POST', f'{self.base_url}/images/generations', self.headers, body,
        )
        data = result.get('data') or []
        if not data or not data[0].get('b64_json'):
            raise ProviderError('Muse Image 2 response did not contain data[0].b64_json', payload=result)
        try:
            return base64.b64decode(data[0]['b64_json'], validate=True)
        except (ValueError, TypeError) as exc:
            raise ProviderError('Muse Image 2 returned invalid base64 image data') from exc

    def upload_file(self, path: Path) -> str:
        result = upload_multipart(
            f'{self.base_url}/files', self.headers, path,
            extra_fields={'purpose': 'user_data', 'expires_after[anchor]': 'created_at', 'expires_after[seconds]': '2592000'},
        )
        file_id = result.get('id')
        if not isinstance(file_id, str) or not file_id:
            raise ProviderError('Meta Files API response has no file id', payload=result)
        return file_id

    def create_video(
        self,
        prompt: str,
        file_ids: list[str],
        duration: int = 8,
        ratio: str = '9:16',
        previous_video_id: str | None = None,
        reference_video_ids: list[str] | None = None,
        reference_audio_ids: list[str] | None = None,
        safety_identifier: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            'model': config.META_VIDEO_MODEL,
            'prompt': prompt,
            'duration': duration,
            'ratio': ratio,
            'resolution': '720p',
        }
        if file_ids:
            body['reference_images'] = [{'file_id': file_id} for file_id in file_ids]
        if previous_video_id:
            body['previous_video'] = {'video_id': previous_video_id}
        if reference_video_ids:
            body['reference_videos'] = [{'video_id': item} for item in reference_video_ids]
        if reference_audio_ids:
            body['reference_audios'] = [{'file_id': item} for item in reference_audio_ids]
        if safety_identifier:
            body['safety_identifier'] = safety_identifier[:64]
        return request_json('POST', f'{self.base_url}/videos', self.headers, body)

    def get_video(self, video_id: str) -> dict[str, Any]:
        return request_json('GET', f'{self.base_url}/videos/{video_id}', self.headers)

    def download_video(self, video_id: str, output_path: Path) -> Path:
        raw = request_bytes('GET', f'{self.base_url}/videos/{video_id}/content', self.headers)
        if not raw:
            raise ProviderError('Meta video content endpoint returned an empty file')
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(raw)
        return output_path
