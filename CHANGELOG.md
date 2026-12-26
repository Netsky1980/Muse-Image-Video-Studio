# Changelog

## 2026-12-26 — V1.7-B security hardening (1–4)

- Bridge authentication: `MUSE_STUDIO_AUTH_TOKEN` enables Bearer token auth on all endpoints; binding a non-loopback `MUSE_STUDIO_HOST` without a token now fails fast. Plugin adds `authToken` config and sends the header automatically.
- Download safety: `http_client.request_bytes` streams responses with a configurable cap (`MUSE_STUDIO_MAX_DOWNLOAD_MB`, default 512 MiB) and checks `Content-Length` up front.
- Error hygiene: unexpected server exceptions return a generic 502 message and log the full traceback locally, avoiding local path disclosure.
- Storage concurrency: `store.py` adds an OS-level file lock (`.store.lock`) alongside the thread lock, preventing lost updates across multiple Bridge processes.
- Added 8 regression tests (auth, download limits, error hygiene, 3-process concurrent writes); total 48/48 passing. Release artifacts and checksums rebuilt.

## 2026-12-26 — V1.7-B maintenance

- Unpacked the complete source tree (`bridge/`, `plugin/`, `skills/`, `docs/`, `scripts/`, `tests/`) from the release archive into the repository for direct maintenance.
- Fixed Windows compatibility: use `fileURLToPath` in `tests/plugin.test.mjs`, and resolve `config.DATA_DIR` consistently in `bridge/app/pipeline.py`, `bridge/app/server.py` and the Python tests (19 failing tests on Windows now pass).
- Security hardening: enforce HTTPS in `SeedanceMuse2Provider.download_video_url` (blocks `file://` local file reads), reject negative `Content-Length` in the Bridge HTTP handler, and add regression tests.
- Added `scripts/build_release.py` to deterministically rebuild all four release artifacts and their SHA256 checksums; refreshed `release/` artifacts from the fixed source.
- Added GitHub Actions CI across Ubuntu and Windows; added `docs/安全与代码审计报告.md` and updated documentation.
- Automated test suite: 40/40 passing (9 Node + 31 Python, mocked providers).

## 1.7.1 — DeepSeek Harness Plugin distribution

- Added installable DSH Cordis Bundle (`plugin/package.json`, `plugin/cordis.patch.yml`).
- Added nine model-facing `muse_studio_*` tools, backed by the existing V1.7-B local HTTP Bridge.
- Added Agent Skill `muse-image-video-production` with prompt patterns and cost-safety rules.
- Included the complete V1.7-B Python Bridge and Windows/macOS/Linux install helpers.
- Added media upload directory allowlisting, size/MIME checks, job ID validation, request timeout and cancellation handling.
- Added Node plugin tests and documented real-Profile acceptance steps.
