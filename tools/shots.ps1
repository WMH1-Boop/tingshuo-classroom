param(
  [Parameter(Mandatory = $true)][string]$Pages,
  [int]$Width = 390,
  [int]$Height = 844,
  [string]$Suffix = "m",
  [switch]$Mobile
)
# 用法: .\shots.ps1 -Pages "student/home,teacher/dashboard" -Mobile
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$outDir = Join-Path $root "tools\shots"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

foreach ($p in $Pages.Split(",")) {
  $name = $p.Trim()
  if (-not $name) { continue }
  $file = ($name -replace "[/\\]", "-")
  $out = Join-Path $outDir "$file-$Suffix.png"
  if (Test-Path $out) { Remove-Item $out -Force }
  $url = "http://127.0.0.1:8123/$name.html"
  $scale = if ($Mobile) { "--force-device-scale-factor=2" } else { "--force-device-scale-factor=1" }
  & $chrome --headless=new --disable-gpu --hide-scrollbars --force-prefers-reduced-motion `
    $scale --user-data-dir="$root\tools\_chrome" --window-size="$Width,$Height" `
    --virtual-time-budget=3800 --screenshot="$out" $url 2>&1 | Out-Null
  if (Test-Path $out) { "OK   $file-$Suffix  ($([math]::Round((Get-Item $out).Length/1024))KB)" }
  else { "FAIL $file-$Suffix" }
}
