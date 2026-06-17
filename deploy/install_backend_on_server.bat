@echo off
chcp 65001 >nul
REM 221 上 venv 因路径不同无法使用时：用本机已安装的 Python + 离线 wheel 重建 backend\venv
REM 前提：deploy\offline_bundle\wheels\backend 已随 U 盘带入；Python 版本与打包机一致。
cd /d "%~dp0.."
set WHEELS=%CD%\deploy\offline_bundle\wheels\backend
set VENV=%CD%\backend\venv
if not exist "%WHEELS%" (
  echo 缺少 wheel 目录: %WHEELS%
  pause
  exit /b 1
)
python --version >nul 2>&1
if errorlevel 1 (
  echo 221 上未安装 Python。请先运行 deploy\offline_bundle\installers\ 下的离线安装包。
  pause
  exit /b 1
)
echo 重建 %VENV% ...
if exist "%VENV%" rmdir /s /q "%VENV%"
python -m venv "%VENV%"
call "%VENV%\Scripts\activate.bat"
python -m pip install --no-index --find-links="%WHEELS%" -r "%CD%\backend\requirements.txt"
if errorlevel 1 (
  echo 安装失败。请确认 Python 小版本与打包机一致（如均为 3.11.x）。
  pause
  exit /b 1
)
deactivate
echo 完成。可用 backend\venv\Scripts\python.exe 或修改 start_production_offline.bat 指向此 venv。
pause
