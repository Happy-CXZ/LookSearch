@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set ROOT=%CD%
set OUTDIR=%ROOT%\deploy\sql\generated
if not exist "%OUTDIR%" mkdir "%OUTDIR%"

if "%~2"=="" (
  echo.
  echo Usage: deploy\gen_app_user.bat username password [tenant_id^|bureau]
  echo Example: deploy\gen_app_user.bat admin MyPass123 20
  echo Example: deploy\gen_app_user.bat gwk MyPass123 bureau
  echo.
  echo Output: deploy\sql\generated\
  pause
  exit /b 1
)

call "%~dp0resolve_python.bat"
if errorlevel 1 (
  echo resolve_python failed. Try: set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe
  pause
  exit /b 1
)
if not defined LOOK_PYTHON (
  echo LOOK_PYTHON not set.
  pause
  exit /b 1
)

set "USER=%~1"
set "PASS=%~2"
set "TID=%~3"
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value 2^>nul') do set DT=%%I
set STAMP=!DT:~0,8!_!DT:~8,6!
if not defined STAMP set STAMP=%RANDOM%

if /i "!TID!"=="bureau" (
  set "OUT=!OUTDIR!\app_user_!USER!_bureau_!STAMP!.sql"
  echo Generating SQL for bureau ^(tenant_id=0, shared across bureau IPs^)...
  "!LOOK_PYTHON!" "!ROOT!\backend\scripts\gen_app_user_sql.py" "!USER!" "!PASS!" --role bureau -o "!OUT!"
) else if "!TID!"=="" (
  set "OUT=!OUTDIR!\app_user_!USER!_all_!STAMP!.sql"
  echo Generating SQL for all tenants in schema_link...
  "!LOOK_PYTHON!" "!ROOT!\backend\scripts\gen_app_user_sql.py" "!USER!" "!PASS!" -o "!OUT!"
) else (
  set "OUT=!OUTDIR!\app_user_!USER!_tid!TID!_!STAMP!.sql"
  echo Generating SQL for tenant_id=!TID!...
  "!LOOK_PYTHON!" "!ROOT!\backend\scripts\gen_app_user_sql.py" "!USER!" "!PASS!" --tenant-id !TID! -o "!OUT!"
)

if errorlevel 1 (
  echo Failed. Run: pip install bcrypt
  pause
  exit /b 1
)

if not exist "!OUT!" (
  echo ERROR: file not created: !OUT!
  pause
  exit /b 1
)

echo.
echo OK: !OUT!
explorer "!OUTDIR!"
pause
