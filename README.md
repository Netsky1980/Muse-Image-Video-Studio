# Muse Image 2 × Muse Video 2 · DeepSeek Harness Studio

面向 AI 人物 IP、时尚写真与短视频生产的 DeepSeek Harness 插件工程。

- **当前版本**：V1.7-B（含 2026-12-26 维护补丁）
- **管线**：Muse Image 2 → Muse Video 2
- **集成形态**：Cordis Bundle + Tools + Agent Skill + Python Bridge
- **Provider**：Meta 官方 Muse API 与 Seedance.nz 适配器（独立契约）

## 仓库结构

源码已直接从发布包解包到仓库根目录，可直接开发、测试与打包：

```text
├── plugin/          # DSH Cordis Bundle（9 个 muse_studio_* Tools）
├── skills/          # Agent Skill：muse-image-video-production
├── bridge/          # Python Bridge：Web/API、Meta/Seedance Provider、单元测试
├── scripts/         # 安装助手、全量测试、发布包重建脚本
├── tests/           # Node Tool 单元测试
├── docs/            # 安装验收、架构说明、安全与代码审计报告
├── release/         # 发布产物及 SHA256 校验文件
└── .github/workflows/  # 多平台 CI
```

## 快速开始

1. 在 `bridge/` 配置环境变量（参考 `bridge/.env.example`），至少准备 `MODEL_API_KEY` 或 `SEEDANCE_API_KEY`：
   ```bash
   cd bridge
   python -m app.server          # 默认 http://127.0.0.1:8765
   ```
2. 安装 DSH Bundle 与 Skill：
   ```bash
   ./scripts/install_macos_linux.sh   # macOS / Linux
   # 或 PowerShell: ./scripts/install_windows.ps1
   ```
3. 重启对应 DSH Profile，按 [插件安装与使用](docs/插件安装与使用.md) 与 [安装和验收](docs/安装和验收.md) 完成验收。

> Bridge 默认只绑定 `127.0.0.1`；若改为非 loopback 地址，必须配置 `MUSE_STUDIO_AUTH_TOKEN`，否则拒绝启动，插件通过 `authToken` 发送 Bearer Token。详见 [SECURITY.md](SECURITY.md) 与 [安全与代码审计报告](docs/安全与代码审计报告.md)。

## 开发与测试

```bash
# 运行全部测试（Node 10 项 + Python 38 项，共 48 项）
bash scripts/test_all.sh

# 单独运行
node --check plugin/index.js
node --test tests/plugin.test.mjs
cd bridge && python -m unittest discover -s tests -v

# 从当前源码重建 release/ 下的 4 个发布包及 SHA256
python scripts/build_release.py
python scripts/build_release.py --verify
```

CI 在 `ubuntu-latest` 与 `windows-latest` 上执行全量测试、语法检查与发布包 SHA256 校验。

## 发布产物

| 文件 | 用途 |
|---|---|
| `release/Muse_Image2_Muse_Video2_DeepSeek_Harness_Plugin_V1.7B.zip` | 完整 Harness 插件、Python Bridge、Skill、安装脚本、测试与文档 |
| `release/Muse_Image2_Muse_Video2_DeepSeek_Harness_Skill_V1.7B.zip` | 独立 Agent Skill |
| `release/Muse_Image2_Muse_Video2_V1.7B.zip` | 独立图生视频 Bridge |
| `release/dsh-muse-image-video-studio-1.7.1.tgz` | Cordis npm 包 |

每个产物均附带同名 `.sha256` 校验文件。

## 验证状态

- 自动化测试：48/48 通过（Windows 与 Linux，Provider 请求使用 Mock）。
- 真实付费生图/视频生成与用户本机 DSH Profile 安装**尚未验证**，需使用账户凭证另行验收。
- 维护记录见 [CHANGELOG.md](CHANGELOG.md)；安全审计见 [docs/安全与代码审计报告.md](docs/安全与代码审计报告.md)。

## 许可

除另有声明外，本仓库代码与文档采用 MIT 许可（见 [LICENSE](LICENSE)）。模型服务与第三方 API 适用其各自条款。
