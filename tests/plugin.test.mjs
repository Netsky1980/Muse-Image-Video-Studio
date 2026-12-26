import test from 'node:test'
import assert from 'node:assert/strict'
import os from 'node:os'
import path from 'node:path'
import { mkdtemp, mkdir, writeFile, cp, rm, symlink } from 'node:fs/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'

const sourcePlugin = path.resolve(fileURLToPath(new URL('../plugin/index.js', import.meta.url)))
let tempRoot
let plugin
let tools
let calls
let mediaRoot

async function setup(extraConfig = {}) {
  if (tempRoot) await rm(tempRoot, { recursive: true, force: true })
  tempRoot = await mkdtemp(path.join(os.tmpdir(), 'dsh-muse-plugin-test-'))
  const bundleDir = path.join(tempRoot, 'bundle')
  const dshToolsDir = path.join(bundleDir, 'node_modules', '@deepseek-ai', 'dsh-tools')
  const schemaDir = path.join(bundleDir, 'node_modules', '@deepseek-ai', 'schemastery')
  await mkdir(dshToolsDir, { recursive: true })
  await mkdir(schemaDir, { recursive: true })
  await cp(sourcePlugin, path.join(bundleDir, 'index.js'))
  await writeFile(path.join(bundleDir, 'package.json'), JSON.stringify({ type: 'module' }))
  await writeFile(path.join(dshToolsDir, 'package.json'), JSON.stringify({ type: 'module', exports: './index.js' }))
  await writeFile(path.join(dshToolsDir, 'index.js'), 'export function defineTool(x) { return x }\n')
  await writeFile(path.join(schemaDir, 'package.json'), JSON.stringify({ type: 'module', exports: './index.js' }))
  await writeFile(path.join(schemaDir, 'index.js'), `
    const chain = () => ({ default: () => chain() })
    const Schema = { string: chain, number: chain, array: () => chain(), object: (x) => x }
    export default Schema
  `)
  plugin = await import(pathToFileURL(path.join(bundleDir, 'index.js')).href + `?t=${Date.now()}`)
  tools = new Map()
  calls = []
  mediaRoot = path.join(tempRoot, 'media')
  await mkdir(mediaRoot, { recursive: true })
  const ctx = { tools: { register(definition) { tools.set(definition.name, definition) } } }
  plugin.apply(ctx, { baseUrl: 'http://127.0.0.1:8765', mediaRoots: [mediaRoot], maxUploadMb: 2, requestTimeoutMs: 5000, ...extraConfig })
}

function mockJson(status, value) {
  return new Response(JSON.stringify(value), { status, headers: { 'content-type': 'application/json' } })
}

function getTool(name) {
  assert.ok(tools.has(name), `Tool not registered: ${name}`)
  return tools.get(name)
}

async function execute(name, args = {}) {
  const raw = await getTool(name).execute(args, { signal: undefined })
  return JSON.parse(raw)
}

test.beforeEach(async () => setup())
test.afterEach(async () => {
  globalThis.fetch = undefined
  if (tempRoot) await rm(tempRoot, { recursive: true, force: true })
})

test('registers all 9 Muse Studio tools', () => {
  assert.equal(tools.size, 9)
  assert.ok(tools.has('muse_studio_create_video_job'))
  assert.ok(tools.has('muse_studio_create_batch'))
  assert.ok(tools.has('muse_studio_retry_job'))
})

test('health tool calls the local Bridge health endpoint', async () => {
  globalThis.fetch = async (url) => {
    calls.push(String(url))
    return mockJson(200, { ok: true, version: '1.7-B' })
  }
  const result = await execute('muse_studio_health')
  assert.equal(result.ok, true)
  assert.equal(calls[0], 'http://127.0.0.1:8765/api/health')
})

test('sends bearer token when authToken is configured', async () => {
  await setup({ authToken: 'secret-token' })
  let sentHeaders
  globalThis.fetch = async (_url, options) => {
    sentHeaders = options.headers
    return mockJson(200, { ok: true })
  }
  const result = await execute('muse_studio_health')
  assert.equal(result.ok, true)
  assert.equal(sentHeaders.authorization, 'Bearer secret-token')
})

