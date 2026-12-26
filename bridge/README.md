# Muse Image 2 × Muse Video 2 Studio V1.7-B

**定位：** V1.6 人物 IP / 首帧生产资产到视频生成任务之间的联动模块。提供本地 Web 工作台、两套视频 Provider、任务轮询、MP4 下载、批量镜头提交和 V1.6 镜头清单导入器。

> **集成边界说明**：本交付是可独立运行、可与 V1.6 并行部署的 V1.7-B 联动模块。当前会话工作目录没有可读取的 V1.6 完整源码 ZIP，因此本包不声称已经覆盖合并 V1.6 全量源码。已提供 V1.6 镜头清单导入协议与转换脚本；把 V1.6 导出的首帧、参考图及 Shot Prompt 导入即可联动。取得 V1.6 源码后，可以按 `docs/V1.6_集成接口.md` 将 Provider 与任务服务合并进原工作台。

## 1. 能力范围

- **Muse Image 2 → Muse Video 2**：可用 Muse Image 2 先生成 720×1280 首帧，再上传为 Meta Files API 文件并交给 Muse Video 2。
- **已有首帧 → 视频**：上传本地图片资产后直接图生视频。
- **双 Provider**：
  - Meta 官方 Model API：`muse-image-2.0` + `muse-video-2.0`。
  - Seedance.nz 第三方适配：Muse Image 2 仍通过 Meta API 生成；视频由 `zhenzhen-video-muse2` 执行。两套 API Key、请求字段、任务 ID 与状态接口彼此独立。
- **任务追踪**：保存本地 Job ID、远端 Task ID、状态、进度、提示词快照和历史记录；支持手动/页面自动轮询。
- **结果归档**：任务完成后自动下载 MP4 到本地 `data/outputs/`。
- **连续镜头**：Meta 使用 `previous_video.video_id` 续写；Seedance 使用 `generation_type=extend` 与公网 `video_url`。
- **批量镜头**：一次最多提交 20 个镜头任务，逐条记录部分成功与失败。
- **V1.6 导入**：读取人物/镜头清单和本地首帧图片，自动导入图片资产并生成批量任务 JSON。
- **本地 JSON 持久化**：`data/jobs.json`、`data/assets.json`。

## 2. 系统要求

- Python 3.10 或更高版本。
- Windows 10/11、macOS 或 Linux。
- 无第三方 Python 依赖；仅使用标准库。
- 真实模型调用需要相应 API Key 和账户权限。

## 3. 启动

### Windows

编辑 PowerShell 环境变量（不要把真实 Key 写进源码或提交 Git）：

```powershell
$env:MODEL_API_KEY="你的 Meta Model API Key"
$env:MUSE_IMAGE_MODEL="muse-image-2.0"
$env:MUSE_VIDEO_MODEL="muse-video-2.0"
# 需要走 Seedance.nz 时再设置：
$env:SEEDANCE_API_KEY="你的 Seedance API Key"
$env:SEEDANCE_API_BASE_URL="https://api.seedance.nz"

py -3 -m app.server
```

也可双击 `scripts/run_windows.bat`（先在启动它的终端中设置环境变量）。

### macOS / Linux

```bash
export MODEL_API_KEY="你的 Meta Model API Key"
export MUSE_IMAGE_MODEL="muse-image-2.0"
export MUSE_VIDEO_MODEL="muse-video-2.0"
# 可选：Seedance.nz
export SEEDANCE_API_KEY="你的 Seedance API Key"
export SEEDANCE_API_BASE_URL="https://api.seedance.nz"

python3 -m app.server
```

打开：<http://127.0.0.1:8765>

默认仅监听 `127.0.0.1`。如需改端口，可设置 `MUSE_STUDIO_PORT`。不要在未增加身份认证和 TLS 的情况下将本服务暴露到公网。

## 4. 两种生产方式

### A. 自动生成首帧，再生成视频

1. 选择 `Meta 官方 Model API` 或 `Seedance.nz`。
2. 选择“先用 Muse Image 2 生成首帧”。
3. 填写首帧提示词。默认输出尺寸 `720x1280`，适合 9:16 视频。
4. 填写视频提示词，按镜头语言描述人物、动作、场景、镜头运动和声音。
5. 选择 4–30 秒及画幅，提交任务。
6. 系统调用 Muse Image 2，保存首帧；随后将首帧转成 Meta `file_id` 或 Seedance data URI，再提交视频任务。
7. 任务完成后自动下载 MP4，存到 `data/outputs/`。

生成首帧需要 `MODEL_API_KEY`。即使选择 Seedance 视频 Provider，Muse Image 2 仍然通过 Meta API 调用。

### B. 导入已有首帧，再生成视频

1. 上传 PNG/JPEG/WEBP/GIF 图像资产。
2. 选择“使用已有图片资产”。
3. 勾选首帧和其他人物/场景参考图。第一张会被标记为开场构图，其余作为参考图。
4. 提交视频提示词。

建议一张首帧 + 少量必要身份/场景参考图。过多参考素材可能稀释镜头主体。

## 5. Provider 参数区别

