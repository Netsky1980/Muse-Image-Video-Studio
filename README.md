# Muse Image 2 × Muse Video 2 · DeepSeek Harness Studio

面向 AI 人物 IP、时尚写真与短视频生产的 DeepSeek Harness 插件工程。

## Current release

- Plugin / Skill: V1.7-B
- Pipeline: Muse Image 2 → Muse Video 2
- Harness integration: Cordis Bundle + Tools + Agent Skill
- Local Bridge: Python service
- Providers: Meta Muse API and Seedance.nz adapter (separate provider contracts)

## Release artifacts

| File | Purpose |
|---|---|
| `release/Muse_Image2_Muse_Video2_DeepSeek_Harness_Plugin_V1.7B.zip` | Full Harness plugin, Python Bridge, Skill, install scripts, tests and docs |
| `release/Muse_Image2_Muse_Video2_DeepSeek_Harness_Skill_V1.7B.zip` | Standalone Agent Skill |
| `release/Muse_Image2_Muse_Video2_V1.7B.zip` | Standalone image-to-video Bridge |
| `release/dsh-muse-image-video-studio-1.7.1.tgz` | Cordis npm package |

SHA256 checksum files accompany each release artifact.

## Capabilities

1. Muse Image 2 first-frame generation / existing frame import.
2. Muse Video 2 image-to-video orchestration.
3. Separate Meta and Seedance.nz provider adapters.
4. Single and batch shot submission.
5. Task polling, retries and MP4 archiving.
6. V1.6 Shot Manifest import.
7. Harness tools and Skill for IP, prompt, framing and continuity workflows.

## Validation

- Harness Tool tests: 9/9 passed.
- Python Bridge regression tests: 29/29 passed.
- Total: 38 automated tests passed.
- Tests used mocked providers. Real paid image/video generation has not been validated with the user's API credentials.
- Final installation in the user's local Harness profile remains to be performed.

## Security

- Never commit API keys, access tokens, `.env` files, or generated private media.
- Configure credentials through environment variables / local secret management.
- Review the full plugin archive's `SECURITY.md` before enabling local file access.

## Installation

Download the full plugin ZIP from `release/`, extract it, then follow its `README.md` and `docs/安装和验收.md`.

## License

MIT for this repository's code and documentation unless a file states otherwise. Model services and third-party APIs remain subject to their own terms.
