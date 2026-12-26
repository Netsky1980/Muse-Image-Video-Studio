from __future__ import annotations
import base64
import mimetypes
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config, store
from .http_client import ProviderError
from .providers import MetaMuseProvider, SeedanceMuse2Provider

VALID_RATIOS = {'16:9', '9:16', '4:3', '3:4', '1:1', '21:9'}
VALID_DURATIONS = set(range(4, 31))
IMAGE_SIZE_BY_RATIO = {'16:9': '1280x720', '9:16': '720x1280', '4:3': '960x720', '3:4': '720x960', '1:1': '720x720', '21:9': '1680x720'}
VALID_PROVIDERS = {'meta', 'seedance'}

class ValidationError(ValueError):
    pass

def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def _asset_path(asset: dict[str, Any]) -> Path:
    data_dir = config.DATA_DIR.resolve()
    path = (data_dir / asset['path']).resolve()
    if not path.is_relative_to(data_dir):
        raise ValidationError('Asset path escapes data directory')
    if not path.is_file():
        raise ValidationError(f"Asset file is missing: {asset.get('name', asset.get('id'))}")
    return path

def save_uploaded_asset(name: str, mime_type: str, b64_data: str, tags: list[str] | None = None) -> dict[str, Any]:
    if mime_type not in config.ALLOWED_IMAGE_MIME:
        raise ValidationError(f'Unsupported image MIME type: {mime_type}')
    if ',' in b64_data and b64_data.startswith('data:'):
        b64_data = b64_data.split(',', 1)[1]
    try:
        raw = base64.b64decode(b64_data, validate=True)
    except Exception as exc:
        raise ValidationError('Invalid base64 image data') from exc
    if not raw:
        raise ValidationError('Image payload is empty')
    if len(raw) > config.MAX_IMAGE_BYTES:
        raise ValidationError(f'Image exceeds {config.MAX_IMAGE_BYTES // (1024 * 1024)} MiB limit')
    suffix = config.ALLOWED_IMAGE_MIME[mime_type]
    clean_name = re.sub(r'[^\w.\-\u4e00-\u9fff]+', '_', Path(name or 'image').name, flags=re.UNICODE)[:80]
    asset_id = 'img_' + uuid.uuid4().hex[:12]
    filename = asset_id + suffix
    out = config.ASSET_DIR / filename
    out.write_bytes(raw)
    record = {
        'id': asset_id,
        'name': clean_name or filename,
        'mime_type': mime_type,
        'size_bytes': len(raw),
        'path': str(out.relative_to(config.DATA_DIR)).replace('\\', '/'),
        'tags': list(tags or []),
        'meta_file_id': None,
        'created_at': _now(),
    }
    store.save_asset(record)
    return record

def _resolve_assets(asset_ids: list[str]) -> list[tuple[dict[str, Any], Path]]:
    if not isinstance(asset_ids, list):
        raise ValidationError('image_asset_ids must be an array')
    if len(asset_ids) > 20:
        raise ValidationError('At most 20 image references are supported')
    found = []
    for asset_id in asset_ids:
        asset = store.get_asset(str(asset_id))
        if not asset:
            raise ValidationError(f'Unknown image asset: {asset_id}')
        found.append((asset, _asset_path(asset)))
    return found

def _build_prompt(prompt: str, labels: list[str], *, continuation: bool = False) -> str:
    lines = []
    if labels:
        lines.append('REFERENCE MAP:')
        for i, label in enumerate(labels, 1):
            lines.append(f'@Image{i} = {label}. Use this reference for visual identity and scene continuity.')
    if continuation:
        lines.append('Continue the previous video. Do not restart or repeat the preceding action; describe only what happens next and preserve continuity with its final frame.')
    lines.append('SHOT DIRECTION:')
    lines.append(prompt.strip())
    lines.append('CONTINUITY: Preserve the same adult character identity, facial structure, hairstyle, wardrobe, accessories, set geography, color palette and established visual style unless the shot direction explicitly changes them. Keep anatomy and movement physically plausible.')
    return '\n'.join(lines)