| 字段 | Meta 官方 | Seedance.nz |
|---|---|---|
| API Base | `https://api.meta.ai/v1` | `https://api.seedance.nz` |
| API Key | `MODEL_API_KEY` | `SEEDANCE_API_KEY` |
| 模型 ID | `muse-video-2.0` | `zhenzhen-video-muse2` |
| 创建任务 | `POST /v1/videos` | `POST /v1/video/generations` |
| 查询任务 | `GET /v1/videos/{id}` | `GET /v1/video/generations/{task_id}` |
| 下载 | `GET /v1/videos/{id}/content` | 完成状态返回的 `metadata.url` |
| 图片绑定 | `reference_images: [{file_id}]` | `images: [data URI]` |
| 参考图模式 | `reference_images` | 单图 `frame` / 多图 `reference` |
| 续写 | `previous_video: {video_id}` | `generation_type=extend`, `metadata.video_url` |
| 时长 | 4–30 秒 | 本工作台统一限制 4–30 秒 |
| 比例 | 16:9、9:16、4:3、3:4、1:1、21:9 | 工作台使用两套共同支持的六种比例 |

不要将 Meta `video_id` 直接用于 Seedance，或把 Seedance `task_id` 传给 Meta。

## 6. V1.6 镜头清单导入

使用 `examples/v16_shot_manifest.example.json` 作为格式样例。`first_frame` 和 `reference_images` 的文件路径相对于 manifest 所在目录。

```powershell
py -3 scripts/import_v16_manifest.py `
  --manifest "D:\AI-IP\exports\shot_manifest.json" `
  --output "D:\AI-IP\exports\v17b_batch.json" `
  --provider meta
```

脚本会将首帧/参考图复制到本地 `data/assets/images/`，并输出可直接粘贴到工作台“批量镜头任务”区域的 JSON。图片资产 ID 对应当前 V1.7-B 数据目录；更换机器或清空 `data/` 后需重新导入。

V1.6 导出清单字段：

- 顶层：`project_id`、`character_id`、`shots`。
- 每个 Shot：`shot_id`、`first_frame`、`reference_images`、`video_prompt`、`duration`、`ratio`。
- 每批最多 20 个 Shot。较大的项目分批提交。

## 7. API 端点

| Method | Path | 用途 |
|---|---|---|
| GET | `/api/health` | 服务与 Provider Key 配置状态（仅布尔值） |
| GET | `/api/assets` | 图片资产列表 |
| POST | `/api/assets` | 上传 base64 图片资产 |
| GET | `/api/assets/{id}/file` | 查看图片资产 |
| GET | `/api/jobs` | 任务列表 |
| GET | `/api/jobs/{id}` | 单条任务详情 |
| POST | `/api/jobs` | 创建单条图生视频任务 |
| POST | `/api/jobs/{id}/refresh` | 查询远端状态并在完成时下载 |
| POST | `/api/jobs/{id}/retry` | 重试失败任务；优先复用已生成的首帧 |
| GET | `/api/jobs/{id}/download` | 下载本地 MP4 |
| POST | `/api/batches` | 批量创建 1–20 个镜头任务 |

## 8. 失败恢复与续写

- 失败任务卡片提供“重试”按钮。若失败任务已生成 Muse Image 2 首帧，重试会复用该图片资产，不重复调用图片生成；若失败发生在首帧生成前，则重新执行首帧步骤。
- Meta 续写使用上一条 Meta 视频的 `video_id`；Seedance 续写使用上一条 Seedance 完成视频的公网 URL。两者不能交叉使用。
- 续写任务只描述“上一段之后发生什么”，系统会追加连续性约束；视频片段拼接仍需剪辑环节完成。

## 9. 数据目录

```text
data/
├── assets.json
├── jobs.json
├── assets/images/     # 上传或 Muse Image 2 生成的静帧
└── outputs/           # 完成后下载的 MP4
```

所有 API Key 只从环境变量读取；不会写入 JSON 任务记录。任务记录保留提示词、远端 ID 和服务响应元数据。注意 `remote_response` 可能含有第三方临时视频 URL，应保护好本地 `data/` 目录。

## 10. 测试

```bash
python -m unittest discover -s tests -v
```

测试使用 Mock Provider，不会产生真实模型调用或费用。真实生图/生视频需在你的账户中另行执行一次小额首测。推荐先用 4–8 秒片段验证参考图映射、画幅、角色和音频，再扩大批次。

## 11. 已知边界

- Meta Muse Video 2 参考图能帮助保持人物和产品一致，但官方明确说明不保证每次完全相同；关键角色仍应做成片质检。
- Meta 官方 Muse Video 2 返回 720p、24 fps、H.264 MP4 与 AAC 音轨；不能在本 Provider 中请求更高分辨率。
- Seedance.nz 是独立第三方 API 服务，不是 Meta 官方端点；价格、额度、保留期以其控制台为准。
- 目前批量任务逐条创建；单条失败不会回滚已提交的其他任务。
- 浏览器关闭不取消远端任务。重新打开工作台后可查询状态；远端任务 ID 已持久化。
- 当前版本负责生产任务编排与媒体归档，不自动剪辑成片，也不自动发布。
