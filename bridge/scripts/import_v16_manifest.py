#!/usr/bin/env python3
"""Import a V1.6 shot/first-frame manifest into V1.7-B batch JSON.

Supported manifest example is in examples/v16_shot_manifest.example.json.
Local first_frame and reference_images paths are resolved relative to the manifest.
Imported images are copied into the V1.7-B local asset store.
"""
from __future__ import annotations
import argparse
import base64
import json
import mimetypes
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.pipeline import save_uploaded_asset, ValidationError  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description='Import V1.6 shot manifest into V1.7-B')
    parser.add_argument('--manifest', required=True, help='V1.6 JSON shot manifest')
    parser.add_argument('--output', default='v17b_batch_import.json', help='Output batch JSON')
    parser.add_argument('--provider', choices=['meta', 'seedance'], default='meta')
    args = parser.parse_args()
    manifest_path = Path(args.manifest).expanduser().resolve()
    if not manifest_path.is_file():
        parser.error(f'Manifest not found: {manifest_path}')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    shots = manifest.get('shots')
    if not isinstance(shots, list) or not shots:
        parser.error('Manifest must contain a non-empty shots array')
    out_shots = []
    failures = []
    for index, shot in enumerate(shots, 1):
        try:
            image_paths = []
            first_frame = shot.get('first_frame') or shot.get('image')
            if first_frame:
                image_paths.append(first_frame)
            image_paths.extend(shot.get('reference_images') or [])
            asset_ids = []
            for raw_path in image_paths:
                path = (manifest_path.parent / raw_path).resolve()
                if not path.is_file():
                    raise FileNotFoundError(f'Image not found: {path}')
                mime = mimetypes.guess_type(path.name)[0] or 'image/png'
                data = base64.b64encode(path.read_bytes()).decode('ascii')
                record = save_uploaded_asset(path.name, mime, data, tags=['v16_import', str(shot.get('shot_id') or index)])
                asset_ids.append(record['id'])
            video_prompt = shot.get('video_prompt') or shot.get('prompt')
            if not video_prompt:
                raise ValueError('Shot must include video_prompt or prompt')
            out_shots.append({
                'shot_id': shot.get('shot_id') or f'SHOT-{index:02d}',
                'image_mode': 'existing',
                'image_asset_ids': asset_ids,
                'video_prompt': video_prompt,
                'duration': int(shot.get('duration', shot.get('duration_seconds', 8))),
                'ratio': shot.get('ratio') or shot.get('aspect_ratio') or '9:16',
                'purpose': shot.get('purpose', 'ip'),
            })
        except Exception as exc:
            failures.append({'index': index, 'shot_id': shot.get('shot_id'), 'error': str(exc)})
    result = {
        'provider': args.provider,
        'image_mode': 'existing',
        'project_id': manifest.get('project_id'),
        'character_id': manifest.get('character_id'),
        'shots': out_shots,
        'import_failures': failures,
    }
    output = Path(args.output).expanduser().resolve()
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Imported {len(out_shots)} shots; failures: {len(failures)}')
    print(f'Wrote: {output}')
    if failures:
        for item in failures:
            print(f"- {item['shot_id'] or item['index']}: {item['error']}")
        return 2
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
