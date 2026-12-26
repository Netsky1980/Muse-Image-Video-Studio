import { readFile, realpath, stat } from 'node:fs/promises'
import path from 'node:path'
import { defineTool } from '@deepseek-ai/dsh-tools'
import Schema from '@deepseek-ai/schemastery'

export const name = 'muse-image-video-studio'
export const inject = ['tools']


export const Config = Schema.object({
  baseUrl: Schema.string().default('http://127.0.0.1:8765'),
  requestTimeoutMs: Schema.number().default(30000),
  mediaRoots: Schema.array(Schema.string()).default([]),
  maxUploadMb: Schema.number().default(30),
  authToken: Schema.string().default(''),
})

function asJsonText(value) {
  return JSON.stringify(value, null, 2)
}

function csv(value) {
  if (!value || typeof value !== 'string') return []
  return value.split(',').map((part) => part.trim()).filter(Boolean)
}

function safeJobId(value) {
  if (typeof value !== 'string' || !/^[\w-]{1,100}$/.test(value)) {
    throw new Error('job_id 格式无效。')
  }
  return encodeURIComponent(value)
}

async function resolveAllowedFile(filePath, roots) {
  const absolute = path.resolve(filePath)
  const actualFile = await realpath(absolute)
  const rootCandidates = (Array.isArray(roots) && roots.length ? roots : [process.cwd()])
  const allowedRoots = await Promise.all(rootCandidates.map((root) => realpath(path.resolve(root))))
  const allowed = allowedRoots.some((root) => {
    const relative = path.relative(root, actualFile)
    return relative === '' || (!relative.startsWith('..' + path.sep) && relative !== '..' && !path.isAbsolute(relative))
  })
  if (!allowed) {
    throw new Error(`文件路径不在允许的 mediaRoots 中：${actualFile}`)
  }
  return actualFile
}

function createClient(config) {
  const baseUrl = String(config.baseUrl || 'http://127.0.0.1:8765').replace(/\/$/, '')
  const authToken = String(config.authToken || '').trim()
  const timeoutMs = Math.max(1000, Math.min(Number(config.requestTimeoutMs) || 30000, 180000))

  async function request(route, options = {}, exec = {}) {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(new Error('请求超时')), timeoutMs)
    const abortFromParent = () => controller.abort(exec.signal.reason)
    if (exec.signal) {
      if (exec.signal.aborted) abortFromParent()
      else exec.signal.addEventListener('abort', abortFromParent, { once: true })
    }
    try {
      const response = await fetch(`${baseUrl}${route}`, {
        ...options,
        signal: controller.signal,
        headers: {
          ...(options.body ? { 'content-type': 'application/json' } : {}),
          ...(authToken ? { authorization: `Bearer ${authToken}` } : {}),
          ...(options.headers || {}),
        },
      })
      const text = await response.text()
      let data
      try { data = text ? JSON.parse(text) : {} } catch { data = { raw: text.slice(0, 4000) } }
      if (!response.ok) {
        const message = data?.error || data?.message || `HTTP ${response.status}`
        throw new Error(`Muse Studio Bridge 请求失败：${message}`)
      }
      return data
    } finally {
      clearTimeout(timer)
      if (exec.signal) exec.signal.removeEventListener('abort', abortFromParent)
    }
  }

  return { request }
}

function register(ctx, name, description, parameters, execute) {
  ctx.tools.register(defineTool({
    name,
    description,
    parameters,
    output: {
      schema: { type: 'string' },
      render: (_args, value) => [{ type: 'text', text: value }],
    },
    async execute(args, exec) {
      try {
        const result = await execute(args || {}, exec || {})
        return asJsonText(result)
      } catch (error) {
        return asJsonText({ ok: false, error: error instanceof Error ? error.message : String(error) })
      }
    },
  }))
}

