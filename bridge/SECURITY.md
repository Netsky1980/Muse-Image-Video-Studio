# Security Notes

- API Key must be supplied through environment variables (`MODEL_API_KEY`, `SEEDANCE_API_KEY`). Never hard-code keys into Python, HTML, JSON manifests or commit history.
- `/api/health` returns only booleans for configured providers; it never returns API Key values.
- The local server binds to `127.0.0.1` by default. Binding to a non-loopback address (`MUSE_STUDIO_HOST`) requires `MUSE_STUDIO_AUTH_TOKEN`, and all endpoints then require `Authorization: Bearer <token>`. Use TLS in front of the Bridge when exposing it beyond localhost, and enforce reverse-proxy rate limits.
- Local jobs/assets may include prompt text, image IDs, signed video URLs and generated media. Protect `data/` and back it up securely.
- Uploaded image files are limited to configured size and MIME allowlist. Filenames are normalized and storage paths are checked to remain inside the data directory.
- Downloaded video responses are streamed with a configurable cap (`MUSE_STUDIO_MAX_DOWNLOAD_MB`, default 512 MiB) and Seedance download URLs are restricted to HTTPS.
- Job/asset state is protected by both a thread lock and an OS-level file lock (`.store.lock`), so multiple Bridge processes sharing the same data directory do not corrupt JSON state.
- Unexpected server errors return a generic message; full tracebacks are written only to the local Bridge log.
- Seedance reference images are limited to 11 MiB total by the provider adapter. The 30 MiB local per-image upload cap is a UI/storage cap, not a promise that every provider accepts that size.
- Meta Files API uploads use `purpose=user_data` and request expiry after 30 days. The Meta Muse Video 2 docs state finished video jobs are retained for 30 days and Muse Video 2 is not covered by zero data retention. Check the provider data policy before submitting sensitive images.
- Only upload images, videos and audio that you are authorized to use. Respect the provider's content policies and platform terms.
