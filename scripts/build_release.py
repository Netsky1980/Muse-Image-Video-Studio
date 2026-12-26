#!/usr/bin/env python3
"""Rebuild V1.7-B release artifacts from the repository source tree.

Run from the repository root:
    python scripts/build_release.py
    python scripts/build_release.py --verify   # verify existing checksums only
"""
from __future__ import annotations

import argparse
import hashlib
import io
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / 'release'

PLUGIN_DIR = 'Muse_Image2_Muse_Video2_DeepSeek_Harness_Plugin_V1.7B'
BRIDGE_DIR = 'Muse_Image2_Muse_Video2_V1.7B'
SKILL_DIR = 'muse-image-video-production'

# Files at the repository root that belong to the full plugin archive.
PLUGIN_ROOT_FILES = ['CHANGELOG.md', 'LICENSE', 'SECURITY.md']
# Repository docs excluded from release archives (repo-level maintenance docs).
REPO_ONLY_DOCS = {'docs/安全与代码审计报告.md'}

FIXED_MTIME = (2026, 12, 26, 0, 0, 0)


def _iter_files(base: Path, rel: str = ''):
    for item in sorted((base / rel).iterdir(), key=lambda p: p.name):
        cur = f'{rel}/{item.name}' if rel else item.name
        if item.is_dir():
            if item.name in {'__pycache__', 'data', 'output', 'outputs', '.git', '.venv', 'venv'}:
                continue
            yield from _iter_files(base, cur)
        elif item.is_file() and not item.name.endswith(('.pyc', '.pyo')):
            yield cur


def _write_zip(dest: Path, files: list[tuple[str, Path]]) -> None:
    with zipfile.ZipFile(dest, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for arcname, source in files:
            info = zipfile.ZipInfo(arcname, date_time=FIXED_MTIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, source.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def _write_tgz(dest: Path, files: list[tuple[str, Path]]) -> None:
    with tarfile.open(dest, 'w:gz') as archive:
        for arcname, source in files:
            data = source.read_bytes()
            info = tarfile.TarInfo(arcname)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ''
            archive.addfile(info, io.BytesIO(data))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def build() -> None:
    RELEASE.mkdir(parents=True, exist_ok=True)

    # 1. Full Harness plugin archive
    plugin_files: list[tuple[str, Path]] = []
    for name in PLUGIN_ROOT_FILES:
        plugin_files.append((f'{PLUGIN_DIR}/{name}', ROOT / name))
    plugin_files.append((f'{PLUGIN_DIR}/README.md', ROOT / 'docs/插件安装与使用.md'))
    for area in ('bridge', 'docs', 'plugin', 'scripts', 'skills', 'tests'):
        for rel in _iter_files(ROOT / area):
            if rel in REPO_ONLY_DOCS:
                continue
            plugin_files.append((f'{PLUGIN_DIR}/{area}/{rel}', ROOT / area / rel))
    _write_zip(RELEASE / f'{PLUGIN_DIR}.zip', plugin_files)

    # 2. Standalone Agent Skill archive
    skill_base = ROOT / 'skills' / SKILL_DIR
    skill_files = [(f'{SKILL_DIR}/{rel}', skill_base / rel) for rel in _iter_files(skill_base)]
    _write_zip(RELEASE / 'Muse_Image2_Muse_Video2_DeepSeek_Harness_Skill_V1.7B.zip', skill_files)

    # 3. Standalone Python Bridge archive
    bridge_base = ROOT / 'bridge'
    bridge_files: list[tuple[str, Path]] = []
    for name in ('.env.example', 'CHANGELOG.md', 'README.md', 'SECURITY.md'):
        bridge_files.append((f'{BRIDGE_DIR}/{name}', bridge_base / name))
    for area in ('app', 'docs', 'examples', 'schemas', 'scripts', 'tests'):
        for rel in _iter_files(bridge_base / area):
            bridge_files.append((f'{BRIDGE_DIR}/{area}/{rel}', bridge_base / area / rel))
    _write_zip(RELEASE / f'{BRIDGE_DIR}.zip', bridge_files)

    # 4. Cordis npm package
    plugin_base = ROOT / 'plugin'
    pkg_files = [
        ('package/index.js', plugin_base / 'index.js'),
        ('package/package.json', plugin_base / 'package.json'),
        ('package/README.md', plugin_base / 'README.md'),
        ('package/cordis.patch.yml', plugin_base / 'cordis.patch.yml'),
    ]
    _write_tgz(RELEASE / 'dsh-muse-image-video-studio-1.7.1.tgz', pkg_files)

    for artifact in sorted(RELEASE.glob('*.zip')) + sorted(RELEASE.glob('*.tgz')):
        checksum = _sha256_file(artifact)
        (RELEASE / f'{artifact.name}.sha256').write_text(f'{checksum}  {artifact.name}\n', encoding='utf-8')
        print(f'{artifact.name}: {checksum}')


def verify() -> None:
    ok = True
    for shafile in sorted(RELEASE.glob('*.sha256')):
        expected = shafile.read_text(encoding='utf-8').strip().split()[0]
        target = RELEASE / shafile.name[:-len('.sha256')]
        actual = _sha256_file(target) if target.is_file() else '<missing>'
        status = 'OK' if actual == expected else 'FAIL'
        print(f'{status}  {target.name}')
        ok = ok and actual == expected
    if not ok:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true', help='Verify SHA256 files only')
    args = parser.parse_args()
    verify() if args.verify else build()