export function apply(ctx, config = {}) {
  const client = createClient(config)
  const mediaRoots = Array.isArray(config.mediaRoots) ? config.mediaRoots : []
  const maxUploadBytes = Math.max(1, Number(config.maxUploadMb) || 30) * 1024 * 1024

  register(ctx, 'muse_studio_health', '检查 Muse Image 2 × Muse Video 2 Bridge 是否在线，以及 Meta / Seedance API Key 是否配置。不会执行生成任务。', {}, async (_args, exec) => {
    return client.request('/api/health', {}, exec)
  })

  register(ctx, 'muse_studio_list_assets', '列出 Bridge 中已有的图片资产，返回 asset_id、文件名和标签。', {}, async (_args, exec) => {
    return client.request('/api/assets', {}, exec)
  })

  register(ctx, 'muse_studio_upload_image', '将工作区中的本地 PNG/JPEG/WEBP 图片上传为 Muse Studio 参考图资产。仅允许读取配置 mediaRoots 下的文件；默认只允许当前工作目录。', {
    file_path: { type: 'string', required: true, description: '本地图片路径。默认必须位于当前工作目录下；其他目录需加入插件 mediaRoots。' },
    tags_csv: { type: 'string', required: false, description: '可选，逗号分隔标签，例如 character,face-reference,first-frame。' },
  }, async (args, exec) => {
    const file = await resolveAllowedFile(args.file_path, mediaRoots)
    const info = await stat(file)
    if (!info.isFile()) throw new Error('file_path 必须指向普通文件。')
    if (info.size > maxUploadBytes) throw new Error(`图片超过插件限制 ${Math.floor(maxUploadBytes / 1024 / 1024)} MiB。`)
    const ext = path.extname(file).toLowerCase()
    const mime = ({ '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp' })[ext]
    if (!mime) throw new Error('只支持 PNG、JPG、JPEG 和 WEBP。')
    const raw = await readFile(file)
    return client.request('/api/assets', {
      method: 'POST',
      body: JSON.stringify({
        name: path.basename(file),
        mime_type: mime,
        data_base64: raw.toString('base64'),
        tags: csv(args.tags_csv),
      }),
    }, exec)
  })

  register(ctx, 'muse_studio_create_video_job', '创建一个 Muse Video 2 图生视频任务。可选先由 Muse Image 2 生成首帧（image_mode=generate），或使用已上传的图片资产（image_mode=existing）。此操作可能产生 API 费用，只能在用户明确要求生成时调用。', {
    provider: { type: 'string', required: true, description: '视频 Provider：meta 或 seedance。' },
    image_mode: { type: 'string', required: true, description: 'generate = 先用 Muse Image 2 生成首帧；existing = 使用已上传图片。' },
    video_prompt: { type: 'string', required: true, description: '视频动作、镜头运动、时序和声音指令。' },
    image_prompt: { type: 'string', required: false, description: 'image_mode=generate 时必填的首帧提示词。' },
    image_asset_ids_csv: { type: 'string', required: false, description: 'image_mode=existing 时使用的 asset ID，逗号分隔；第一张作为首帧。' },
    duration: { type: 'number', required: false, description: '时长整数，4–30 秒。' },
    ratio: { type: 'string', required: false, description: '画幅比例：16:9、9:16、4:3、3:4、1:1 或 21:9。' },
    project_id: { type: 'string', required: false, description: '可选项目 ID。' },
    character_id: { type: 'string', required: false, description: '可选人物 IP ID。' },
    shot_id: { type: 'string', required: false, description: '可选镜头 ID。' },
    purpose: { type: 'string', required: false, description: '用途标签，例如 fashion-reel、drama-shot、first-frame。' },
    previous_video_id: { type: 'string', required: false, description: 'Meta Provider 续写时使用的前一条 Meta video_id。' },
    previous_video_url: { type: 'string', required: false, description: 'Seedance Provider 续写时使用的前一条 Seedance 公网视频 URL。' },
    safety_identifier: { type: 'string', required: false, description: '可选安全标识，不得放入密钥或个人敏感信息。' },
  }, async (args, exec) => {
    const body = {
      provider: args.provider,
      image_mode: args.image_mode,
      video_prompt: args.video_prompt,
      duration: args.duration ?? 8,
      ratio: args.ratio || '9:16',
      image_asset_ids: csv(args.image_asset_ids_csv),
    }
    for (const key of ['image_prompt', 'project_id', 'character_id', 'shot_id', 'purpose', 'previous_video_id', 'previous_video_url', 'safety_identifier']) {
      if (typeof args[key] === 'string' && args[key].trim()) body[key] = args[key].trim()
    }
    return client.request('/api/jobs', { method: 'POST', body: JSON.stringify(body) }, exec)
  })

  register(ctx, 'muse_studio_create_batch', '批量创建最多 20 个镜头的视频任务。batch_json 必须是 Bridge /api/batches 所需 JSON，且只在用户明确要求批量生成时调用；会按镜头分别计费。', {
    batch_json: { type: 'string', required: true, description: 'JSON 字符串，包含 provider、image_mode、共享参数及 shots 数组。' },
  }, async (args, exec) => {
    let body
    try { body = JSON.parse(args.batch_json) } catch { throw new Error('batch_json 不是有效 JSON。') }
    if (!body || !Array.isArray(body.shots) || body.shots.length < 1 || body.shots.length > 20) {
      throw new Error('shots 必须是 1–20 项的数组。')
    }
    return client.request('/api/batches', { method: 'POST', body: JSON.stringify(body) }, exec)
  })

  register(ctx, 'muse_studio_list_jobs', '列出 Muse Studio 已创建的图片转视频任务及其状态。', {}, async (_args, exec) => {
    return client.request('/api/jobs', {}, exec)
  })

  register(ctx, 'muse_studio_get_job', '查询某一条视频任务的完整记录，包括远端 task ID、状态、错误、输出文件路径和下载信息。', {
    job_id: { type: 'string', required: true, description: 'Muse Studio 本地 job_id。' },
  }, async (args, exec) => {
    return client.request(`/api/jobs/${safeJobId(args.job_id)}`, {}, exec)
  })

  register(ctx, 'muse_studio_refresh_job', '向对应 Provider 查询远端任务状态；完成时 Bridge 会尝试自动下载 MP4。', {
    job_id: { type: 'string', required: true, description: 'Muse Studio 本地 job_id。' },
  }, async (args, exec) => {
    return client.request(`/api/jobs/${safeJobId(args.job_id)}/refresh`, { method: 'POST', body: '{}' }, exec)
  })

  register(ctx, 'muse_studio_retry_job', '重新提交失败的视频任务。若原任务已生成 Muse Image 2 首帧，会优先复用首帧，避免重复调用图片生成。重试可能产生新的 API 费用。', {
    job_id: { type: 'string', required: true, description: '状态为 failed 的 Muse Studio 本地 job_id。' },
  }, async (args, exec) => {
    return client.request(`/api/jobs/${safeJobId(args.job_id)}/retry`, { method: 'POST', body: '{}' }, exec)
  })
}
