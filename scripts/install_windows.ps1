$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$PluginDir = Join-Path $Root 'plugin'
$SkillSource = Join-Path $Root 'skills\muse-image-video-production'
$SkillTarget = Join-Path $HOME '.agents\skills\muse-image-video-production'
$Profile = if ($env:DSH_PROFILE) { $env:DSH_PROFILE } else { 'web' }

if (-not (Get-Command dsh -ErrorAction SilentlyContinue)) {
  throw '未找到 dsh 命令。请先安装 DeepSeek Harness CLI，并确认 dsh 在 PATH 中。'
}
New-Item -ItemType Directory -Force -Path $SkillTarget | Out-Null
Copy-Item -Path (Join-Path $SkillSource '*') -Destination $SkillTarget -Recurse -Force
Write-Host "Skill 已复制到: $SkillTarget"
Write-Host "正在安装 Cordis Bundle 到 Profile: $Profile"
& dsh plugin --profile $Profile add $PluginDir
if ($LASTEXITCODE -ne 0) { throw "DSH Bundle 安装失败，退出码 $LASTEXITCODE" }
Write-Host '安装完成。下一步请启动 bridge，并重启对应 DSH Profile。'
