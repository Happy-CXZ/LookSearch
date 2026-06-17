@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
REM Create a dedicated Win7 pack venv (PySide2 + PyInstaller). Run once, then prepare_offline_client.bat
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set WIN7_ROOT=%CD%
set DEPLOY=%WIN7_ROOT%\deploy
set PACK_ENV=%DEPLOY%\win7_pack_env
set WHEELS=%DEPLOY%\offline_bundle\wheels\client
set LOG=%DEPLOY%\offline_bundle\setup_win7_pack_env.log

echo [%DATE% %TIME%] === setup win7_pack_env start === > "%LOG%"

echo.
echo === Win7 pack environment setup ===
echo Target venv: %PACK_ENV%
echo.

REM --- find base Python 3.8-3.10 (NOT 3.8.0 broken env if user sets override) ---
set "BASE_PY="
if defined LOOK_PYTHON_OVERRIDE (
  set "BASE_PY=%LOOK_PYTHON_OVERRIDE%"
  goto :have_base
)

where py >nul 2>&1
if not errorlevel 1 (
  for %%V in (38 39 310) do (
    py -%%V -c "import sys; raise SystemExit(0 if (3,8)<=sys.version_info[:2]<=(3,10) else 1)" 2>nul
    if not errorlevel 1 (
      for /f "delims=" %%i in ('py -%%V -c "import sys; print(sys.executable)"') do set "BASE_PY=%%i"
      goto :have_base
    )
  )
)

for %%P in (
  "C:\Python38\python.exe"
  "D:\Python38\python.exe"
  "%USERPROFILE%\AppData\Local\Programs\Python\Python38\python.exe"
) do (
  if exist %%P (
    %%P -c "import sys; raise SystemExit(0 if (3,8)<=sys.version_info[:2]<=(3,10) else 1)" 2>nul
    if not errorlevel 1 (
      set "BASE_PY=%%~P"
      goto :have_base
    )
  )
)

echo [ERROR] No Python 3.8-3.10 found.
echo.
echo Install Python 3.8.10 amd64 from python.org, then either:
echo   1^) Check "Add to PATH" and "py launcher", rerun this script
echo   2^) set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe
echo      then rerun: LookSearch_Win7\deploy\setup_win7_pack_env.bat
echo.
echo Also install VC++ 2015-2022 x64 if PySide2 DLL fails:
echo   https://aka.ms/vs/17/release/vc_redist.x64.exe
pause
exit /b 1

:have_base
for /f "tokens=*" %%v in ('"%BASE_PY%" --version 2^>^&1') do echo Base Python: %%v
echo Base path: %BASE_PY%
echo Base: %BASE_PY%>> "%LOG%"

echo.
echo === Test PySide2 on base Python (optional) ===
"%BASE_PY%" "%DEPLOY%\verify_pyside2_pack.py" 2>> "%LOG%"
if errorlevel 1 (
  echo [WARN] Base Python cannot import PySide2 yet. Will install into venv from wheels.
)

echo.
echo === Create venv win7_pack_env ===
if exist "%PACK_ENV%" (
  echo Removing old win7_pack_env...
  rmdir /s /q "%PACK_ENV%" 2>nul
  ping -n 2 127.0.0.1 >nul
)
"%BASE_PY%" -m venv "%PACK_ENV%" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] venv failed. See: %LOG%
  pause
  exit /b 1
)
set "VENV_PY=%PACK_ENV%\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo [ERROR] Missing %VENV_PY%
  pause
  exit /b 1
)

echo.
echo === Download wheels if needed ===
if not exist "%WHEELS%" mkdir "%WHEELS%"
if not exist "%WHEELS%\PySide2-*.whl" (
  echo Downloading PySide2 wheels to %WHEELS% ...
  "%VENV_PY%" -m pip install --upgrade pip >> "%LOG%" 2>&1
  "%VENV_PY%" -m pip download --default-timeout=600 --retries=10 --find-links="%WHEELS%" -r "%WIN7_ROOT%\requirements.txt" pyinstaller -d "%WHEELS%" >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo [ERROR] pip download failed. Run: deploy\download_client_wheels.bat
    pause
    exit /b 1
  )
)

echo.
echo === Install PySide2 + PyInstaller into venv ===
"%VENV_PY%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%VENV_PY%" -m pip install --no-index --find-links="%WHEELS%" -r "%WIN7_ROOT%\requirements.txt" pyinstaller >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pip install failed. See: %LOG%
  pause
  exit /b 1
)

echo.
echo === Verify PySide2 in venv ===
"%VENV_PY%" "%DEPLOY%\verify_pyside2_pack.py" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] PySide2 check failed in win7_pack_env.
  echo   1^) Install VC++ 2015-2022 x64 and reboot
  echo   2^) Use Python 3.8.10: set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe
  echo   3^) See log: %LOG%
  pause
  exit /b 1
)

echo.
echo ========== win7_pack_env READY ==========
echo.
echo Venv Python:
echo   %VENV_PY%
echo.
echo Next: pack Win7 client
echo   set LOOK_PYTHON_OVERRIDE=%VENV_PY%
echo   LookSearch_Win7\deploy\prepare_offline_client.bat
echo.
echo Or run:
echo   LookSearch_Win7\deploy\pack_win7_client.bat
echo.
echo [%DATE% %TIME%] === setup win7_pack_env OK === >> "%LOG%"
pause
exit /b 0
