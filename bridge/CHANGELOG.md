# Changelog

## V1.7-B

- Added Muse Image 2 image generation as an optional first-frame stage.
- Added Meta native Muse Video 2 API provider (`muse-video-2.0`).
- Added Seedance.nz Muse Video 2 provider (`zhenzhen-video-muse2`) as a separately configured adapter.
- Added Meta Files API upload and reusable `file_id` linkage for generated/imported image assets.
- Added first-frame, multi-reference and continuation modes with provider-specific field mapping.
- Added async task state persistence, status polling and MP4 download/archival.
- Added up-to-20-shot batch submission and partial-success reporting.
- Added V1.6 shot manifest importer.
- Added local browser-based workspace and API endpoints.
- Added 29 automated tests with mocked remote providers.
- Uses JSON persistence and Python standard library only.
- Added failed-job retry endpoint and UI action; retries reuse an already generated first frame when available.
- Synced Muse Image 2 first-frame dimensions to the selected video aspect ratio.
