@echo off
chcp 65001 >nul
REM 在有网开发机运行：下载 bcrypt wheel，拷到内网后 install_bcrypt_intranet.bat 安装
setlocal
cd /d "%~dp0.."
set ROOT=%CD%
set WHEELS=%ROOT%\deploy\offline_bundle\wheels\bcrypt

call "%~dp0resolve_python.bat"
if errorlevel 1 exit /b 1

if not exist "%WHEELS%" mkdir "%WHEELS%"
echo 目标: %WHEELS%
echo 使用 Python: %LOOK_PYTHON%
echo.

"%LOOK_PYTHON%" -m pip install --upgrade pip
"%LOOK_PYTHON%" -m pip download bcrypt -d "%WHEELS%"

if errorlevel 1 (
  echo 下载失败
  pause
  exit /b 1
)

echo.
echo 请将以下一并拷到内网 221:
echo   deploy\offline_bundle\wheels\bcrypt\     ^(.whl 文件^)
echo   deploy\install_bcrypt_intranet.bat
echo   backend\scripts\gen_app_user_sql.py
echo   backend\scripts\hash_password.py         ^(可选^)
echo.
echo 内网 Python 版本须与下载 wheel 的 cp3xx 标签一致。
pause
