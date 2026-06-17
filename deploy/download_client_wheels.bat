@echo off
chcp 65001 >nul
REM 仅下载客户端 wheel 到 offline_bundle\wheels\client\（可多次运行、可配合手动下载）
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set ROOT=%CD%
set WHEELS=%ROOT%\deploy\offline_bundle\wheels\client

echo.
call "%~dp0resolve_python.bat"
if errorlevel 1 exit /b 1
if not defined LOOK_PYTHON (
  echo 请: set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe
  exit /b 1
)

if not exist "%WHEELS%" mkdir "%WHEELS%"
echo 目标目录: %WHEELS%
echo 已有 .whl 不会被重复下载；缺的会继续下。
echo.

"%LOOK_PYTHON%" -m pip install --upgrade pip
"%LOOK_PYTHON%" -m pip download --default-timeout=600 --retries=10 --find-links="%WHEELS%" -r "%ROOT%\requirements.txt" pyinstaller -d "%WHEELS%"
if errorlevel 1 (
  echo.
  echo 仍有缺失。大文件可浏览器下载后放入上述目录，再重跑本 bat。
  echo 清单: deploy\offline_bundle\wheels\client\README.txt
  pause
  exit /b 1
)

echo.
echo wheel 已齐全。下一步: deploy\prepare_offline_client.bat
pause
