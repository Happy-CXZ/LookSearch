@echo off
chcp 65001 >nul
REM 221 server pack script - run on ONLINE Windows PC only (pip download is expected).
REM Do NOT run on 221. Output: deploy\offline_bundle\api_dist\LookSearchAPI\
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set ROOT=%CD%
set BUNDLE=%ROOT%\deploy\offline_bundle
set WHEELS=%BUNDLE%\wheels\backend
set API_OUT=%BUNDLE%\api_dist\LookSearchAPI
set PYVER=

echo.
echo === 1/4 检查 Python ===
call "%~dp0resolve_python.bat"
if errorlevel 1 exit /b 1
for /f "tokens=2 delims= " %%v in ('"%LOOK_PYTHON%" --version 2^>^&1') do set PYVER=%%v

echo.
echo === 2/4 下载后端 wheel（221 离线重装备份）===
if not exist "%BUNDLE%" mkdir "%BUNDLE%"
if not exist "%BUNDLE%\installers" mkdir "%BUNDLE%\installers"
if exist "%BUNDLE%\wheels\backend" rmdir /s /q "%BUNDLE%\wheels\backend"
if exist "%BUNDLE%\api_dist" rmdir /s /q "%BUNDLE%\api_dist"
mkdir "%BUNDLE%\wheels\backend" 2>nul
"%LOOK_PYTHON%" -m pip install --upgrade pip
"%LOOK_PYTHON%" -m pip download -r "%ROOT%\backend\requirements.txt" -d "%WHEELS%"
"%LOOK_PYTHON%" -m pip download pyinstaller -d "%WHEELS%"
if errorlevel 1 exit /b 1

echo.
echo === 3/4 独立 pack_venv + PyInstaller（避免 Anaconda 全局环境 PyQt 冲突）===
set PACK_VENV=%BUNDLE%\pack_venv
if exist "%PACK_VENV%" rmdir /s /q "%PACK_VENV%"
"%LOOK_PYTHON%" -m venv "%PACK_VENV%"
"%PACK_VENV%\Scripts\python.exe" -m pip install --no-index --find-links="%WHEELS%" -r "%ROOT%\backend\requirements.txt" pyinstaller
if errorlevel 1 (
  echo pack_venv 安装失败。
  exit /b 1
)
if exist "%BUNDLE%\build" rmdir /s /q "%BUNDLE%\build"
if exist "%BUNDLE%\api_dist" rmdir /s /q "%BUNDLE%\api_dist"
mkdir "%BUNDLE%\api_dist" 2>nul
"%PACK_VENV%\Scripts\python.exe" -m PyInstaller --noconfirm --distpath "%BUNDLE%\api_dist" --workpath "%BUNDLE%\build" "%ROOT%\deploy\looksearch_api.spec"
if errorlevel 1 (
  echo API 打包失败。请把本窗口完整报错发出来。
  exit /b 1
)
if not exist "%API_OUT%\LookSearchAPI.exe" (
  echo 未生成 %API_OUT%\LookSearchAPI.exe
  exit /b 1
)
echo 已生成: %API_OUT%\LookSearchAPI.exe

echo.
echo === 4/4 Write README_221.txt ===
(
  echo LookSearch API offline bundle for server 221
  echo Python pack version: %PYVER%
  echo Built: %DATE% %TIME%
  echo.
  echo Copy to 221 e.g. D:\Look_Search_APP\
  echo   deploy\offline_bundle\api_dist\LookSearchAPI\
  echo   deploy\start_production_offline.bat / .vbs / stop_api.bat
  echo   deploy\env.production.example -^> backend\.env
  echo   deploy\sql\
  echo.
  echo Start API: deploy\start_production_offline.bat
  echo Health: http://127.0.0.1:8000/health
) > "%BUNDLE%\README_221.txt"

echo.
echo ============================================================
echo DONE: deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe
echo Copy backend\ deploy\ and offline_bundle\ to 221, restart API.
echo Win10 client: deploy\prepare_offline_client.bat
echo ============================================================
pause
