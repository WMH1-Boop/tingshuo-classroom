# 把 dist/ 上传到 SSH 服务器（Windows OpenSSH 自带 scp，无需额外工具）
#
# 用法：
#   .\tools\deploy_ssh.ps1 -Host 192.168.77.24 -User argus -RemotePath /var/www/tingstuo
#
# 可选：
#   -Port 22            端口
#   -Key  C:\path\id_rsa  指定私钥（默认用 ssh 配置/默认密钥）
#   -Root               带 sudo 写到需要 root 的目录（如 /var/www/html）
#
# 说明：先上传到远端用户目录下的临时目录，再由远端 mv 到目标路径，
#      避免半途失败把线上目录清空。

param(
  [Parameter(Mandatory = $true)][string]$HostName,
  [string]$User = "argus",
  [int]$Port = 22,
  [Parameter(Mandatory = $true)][string]$RemotePath,
  [string]$Key = "",
  [switch]$Root
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$dist = Join-Path $root "dist"

if (-not (Test-Path (Join-Path $dist "index.html"))) {
  Write-Host "dist/ 不存在或不完整，先运行：python tools/build_dist.py" -ForegroundColor Red
  exit 1
}

$sshOpts = @("-o", "ConnectTimeout=6", "-p", "$Port")
$scpOpts = @("-o", "ConnectTimeout=6", "-P", "$Port", "-r")
if ($Key) { $sshOpts += @("-i", $Key); $scpOpts += @("-i", $Key) }

Write-Host "[1/4] 测试连接 $User@$HostName`:$Port ..."
& ssh @sshOpts "$User@$HostName" "echo connected && uname -a"
if ($LASTEXITCODE -ne 0) { Write-Host "连接失败，检查网络/账号/密钥" -ForegroundColor Red; exit 1 }

$stamp = Get-Date -Format "yyyyMMddHHmmss"
$stage = "/tmp/tingstuo-$stamp"

Write-Host "[2/4] 上传 dist -> $stage ..."
& scp @scpOpts $dist "${User}@${HostName}:$stage"
if ($LASTEXITCODE -ne 0) { Write-Host "上传失败" -ForegroundColor Red; exit 1 }

Write-Host "[3/4] 替换 $RemotePath ..."
$cmd = if ($Root) {
  "sudo mkdir -p '$RemotePath' && sudo rm -rf '$RemotePath'/* && sudo cp -r '$stage'/* '$RemotePath'/ && sudo chmod -R 755 '$RemotePath' && rm -rf '$stage' && ls '$RemotePath' | head"
} else {
  "mkdir -p '$RemotePath' && rm -rf '$RemotePath'/* && cp -r '$stage'/* '$RemotePath'/ && rm -rf '$stage' && ls '$RemotePath' | head"
}
& ssh @sshOpts "$User@$HostName" $cmd
if ($LASTEXITCODE -ne 0) { Write-Host "替换失败" -ForegroundColor Red; exit 1 }

Write-Host "[4/4] 校验远端文件 ..."
& ssh @sshOpts "$User@$HostName" "test -f '$RemotePath/index.html' && test -d '$RemotePath/assets' && echo 'OK: index.html + assets 就位'"

Write-Host ""
Write-Host "完成。若用 nginx，站点根目录指向 $RemotePath 即可：" -ForegroundColor Green
Write-Host "  server { listen 80; root $RemotePath; index index.html; try_files \$uri \$uri/ /index.html; }"