def _get_provider(name: str):
    if name == 'meta':
        return MetaMuseProvider()
    if name == 'seedance':
        return SeedanceMuse2Provider()
    raise ValidationError(f'Unsupported provider: {name}')

def _extract_task_id(response: dict[str, Any]) -> str:
    for key in ('id', 'video_id', 'task_id'):
        value = response.get(key)
        if isinstance(value, str) and value:
            return value
    for key in ('data', 'result', 'task'):
        obj = response.get(key)
        if isinstance(obj, dict):
            for id_key in ('id', 'video_id', 'task_id'):
                value = obj.get(id_key)
                if isinstance(value, str) and value:
                    return value
    raise ProviderError('Video API response did not include a task ID', payload=response)

def _find_video_url(payload: Any) -> str | None:
    if isinstance(payload, dict):
        for key in ('url', 'video_url', 'result_url'):
            value = payload.get(key)
            if isinstance(value, str) and value.startswith(('https://', 'http://')):
                return value
        for key in ('metadata', 'result', 'data', 'output', 'task'):
            found = _find_video_url(payload.get(key))
            if found:
                return found
    return None

def create_video_job(request: dict[str, Any]) -> dict[str, Any]:
    provider_name = str(request.get('provider', 'meta'))
    if provider_name not in VALID_PROVIDERS:
        raise ValidationError(f'provider must be one of {sorted(VALID_PROVIDERS)}')
    duration = request.get('duration', 8)
    if isinstance(duration, bool) or not isinstance(duration, int) or duration not in VALID_DURATIONS:
        raise ValidationError('duration must be a whole number from 4 to 30 seconds')
    ratio = str(request.get('ratio', '9:16'))
    if ratio not in VALID_RATIOS:
        raise ValidationError(f'ratio must be one of {sorted(VALID_RATIOS)}')
    video_prompt = str(request.get('video_prompt', '')).strip()
    if not video_prompt:
        raise ValidationError('video_prompt is required')
    mode = str(request.get('image_mode', 'existing'))
    if mode not in {'existing', 'generate'}:
        raise ValidationError("image_mode must be 'existing' or 'generate'")
    assets = _resolve_assets(request.get('image_asset_ids', []))
    image_prompt = str(request.get('image_prompt', '')).strip()
    if mode == 'generate' and not image_prompt:
        raise ValidationError('image_prompt is required when image_mode=generate')
    if mode == 'existing' and not assets and not (request.get('previous_video_id') or request.get('previous_video_url')):
        raise ValidationError('Select at least one existing image, generate a first frame, or provide a previous video for continuation')
    if mode == 'generate' and len(assets) > 19:
        raise ValidationError('Generated first frame plus references may not exceed 20 images')
    previous_video_id_raw = request.get('previous_video_id')
    previous_video_url_raw = request.get('previous_video_url')
    previous_video_id = previous_video_id_raw.strip() if isinstance(previous_video_id_raw, str) and previous_video_id_raw.strip() else None
    previous_video_url = previous_video_url_raw.strip() if isinstance(previous_video_url_raw, str) and previous_video_url_raw.strip() else None
    if provider_name == 'seedance' and previous_video_id and not previous_video_url:
        raise ValidationError('Seedance continuation requires previous_video_url; a Meta video_id cannot be used by Seedance')
    if previous_video_id and provider_name != 'meta':
        raise ValidationError('previous_video_id is supported only by the Meta provider')
    if previous_video_url and provider_name != 'seedance':
        raise ValidationError('previous_video_url is supported only by the Seedance provider')
    if (previous_video_id or previous_video_url) and mode == 'generate':
        raise ValidationError('Continuation mode does not generate a new first frame')
    if previous_video_url and assets:
        raise ValidationError('Seedance continuation mode does not accept image references in this adapter; clear selected images')

    job = store.create_job({
        'provider': provider_name,
        'project_id': request.get('project_id'),
        'character_id': request.get('character_id'),
        'shot_id': request.get('shot_id'),
        'purpose': request.get('purpose', 'other'),
        'status': 'preparing',
        'progress': 0,
        'image_mode': mode,
        'image_prompt': image_prompt,
        'video_prompt': video_prompt,
        'duration': duration,
        'ratio': ratio,
        'image_asset_ids': [a['id'] for a, _ in assets],
        'previous_video_id': previous_video_id,
        'previous_video_url': previous_video_url,
        'retry_of': request.get('retry_of'),
        'remote_task_id': None,
        'generated_first_frame_asset_id': None,
        'video_path': None,
        'video_url': None,
        'error': None,
        'history': [{'at': _now(), 'event': 'job_created'}],
    })

    try:
        image_records = list(assets)
        if mode == 'generate':
            meta_image = MetaMuseProvider()
            job['status'] = 'generating_first_frame'
            job['history'].append({'at': _now(), 'event': 'muse_image_generation_started'})
            store.save_job(job)
            image_bytes = meta_image.generate_image(image_prompt, size=IMAGE_SIZE_BY_RATIO[ratio], output_format='png', safety_identifier=str(request.get('safety_identifier', '')).strip() or None)
            generated_record = save_uploaded_asset(
                f"{job['id']}_first_frame.png", 'image/png', base64.b64encode(image_bytes).decode('ascii'),
                tags=['generated_first_frame', job['id']],
            )
            generated_path = _asset_path(generated_record)
            job['generated_first_frame_asset_id'] = generated_record['id']
            image_records.insert(0, (generated_record, generated_path))
            job['history'].append({'at': _now(), 'event': 'muse_image_generation_completed', 'asset_id': generated_record['id']})

        labels = []
        for i, (asset, _) in enumerate(image_records, 1):
            if i == 1:
                labels.append('the opening/first-frame composition; preserve this composition at the start of the clip')
            else:
                labels.append(asset.get('name') or f'reference image {i}')
        final_prompt = _build_prompt(video_prompt, labels, continuation=bool(previous_video_id or previous_video_url))
        job['compiled_video_prompt'] = final_prompt
        job['status'] = 'submitting_video'
        job['history'].append({'at': _now(), 'event': 'video_submission_started'})
        store.save_job(job)

        if provider_name == 'meta':
            provider = MetaMuseProvider()
            file_ids = []
            for asset, path in image_records:
                file_id = asset.get('meta_file_id')
                if not file_id:
                    file_id = provider.upload_file(path)
                    asset['meta_file_id'] = file_id
                    store.save_asset(asset)
                file_ids.append(file_id)
            result = provider.create_video(
                final_prompt, file_ids, duration=duration, ratio=ratio,
                previous_video_id=previous_video_id,
                safety_identifier=str(request.get('safety_identifier', '')).strip() or None,
            )
        else:
            provider = SeedanceMuse2Provider()
            result = provider.create_video(
                final_prompt, [path for _, path in image_records], duration=duration, ratio=ratio,
                previous_video_url=previous_video_url,
            )
        remote_id = _extract_task_id(result)
        remote_status = str(result.get('status', 'queued')).lower()
        job['remote_task_id'] = remote_id
        job['remote_response'] = result
        job['status'] = 'completed' if remote_status in {'completed', 'complete', 'success', 'succeeded'} else ('failed' if remote_status in {'failed', 'error'} else 'queued')
        job['progress'] = 100 if job['status'] == 'completed' else 0
        job['history'].append({'at': _now(), 'event': 'video_submitted', 'remote_task_id': remote_id})
        if job['status'] == 'completed':
            _download_completed(job, provider, result)
        job['updated_at'] = _now()
        return store.save_job(job)
    except Exception as exc:
        job['status'] = 'failed'
        job['error'] = str(exc)
        job['updated_at'] = _now()
        job['history'].append({'at': _now(), 'event': 'failed', 'error': str(exc)})
        store.save_job(job)
        raise

