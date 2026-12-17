# 部署到 Windows 服务器（走 plink/pscp，支持密码认证）
#
# 前置：本机能访问到服务器（内网 / VPN 已连接）
# 用法：
#   .\tools\deploy_win.ps1 -Server 10.2.0.14 -User Administrator -Password '***' -RemotePath 'C:\inetpub\wwwroot\tingstuo'
#
# 说明：
#   · 先传到远端临时目录，再替换目标目录，避免中途失败把站点清空
#   · 使用 PuTTY 自带的 plink/pscp，免交互密码

param(
  [Parameter(Mandatory = $true)][string]$Server,
  [string]$User = "Administrator",
  [Parameter(Mandatory = $true)][string]$Password,
  [string]$RemotePath = "C:\inetpub\wwwroot\tingstuo",
  [int]$Port = 22
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$dist = Join-Path $root "dist"
$plink = "D:\PuTTY\plink.exe"
$pscp = "D:\PuTTY\pscp.exe"

if (-not (Test-Path (Join-Path $dist "index.html"))) {
  Write-Host "dist/ 不完整，先运行 python tools/build_dist.py" -ForegroundColor Red; exit 1
}
foreach ($exe in @($plink, $pscp)) {
  if (-not (Test-Path $exe)) { Write-Host "缺少 $exe" -ForegroundColor Red; exit 1 }
}

$common = @("-P", "$Port", "-l", $User, "-pw", $Password, "-batch")

Write-Host "[1/4] 测试 SSH 连接 $Server ..."
$r = & $plink @common $Server "echo OK && hostname" 2>&1
if ($LASTEXITCODE -ne 0) {
  Write-Host "连接失败：" -ForegroundColor Red
  $r | ForEach-Object { Write-Host "  $_" }
  Write-Host ""
  Write-Host "常见原因：VPN 未连接 / 服务器未安装 OpenSSH Server / 账号密码不符" -ForegroundColor Yellow
  Write-Host "备选：改用 SMB 共享复制（见 tools/deploy_smb.ps1）" -ForegroundColor Yellow
  exit 1
}
$r | ForEach-Object { Write-Host "  $_" }

$stamp = Get-Date -Format "yyyyMMddHHmmss"
$stage = "C:\Windows\Temp\tingstuo-$stamp"

Write-Host "[2/4] 上传 dist -> $stage ..."
& $pscp @common -r $dist "${User}@${Server}:$stage"
if ($LASTEXITCODE -ne 0) { Write-Host "上传失败" -ForegroundColor Red; exit 1 }

Write-Host "[3/4] 替换 $RemotePath ..."
$cmd = "if not exist `"$RemotePath`" mkdir `"$RemotePath`" & " +
       "robocopy `"$stage`" `"$RemotePath`" /MIR /NFL /NDL /NJH /NJS /NC /NS >nul & " +
       "rmdir /s /q `"$stage`" & dir `"$RemotePath`" /b"
& $plink @common $Server $cmd
if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -gt 7) { Write-Host "替换失败 code=$LASTEXITCODE" -ForegroundColor Red; exit 1 }

Write-Host "[4/4] 校验 ..."
& $plink @common $Server "if exist `"$RemotePath\index.html`" (echo OK index.html) else (echo MISSING index.html) & if exist `"$RemotePath\assets`" (echo OK assets) else (echo MISSING assets)"

Write-Host ""
Write-Host "完成：$RemotePath" -ForegroundColor Green
Write-Host "如果目标是 IIS，把站点物理路径指到 $RemotePath 即可（或确认默认站点就是它）。"
