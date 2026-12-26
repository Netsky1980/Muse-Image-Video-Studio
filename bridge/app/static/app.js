const $ = (id) => document.getElementById(id);
const state = { assets: [], jobs: [] };

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function setMessage(id, text, kind='') {
  const el = $(id); el.textContent = text; el.className = `message ${kind}`.trim();
}
async function api(path, options={}) {
  const response = await fetch(path, {headers:{'Content-Type':'application/json', ...(options.headers||{})}, ...options});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
function selectedAssetIds() {
  return [...document.querySelectorAll('#assetPicker input:checked')].map(x => x.value);
}
function toggleImageMode() {
  const generate = $('imageMode').value === 'generate';
  $('imagePromptWrap').classList.toggle('hidden', !generate);
  $('assetPickerWrap').classList.toggle('hidden', generate && state.assets.length === 0);
  if (!generate) $('assetPickerWrap').classList.remove('hidden');
}
function renderAssets() {
  $('assetCount').textContent = state.assets.length;
  if (!state.assets.length) {
    $('assetGrid').innerHTML = '<div class="empty">暂无图片资产</div>';
    $('assetPicker').innerHTML = '<div class="empty">暂时没有图片资产。请先上传或切换到“生成首帧”。</div>';
    return;
  }
  $('assetGrid').innerHTML = state.assets.map(a => `<div class="asset-card"><img src="/api/assets/${encodeURIComponent(a.id)}/file" alt=""><div class="name">${esc(a.name)}</div><div class="meta">${(a.size_bytes/1024).toFixed(1)} KB · ${esc(a.id)}</div><button class="secondary" style="width:100%;margin-top:7px;padding:7px" data-copy="${esc(a.id)}">复制 ID</button></div>`).join('');
  $('assetPicker').innerHTML = state.assets.map((a,i) => `<label class="pick"><input type="checkbox" value="${esc(a.id)}" ${i===0?'':''}><img src="/api/assets/${encodeURIComponent(a.id)}/file" alt=""><span>${esc(a.name)}<br><span class="hint">${esc(a.id)}</span></span></label>`).join('');
  $('assetGrid').querySelectorAll('[data-copy]').forEach(btn => btn.addEventListener('click', async () => {await navigator.clipboard.writeText(btn.dataset.copy);btn.textContent='已复制';}));
  toggleImageMode();
}
function statusLabel(status) {
  const map={preparing:'准备中',generating_first_frame:'Muse Image 2 生成首帧',submitting_video:'提交视频任务',queued:'排队中',in_progress:'生成中',completed:'已完成',completed_remote:'云端已完成（本地未下载）',failed:'失败'};
  return map[status] || status;
}
function renderJobs() {
  $('jobCount').textContent = state.jobs.length;
  $('activeCount').textContent = state.jobs.filter(j => ['preparing','generating_first_frame','submitting_video','queued','in_progress'].includes(j.status)).length;
  if (!state.jobs.length) { $('jobs').innerHTML='<div class="empty">暂无任务</div>'; return; }
  $('jobs').innerHTML = state.jobs.map(j => {
    const canRefresh = !['completed','failed'].includes(j.status) && !!j.remote_task_id;
    const retry = j.status === 'failed' ? `<button class="secondary" data-retry="${esc(j.id)}">重试</button>` : '';
    const download = j.video_path ? `<a href="/api/jobs/${encodeURIComponent(j.id)}/download">下载 MP4</a>` : (j.video_url ? `<a href="${esc(j.video_url)}" target="_blank" rel="noopener">打开视频</a>` : '');
    const firstFrame = j.generated_first_frame_asset_id ? `<a href="/api/assets/${encodeURIComponent(j.generated_first_frame_asset_id)}/file" target="_blank">查看生成首帧</a>` : '';
    return `<article class="job-card"><div class="job-head"><div><div class="job-id">${esc(j.shot_id || j.id)} <span class="hint">${esc(j.id)}</span></div><div class="hint">${esc(j.provider)} · ${j.duration}s · ${esc(j.ratio)}</div></div><span class="status ${esc(j.status)}">${esc(statusLabel(j.status))}</span></div><div class="progress"><span style="width:${Math.max(0,Math.min(100,Number(j.progress)||0))}%"></span></div><div class="job-details"><span>创建：${esc((j.created_at||'').replace('T',' ').slice(0,19))}</span><span>远端任务：${esc(j.remote_task_id || '尚未提交')}</span></div>${j.error?`<div class="job-error">${esc(j.error)}</div>`:''}<div class="job-actions">${canRefresh?`<button class="secondary" data-refresh="${esc(j.id)}">刷新状态</button>`:''}${download}${firstFrame}${retry}<button class="secondary" data-prompt="${esc(j.id)}">查看视频提示词</button></div></article>`;
  }).join('');
  $('jobs').querySelectorAll('[data-refresh]').forEach(btn => btn.addEventListener('click', () => refreshOne(btn.dataset.refresh, btn)));
  $('jobs').querySelectorAll('[data-retry]').forEach(btn => btn.addEventListener('click', async () => {btn.disabled=true;try{await api(`/api/jobs/${encodeURIComponent(btn.dataset.retry)}/retry`,{method:'POST',body:'{}'});await loadAll();}catch(e){setMessage('formMessage',e.message,'error');}finally{btn.disabled=false;}}));
  $('jobs').querySelectorAll('[data-prompt]').forEach(btn => btn.addEventListener('click', () => {const j=state.jobs.find(x=>x.id===btn.dataset.prompt);if(j) alert(j.compiled_video_prompt || j.video_prompt || '无提示词');}));
}
async function loadAll() {
  const [assets, jobs, health] = await Promise.all([api('/api/assets'), api('/api/jobs'), api('/api/health')]);
  state.assets=assets.assets||[]; state.jobs=jobs.jobs||[];
  renderAssets(); renderJobs();
  const providers=[]; if(health.meta_video_key_configured) providers.push('Meta API 已配置'); if(health.seedance_key_configured) providers.push('Seedance Key 已配置');
  $('health').innerHTML = `<span class="dot" style="background:${providers.length?'#3bc17c':'#d6a443'}"></span>${providers.length?providers.join(' · '):'尚未检测到 API Key（可离线管理资产）'}`;
}
async function refreshOne(id, button) {
  if(button){button.disabled=true;button.textContent='查询中…';}
  try { await api(`/api/jobs/${encodeURIComponent(id)}/refresh`,{method:'POST',body:'{}'}); await loadAll(); }
  catch(e){ setMessage('formMessage',e.message,'error'); }
  finally { if(button){button.disabled=false;button.textContent='刷新状态';} }
}
$('imageMode').addEventListener('change', toggleImageMode);
$('provider').addEventListener('change', () => { const isSeedance=$('provider').value==='seedance'; $('previousVideoId').disabled=isSeedance; $('previousVideoUrl').disabled=!isSeedance; });
$('jobForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const button=$('submitBtn'); button.disabled=true; button.textContent='提交中…'; setMessage('formMessage','正在执行图像准备和视频任务提交…');
  const body={
    provider:$('provider').value, image_mode:$('imageMode').value,
    image_prompt:$('imagePrompt').value.trim(), image_asset_ids:selectedAssetIds(),
    video_prompt:$('videoPrompt').value.trim(), duration:Number($('duration').value), ratio:$('ratio').value,
    purpose:$('purpose').value, previous_video_id:$('provider').value==='meta' ? $('previousVideoId').value.trim() : '', previous_video_url:$('provider').value==='seedance' ? $('previousVideoUrl').value.trim() : ''
  };
  try { const job=await api('/api/jobs',{method:'POST',body:JSON.stringify(body)}); setMessage('formMessage',`任务已创建：${job.id} · ${statusLabel(job.status)}`,'success'); await loadAll(); }
  catch(e){setMessage('formMessage',e.message,'error');}
  finally {button.disabled=false;button.textContent='创建视频任务';}
});
$('uploadAssets').addEventListener('click', async () => {
  const files=[...$('assetFiles').files]; if(!files.length){setMessage('formMessage','请先选择图片文件。','error');return;}
  const button=$('uploadAssets');button.disabled=true;setMessage('formMessage',`正在上传 ${files.length} 张图片…`);
  try {
    for(const file of files){
      const base64=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',',2)[1]);reader.onerror=reject;reader.readAsDataURL(file);});
      await api('/api/assets',{method:'POST',body:JSON.stringify({name:file.name,mime_type:file.type,data_base64:base64,tags:['user_upload']})});
    }
    $('assetFiles').value='';await loadAll();setMessage('formMessage',`成功上传 ${files.length} 张图片。`,'success');
  }catch(e){setMessage('formMessage',e.message,'error');}
  finally{button.disabled=false;}
});
$('refreshAll').addEventListener('click', async () => {
  const active=state.jobs.filter(j=>j.remote_task_id&&!['completed','failed'].includes(j.status));
  for(const job of active){try{await api(`/api/jobs/${encodeURIComponent(job.id)}/refresh`,{method:'POST',body:'{}'});}catch(e){console.warn(e);}}
  await loadAll();setMessage('formMessage',`已查询 ${active.length} 个活动任务。`,'success');
});
$('submitBatch').addEventListener('click', async () => {
  const button=$('submitBatch');button.disabled=true;setMessage('batchMessage','正在提交批量任务…');
  try{const body=JSON.parse($('batchJson').value);const result=await api('/api/batches',{method:'POST',body:JSON.stringify(body)});setMessage('batchMessage',`创建成功 ${result.created} 条，失败 ${result.failed} 条。${result.errors?.length?JSON.stringify(result.errors):''}`,result.failed?'error':'success');await loadAll();}
  catch(e){setMessage('batchMessage',e.message,'error');}
  finally{button.disabled=false;}
});
loadAll().catch(e=>{ $('health').textContent='服务连接失败：'+e.message; });
const lastRemotePoll = new Map();
async function autoPoll() {
  try {
    const snapshot = await api('/api/jobs');
    const now = Date.now();
    for (const job of (snapshot.jobs || [])) {
      if (!job.remote_task_id || ['completed','failed'].includes(job.status)) continue;
      const interval = job.provider === 'seedance' ? 5000 : 12000;
      if (now - (lastRemotePoll.get(job.id) || 0) < interval) continue;
      lastRemotePoll.set(job.id, now);
      try { await api(`/api/jobs/${encodeURIComponent(job.id)}/refresh`, {method:'POST', body:'{}'}); }
      catch (error) { console.warn(`Could not refresh ${job.id}:`, error); }
    }
    await loadAll();
  } catch (error) { console.warn('Auto refresh failed:', error); }
}
setInterval(autoPoll, 3000);
$('previousVideoId').addEventListener('input', () => { if($('previousVideoId').value.trim()) $('imageMode').value='existing'; toggleImageMode(); });
$('previousVideoUrl').addEventListener('input', () => { if($('previousVideoUrl').value.trim()) $('imageMode').value='existing'; toggleImageMode(); });
