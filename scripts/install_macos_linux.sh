#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROFILE="${DSH_PROFILE:-web}"
command -v dsh >/dev/null 2>&1 || { echo "未找到 dsh 命令，请先安装 DeepSeek Harness CLI。" >&2; exit 1; }
mkdir -p "$HOME/.agents/skills/muse-image-video-production"
cp -R "$ROOT/skills/muse-image-video-production/." "$HOME/.agents/skills/muse-image-video-production/"
dsh plugin --profile "$PROFILE" add "$ROOT/plugin"
echo "Bundle 已安装到 Profile '$PROFILE'；Skill 已复制。请启动 bridge 并重启 DSH。"
