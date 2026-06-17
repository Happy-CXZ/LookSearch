@echo off
chcp 65001 >nul
REM 仅在 221 本机联调客户端时用（API 也在本机 127.0.0.1:8000）
cd /d "%~dp0"
set LOOK_API_BASE=http://127.0.0.1:8000
if not exist "%~dp0LookSearch\LookSearch.exe" (
  echo 未找到 LookSearch\LookSearch.exe
  echo 请将 client_dist\LookSearch 整个文件夹拷到本 bat 同目录并重命名为 LookSearch。
  pause
  exit /b 1
)
if not exist "%~dp0LookSearch\_internal\PySide6\Qt6Core.dll" (
  echo 客户端不完整：缺少 _internal\PySide6\Qt6Core.dll
  echo 不能只复制 LookSearch.exe，必须复制整个 LookSearch 文件夹。
  pause
  exit /b 1
)
if not exist "%~dp0LookSearch\_internal\PySide6\plugins\platforms\qwindows.dll" (
  echo 客户端不完整：缺少 Qt 平台插件 qwindows.dll
  echo 请在开发机重跑 deploy\prepare_offline_client.bat 后整包覆盖。
  pause
  exit /b 1
)
start "" "%~dp0LookSearch\LookSearch.exe"
