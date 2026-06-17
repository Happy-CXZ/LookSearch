@echo off
chcp 65001 >nul
REM 打包完成后，在本机【断网】运行本脚本，验证 221 上是否还能启动（模拟内网）。
REM 不会执行 pip download / pip install。
cd /d "%~dp0.."
set EXE=%CD%\deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe

if not exist "%EXE%" (
  echo 未找到 %EXE%
  echo 请先在有网环境运行 deploy\prepare_offline_server.bat
  pause
  exit /b 1
)
if not exist "%CD%\backend\.env" (
  echo 测试需要 backend\.env（可从 deploy\env.production.example 复制并填写）
  pause
  exit /b 1
)

echo.
echo ============================================================
echo 离线启动测试 — 请确认本机已断网（或禁用网卡）后再继续
echo 本脚本不会下载任何依赖；只启动已打包的 LookSearchAPI.exe
echo ============================================================
pause

cd /d "%CD%\backend"
echo 启动中... 另开浏览器访问 http://127.0.0.1:8000/health
"%EXE%"