def _download_completed(job: dict[str, Any], provider: Any, remote: dict[str, Any]) -> None:
    out = config.OUTPUT_DIR / f"{job['id']}.mp4"
    if job['provider'] == 'meta':
        provider.download_video(job['remote_task_id'], out)
    else:
        url = _find_video_url(remote)
        if not url:
            # Seedance status payload may hold the URL, but initial submit normally does not.
            job['status'] = 'completed_remote'
            job['video_url'] = None
            return
        provider.download_video_url(url, out)
        job['video_url'] = url
    job['video_path'] = str(out.relative_to(config.DATA_DIR.resolve())).replace('\\', '/')
    job['status'] = 'completed'
    job['progress'] = 100
    job['history'].append({'at': _now(), 'event': 'video_downloaded', 'path': job['video_path']})

def refresh_job(job_id: str) -> dict[str, Any]:
    job = store.get_job(job_id)
    if not job:
        raise ValidationError('Job not found')
    if not job.get('remote_task_id'):
        return job
    if job['status'] in {'completed', 'failed'}:
        return job
    provider = _get_provider(job['provider'])
    remote = provider.get_video(job['remote_task_id'])
    job['remote_response'] = remote
    status = str(remote.get('status', 'unknown')).lower()
    job['progress'] = int(remote.get('progress') or (100 if status in {'completed', 'complete', 'success', 'succeeded', 'failed'} else 0))
    if status in {'completed', 'complete', 'success', 'succeeded'}:
        if job['provider'] == 'seedance':
            job['video_url'] = _find_video_url(remote)
        try:
            _download_completed(job, provider, remote)
        except Exception as exc:
            job['status'] = 'completed_remote'
            job['error'] = f'Video is complete remotely but local download failed: {exc}'
    elif status in {'failed', 'error', 'cancelled', 'canceled'}:
        job['status'] = 'failed'
        error = remote.get('error') or {}
        job['error'] = error.get('message') if isinstance(error, dict) else str(error)
    else:
        job['status'] = 'in_progress' if status in {'in_progress', 'processing', 'running'} else 'queued'
    job['updated_at'] = _now()
    job['history'].append({'at': _now(), 'event': 'status_refreshed', 'remote_status': status, 'progress': job['progress']})
    return store.save_job(job)

