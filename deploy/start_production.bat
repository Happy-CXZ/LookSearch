@echo off
chcp 65001 >nul
cd /d "%~dp0..\backend"
echo.
echo 医智互通 API 生产模式 — 监听 0.0.0.0:8000
echo 请确认 backend\.env 已配置（见 deploy\env.production.example）
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
if errorlevel 1 pause
