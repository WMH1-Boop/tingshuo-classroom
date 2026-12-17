# 启动公网链接（serveo 隧道 + 自动刷新二维码）
# 用法：右键「使用 PowerShell 运行」，或 double-click 同目录的 启动公网链接.bat

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

function Find-Python {
  $cands = @('python', 'py')
  foreach ($c in $cands) {
    if (Get-Command $c -ErrorAction SilentlyContinue) { return $c }
  }
  $bundled = Join-Path $env:USERPROFILE '.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
  if (Test-Path $bundled) { return $bundled }
  return $null
}

$py = Find-Python
if (-not $py) { Write-Host '没有找到 Python，无法启动本地服务。' -ForegroundColor Red; Read-Host '按回车退出'; exit 1 }

Write-Host ''
Write-Host '  听说课堂 · 公网临时链接' -ForegroundColor Cyan
Write-Host '  ----------------------------------------'
Write-Host '  1) 启动本地服务 (127.0.0.1:8080)'

# 已有服务就不再重复启动
$alive = $false
try { $null = Invoke-WebRequest 'http://127.0.0.1:8080/index.html' -UseBasicParsing -TimeoutSec 2; $alive = $true } catch { }

if (-not $alive) {
  Start-Process -FilePath $py -ArgumentList '-m', 'http.server', '8080', '--bind', '127.0.0.1' -WindowStyle Hidden
  Start-Sleep -Seconds 2
  Write-Host '     已启动'
} else {
  Write-Host '     已在运行'
}

Write-Host '  2) 建立公网隧道 (serveo.net)…'

$log = Join-Path $env:TEMP ('serveo-' + [guid]::NewGuid().ToString('N').Substring(0,6) + '.log')
$sshArgs = @(
  '-T',
  '-o', 'StrictHostKeyChecking=no',
  '-o', 'UserKnownHostsFile=NUL',
  '-o', 'ServerAliveInterval=20',
  '-R', '80:localhost:8080',
  'serveo.net'
)
$proc = Start-Process -FilePath 'ssh' -ArgumentList $sshArgs -NoNewWindow -PassThru `
  -RedirectStandardError $log -RedirectStandardOutput ($log + '.out')

$url = $null
for ($i = 0; $i -lt 60; $i++) {
  Start-Sleep -Milliseconds 500
  $text = ''
  if (Test-Path $log) { $text += (Get-Content $log -Raw -ErrorAction SilentlyContinue) }
  if (Test-Path ($log + '.out')) { $text += (Get-Content ($log + '.out') -Raw -ErrorAction SilentlyContinue) }
  if ($text -match '(https://[a-z0-9\-]+\.serveousercontent\.com)') { $url = $Matches[1]; break }
  if ($proc.HasExited) { break }
}

if (-not $url) {
  Write-Host ''
  Write-Host '  隧道建立失败（serveo 可能暂时不可用）。' -ForegroundColor Red
  Write-Host '  可以稍后重试，或改用静态托管（见 share\分享说明.md）。'
  Read-Host '按回车退出'
  exit 1
}

Write-Host ''
Write-Host '  ✓ 公网地址：' -ForegroundColor Green -NoNewline
Write-Host $url -ForegroundColor Yellow
Write-Host '    访客首次打开会看到一个 Continue to Site 提示页，点一下即可。'
Write-Host ''

Write-Host '  3) 生成二维码…'
try {
  & $py 'tools\make_qr.py' ($url + '/') '打开后点一下 Continue to Site 即可进入'
} catch {
  Write-Host '     二维码生成失败，可手动运行 tools\make_qr.py' -ForegroundColor Red
}

Write-Host ''
Write-Host '  ----------------------------------------'
Write-Host '  · 这个窗口不要关，关了链接立刻失效'
Write-Host '  · 电脑休眠 / 断网也会失效'
Write-Host '  · 链接变化后重新运行本脚本即可（二维码会自动更新）'
Write-Host '  · 要长期稳定，用静态托管：share\分享说明.md'
Write-Host ''
Read-Host '按回车结束并关闭隧道'

try { if (-not $proc.HasExited) { $proc.Kill() } } catch { }
