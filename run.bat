@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo [FrameLedger] 帧序 - 红果短剧制片洞察平台

where python >nul 2>nul
if errorlevel 1 goto no_python
python -B -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 goto no_python
python -B -c "import flask, flask_sqlalchemy, sqlalchemy, werkzeug, dotenv; from PIL import Image"
if errorlevel 1 (
  echo [错误] 缺少运行依赖，请执行 python -m pip install -r requirements.txt
  goto failed
)

rem src.launcher 读取 .env 的 HOST / PORT，仅首次缺库自动初始化。
rem 先绑定端口并轮询 /api/health，再打开浏览器。run.bat --check 仅检查启动。
python -X utf8 -B -m src.launcher %*
if errorlevel 1 (
  echo [错误] 服务启动或运行失败，请检查端口、数据库和上方错误信息。
  goto failed
)
exit /b 0

:no_python
echo [错误] 需要 Python 3.10 或以上版本，请检查安装与 PATH。
:failed
if /i not "%~1"=="--check" pause
exit /b 1
