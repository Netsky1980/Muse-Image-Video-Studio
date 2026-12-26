# Security

- Meta and Seedance credentials remain in the Python Bridge process environment. Never place them in DSH Tool arguments, prompts, Skill files, package.json or `cordis.patch.yml`.
- The Bridge binds to `127.0.0.1` by default and has no authentication layer. Do not expose it on a LAN or public network without adding authentication and TLS.
- The DSH upload Tool reads only files under configured `mediaRoots`; when empty, only the Harness process working directory is allowed. PNG/JPEG/WEBP MIME types and `maxUploadMb` are enforced.
- The plugin does not execute shell commands or arbitrary scripts from model-provided arguments.
- Video job creation, batch submission and retry may incur provider charges. The included Skill requires clear user intent before submitting these actions.
- Protect `bridge/data/`, which contains images, video outputs, task history and provider response metadata.
