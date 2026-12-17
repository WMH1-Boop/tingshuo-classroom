@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo.
echo   听说课堂 · 本地预览服务器
echo   ----------------------------------------
echo.

set "PY="
python --version >nul 2>nul && set "PY=python"
if not defined PY ( py -3 --version >nul 2>nul && set "PY=py -3" )
if not defined PY (
  if exist "%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" (
    set "PY=%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
  )
)
if not defined PY (
  echo   [x] 没有找到 Python。请安装 Python 3 后重试，
  echo       或直接把 index.html 拖进浏览器（功能同样可用，但没有局域网地址）。
  echo.
  pause
  exit /b 1
)

echo   [1] 本机浏览器访问:
echo       http://127.0.0.1:8080/
echo.

for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
  set "ip=%%a"
  set "ip=!ip: =!"
  echo   [2] 手机扫码 / 同 WiFi 访问:  http://!ip!:8080/
)

echo.
echo   [3] 已生成二维码: share\扫码进入.png
echo.
echo   按 Ctrl+C 结束服务
echo   ----------------------------------------
echo.

start "" "http://127.0.0.1:8080/"
%PY% -m http.server 8080 --bind 0.0.0.0
