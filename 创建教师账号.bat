@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 听说课堂 - 创建教师账号

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [错误] 未找到虚拟环境：%VENV_PY%
    echo 请先双击运行“启动网站.bat”完成环境初始化，再运行本脚本。
    echo.
    pause
    exit /b 1
)

echo 正在初始化数据库（如尚未初始化）...
"%VENV_PY%" "%~dp0backend\scripts\create_teacher.py"
if errorlevel 1 (
    echo.
    echo [失败] 教师账号创建未成功，请查看上方提示信息。
) else (
    echo.
    echo [完成] 教师账号已写入数据库。启动网站后请用浏览器打开：
    echo        http://127.0.0.1:8000/teacher/login.html
)
echo.
pause
