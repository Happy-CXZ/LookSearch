@echo off
chcp 65001 >nul
REM 仅下载 Win7 客户端 wheel 到 offline_bundle\wheels\client\
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set WIN7_ROOT=%CD%
set WHEELS=%WIN7_ROOT%\deploy\offline_bundle\wheels\client

echo.
call "%~dp0resolve_python_win7.bat"
if errorlevel 1 exit /b 1
if not defined LOOK_PYTHON (
  echo 请: set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe
  exit /b 1
)

if not exist "%WHEELS%" mkdir "%WHEELS%"
echo 目标目录: %WHEELS%
echo.

"%LOOK_PYTHON%" -m pip install --upgrade pip
"%LOOK_PYTHON%" -m pip download --default-timeout=600 --retries=10 --find-links="%WHEELS%" -r "%WIN7_ROOT%\requirements.txt" pyinstaller -d "%WHEELS%"
if errorlevel 1 (
  echo 仍有缺失。详见: deploy\offline_bundle\wheels\client\README.txt
  pause
  exit /b 1
)

echo.
echo wheel 已齐全。下一步: LookSearch_Win7\deploy\prepare_offline_client.bat
pause