test('image upload reads only allowlisted image file and sends base64 payload', async () => {
  const image = path.join(mediaRoot, 'portrait.png')
  await writeFile(image, Buffer.from('fake-image-bytes'))
  globalThis.fetch = async (_url, options) => {
    calls.push(JSON.parse(options.body))
    return mockJson(201, { id: 'img_test123', name: 'portrait.png' })
  }
  const result = await execute('muse_studio_upload_image', { file_path: image, tags_csv: 'face,first-frame' })
  assert.equal(result.id, 'img_test123')
  assert.equal(calls[0].mime_type, 'image/png')
  assert.equal(Buffer.from(calls[0].data_base64, 'base64').toString(), 'fake-image-bytes')
  assert.deepEqual(calls[0].tags, ['face', 'first-frame'])
})

test('image upload rejects files outside configured media roots', async () => {
  const outside = path.join(tempRoot, 'outside.png')
  await writeFile(outside, Buffer.from('x'))
  let called = false
  globalThis.fetch = async () => { called = true; return mockJson(201, {}) }
  const result = await execute('muse_studio_upload_image', { file_path: outside })
  assert.equal(result.ok, false)
  assert.match(result.error, /不在允许的 mediaRoots/)
  assert.equal(called, false)
})


test('image upload rejects allowlisted symlink that resolves outside media root', async () => {
  const outside = path.join(tempRoot, 'secret.png')
  const link = path.join(mediaRoot, 'linked.png')
  await writeFile(outside, Buffer.from('outside-secret'))
  await symlink(outside, link)
  let called = false
  globalThis.fetch = async () => { called = true; return mockJson(201, {}) }
  const result = await execute('muse_studio_upload_image', { file_path: link })
  assert.equal(result.ok, false)
  assert.match(result.error, /不在允许的 mediaRoots/)
  assert.equal(called, false)
})

test('create video job compiles expected bridge payload', async () => {
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), body: JSON.parse(options.body) })
    return mockJson(201, { id: 'job_123', status: 'queued' })
  }
  const result = await execute('muse_studio_create_video_job', {
    provider: 'meta', image_mode: 'generate', image_prompt: 'A photorealistic opening frame',
    video_prompt: 'The adult subject turns and walks two steps.', duration: 8, ratio: '9:16',
    project_id: 'P001', character_id: 'C001', shot_id: 'S001',
  })
  assert.equal(result.id, 'job_123')
  assert.equal(calls[0].url, 'http://127.0.0.1:8765/api/jobs')
  assert.equal(calls[0].body.image_mode, 'generate')
  assert.equal(calls[0].body.image_prompt, 'A photorealistic opening frame')
  assert.equal(calls[0].body.duration, 8)
})

test('create batch rejects more than 20 shots before contacting Bridge', async () => {
  let called = false
  globalThis.fetch = async () => { called = true; return mockJson(201, {}) }
  const result = await execute('muse_studio_create_batch', { batch_json: JSON.stringify({ shots: Array.from({ length: 21 }, () => ({ video_prompt: 'move' })) }) })
  assert.equal(result.ok, false)
  assert.match(result.error, /1–20 项/)
  assert.equal(called, false)
})

test('refresh job uses validated job id route', async () => {
  globalThis.fetch = async (url, options) => {
    calls.push({ url: String(url), method: options.method })
    return mockJson(200, { id: 'job_abc-1', status: 'completed' })
  }
  const result = await execute('muse_studio_refresh_job', { job_id: 'job_abc-1' })
  assert.equal(result.status, 'completed')
  assert.equal(calls[0].url, 'http://127.0.0.1:8765/api/jobs/job_abc-1/refresh')
  assert.equal(calls[0].method, 'POST')
})

test('job id route rejects path traversal', async () => {
  let called = false
  globalThis.fetch = async () => { called = true; return mockJson(200, {}) }
  const result = await execute('muse_studio_get_job', { job_id: '../etc/passwd' })
  assert.equal(result.ok, false)
  assert.equal(called, false)
})
