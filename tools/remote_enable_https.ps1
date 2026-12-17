# 在服务器上给 IIS 站点配置自签名 HTTPS（供 Chrome 158+ 正常打开）
Import-Module WebAdministration -ErrorAction Stop

$ErrorActionPreference = 'Continue'
$sitePath = 'C:\wwwroot\tingshuo'
$ip = '49.233.210.164'

Write-Output "=== 现有站点 ==="
Get-Website | ForEach-Object {
  $b = ($_.bindings.Collection | ForEach-Object { $_.bindingInformation }) -join ' | '
  Write-Output ("{0}  state={1}  path={2}  bindings={3}" -f $_.name, $_.state, $_.physicalPath, $b)
}

$site = Get-Website | Where-Object { $_.physicalPath -eq $sitePath } | Select-Object -First 1
if (-not $site) {
  Write-Output "!! 找不到物理路径为 $sitePath 的站点，改用默认站点"
  $site = Get-Website | Where-Object { $_.name -eq 'Default Web Site' } | Select-Object -First 1
}
if (-not $site) { Write-Output "!! 没有任何站点"; exit 1 }
Write-Output "目标站点: $($site.name)"

# 1) 证书
$cert = Get-ChildItem Cert:\LocalMachine\My | Where-Object {
  $_.Subject -like "*$ip*" -and $_.NotAfter -gt (Get-Date)
} | Select-Object -First 1

if (-not $cert) {
  Write-Output "=== 创建自签名证书 ==="
  $cert = New-SelfSignedCertificate -DnsName $ip -CertStoreLocation 'Cert:\LocalMachine\My' `
    -NotAfter (Get-Date).AddYears(3) -KeyExportPolicy Exportable `
    -KeyUsage DigitalSignature, KeyEncipherment -TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.1')
  Write-Output "已创建: $($cert.Thumbprint)"
} else {
  Write-Output "已存在证书: $($cert.Thumbprint)"
}

# 2) 绑定 443
$hasHttps = $site.bindings.Collection | Where-Object { $_.protocol -eq 'https' }
if (-not $hasHttps) {
  Write-Output "=== 添加 443 绑定 ==="
  New-WebBinding -Name $site.name -Protocol https -Port 443 -IPAddress '*' -HostHeader '' -SslFlags 0 | Out-Null
} else {
  Write-Output "已有 https 绑定: $($hasHttps.bindingInformation)"
}

# 3) 绑证书
Write-Output "=== 绑定证书到 0.0.0.0:443 ==="
& netsh http delete sslcert ipport=0.0.0.0:443 2>$null | Out-Null
& netsh http add sslcert ipport=0.0.0.0:443 certhash=$($cert.Thumbprint) appid="{4dc3e181-e14b-4a21-b022-59fc669b0914}" 2>&1 | Out-String | Write-Output

# 4) 防火墙放行 443
Write-Output "=== 防火墙放行 443 ==="
if (-not (Get-NetFirewallRule -DisplayName 'Tingstuo HTTPS 443' -ErrorAction SilentlyContinue)) {
  New-NetFirewallRule -DisplayName 'Tingstuo HTTPS 443' -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow | Out-Null
  Write-Output "已添加防火墙规则"
} else {
  Write-Output "防火墙规则已存在"
}

# 5) 校验
Write-Output "=== 校验 ==="
Start-Sleep -Seconds 1
$r = Invoke-WebRequest "https://127.0.0.1/student/home.html" -UseBasicParsing -TimeoutSec 10 -SkipCertificateCheck -ErrorAction SilentlyContinue
if ($r) { Write-Output "本机 HTTPS 访问: $($r.StatusCode)" } else { Write-Output "本机 HTTPS 访问失败" }
& netsh http show sslcert ipport=0.0.0.0:443 2>&1 | Select-String 'IP:port|Certificate Hash|Application ID' | ForEach-Object { Write-Output $_.ToString().Trim() }