def retry_video_job(job_id: str) -> dict[str, Any]:
    old = store.get_job(job_id)
    if not old:
        raise ValidationError('Job not found')
    if old.get('status') != 'failed':
        raise ValidationError('Only failed jobs can be retried')
    generated_id = old.get('generated_first_frame_asset_id')
    if generated_id:
        image_asset_ids = [generated_id] + [x for x in old.get('image_asset_ids', []) if x != generated_id]
        image_mode = 'existing'
    elif old.get('image_asset_ids'):
        image_asset_ids = old['image_asset_ids']
        image_mode = 'existing'
    else:
        image_asset_ids = []
        image_mode = 'generate' if old.get('image_prompt') else 'existing'
    request = {
        'provider': old['provider'],
        'project_id': old.get('project_id'),
        'character_id': old.get('character_id'),
        'shot_id': old.get('shot_id'),
        'purpose': old.get('purpose', 'other'),
        'image_mode': image_mode,
        'image_prompt': old.get('image_prompt', ''),
        'image_asset_ids': image_asset_ids,
        'video_prompt': old.get('video_prompt', ''),
        'duration': old.get('duration', 8),
        'ratio': old.get('ratio', '9:16'),
        'previous_video_id': old.get('previous_video_id'),
        'previous_video_url': old.get('previous_video_url'),
        'retry_of': job_id,
    }
    return create_video_job(request)

def create_batch(request: dict[str, Any]) -> dict[str, Any]:
    shots = request.get('shots')
    if not isinstance(shots, list) or not shots or len(shots) > 20:
        raise ValidationError('shots must be an array containing 1 to 20 shot objects')
    results = []
    errors = []
    base = {k: v for k, v in request.items() if k != 'shots'}
    for index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            errors.append({'index': index, 'error': 'shot must be an object'})
            continue
        payload = dict(base)
        payload.update(shot)
        payload.setdefault('shot_id', f'SHOT-{index:02d}')
        try:
            job = create_video_job(payload)
            job['shot_id'] = payload['shot_id']
            store.save_job(job)
            results.append({'shot_id': payload['shot_id'], 'job_id': job['id'], 'status': job['status']})
        except Exception as exc:
            errors.append({'shot_id': payload.get('shot_id', f'SHOT-{index:02d}'), 'error': str(exc)})
    return {'created': len(results), 'failed': len(errors), 'jobs': results, 'errors': errors}
