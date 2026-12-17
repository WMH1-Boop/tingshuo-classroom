@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 听说课堂 - 本地网站（后端 + 前端）

echo ============================================
echo   听说课堂 · 本地网站
echo   后端：Python + FastAPI + SQLite
echo ============================================
echo.

rem ---------- 1. 查找 Python ----------
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (
  python --version >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo [x] 未找到 Python 3。
  echo     请到 https://www.python.org/downloads/windows/ 下载安装，
  echo     安装时务必勾选 "Add python.exe to PATH"，然后重新双击本文件。
  echo.
  pause
  exit /b 1
)

rem ---------- 2. 虚拟环境 ----------
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo [1/3] 首次运行：正在创建虚拟环境 .venv ...
  %PY% -m venv "%~dp0.venv"
  if errorlevel 1 (
    echo [x] 虚拟环境创建失败。
    pause
    exit /b 1
  )
)

rem ---------- 3. 依赖 ----------
if not exist "%~dp0.venv\.deps_ok" (
  echo [2/3] 首次运行：正在安装依赖，请稍候（约 1-3 分钟）...
  "%VENV_PY%" -m pip install --upgrade pip --quiet
  "%VENV_PY%" -m pip install -r "%~dp0backend\requirements.txt"
  if errorlevel 1 (
    echo     默认源安装失败，改用国内镜像重试...
    "%VENV_PY%" -m pip install -r "%~dp0backend\requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple
  )
  if errorlevel 1 (
    echo [x] 依赖安装失败，请检查网络后重试。
    pause
    exit /b 1
  )
  echo ok> "%~dp0.venv\.deps_ok"
)

rem ---------- 4. 启动 ----------
echo.
echo [3/3] 正在启动服务...
echo       本机访问： http://127.0.0.1:8000/
echo       接口文档： http://127.0.0.1:8000/docs
echo       健康检查： http://127.0.0.1:8000/api/health
echo.
echo   关闭本窗口即可停止服务。
echo ============================================
echo.

start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:8000/'"

"%VENV_PY%" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log

echo.
echo 服务已停止。按任意键关闭窗口。
pause >nul
