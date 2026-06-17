@echo off
chcp 65001 >nul
REM 内网 221 运行：离线安装 bcrypt（仅用于 gen_app_user_sql.py 生成密码 SQL）
setlocal
cd /d "%~dp0.."
set ROOT=%CD%
set WHEELS=%ROOT%\deploy\offline_bundle\wheels\bcrypt

where python >nul 2>&1
if errorlevel 1 (
  echo 未找到 python，请确认已安装并加入 PATH，或改用完整路径运行。
  pause
  exit /b 1
)

echo Python:
python --version
echo.

if not exist "%WHEELS%" (
  echo 缺少 wheel 目录: %WHEELS%
  echo 请先从开发机拷入 deploy\offline_bundle\wheels\bcrypt\
  pause
  exit /b 1
)

python -m pip install --no-index --find-links="%WHEELS%" bcrypt
if errorlevel 1 (
  echo.
  echo 安装失败。常见原因: 内网 Python 版本与 wheel 不匹配 ^(如开发机 3.11、内网 3.8^)。
  echo 请在开发机用「与内网相同版本」的 Python 重跑 deploy\download_bcrypt_wheels.bat
  pause
  exit /b 1
)

echo.
echo bcrypt 已安装。测试:
python -c "import bcrypt; print('ok', bcrypt.__version__)"
echo.
echo 生成 admin SQL 示例:
echo   cd /d %ROOT%\backend
echo   python scripts\gen_app_user_sql.py admin 你的密码
echo   python scripts\gen_app_user_sql.py user1 你的密码 --role user
pause
