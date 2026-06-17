@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
REM Win7 client pack - PySide2/Qt5. Output: client_dist\LookSearch_Win7\
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set WIN7_ROOT=%CD%
set BUNDLE=%WIN7_ROOT%\deploy\offline_bundle
set WHEELS=%BUNDLE%\wheels\client
set CLIENT_OUT=%BUNDLE%\client_dist\LookSearch_Win7
set PACK_VENV=%BUNDLE%\pack_client_venv
set LOG=%BUNDLE%\client_pack.log
set PYVER=

echo [%DATE% %TIME%] === Win7 client pack start === > "%LOG%"

echo.
echo === 1/4 Check Python (need 3.8-3.10, recommend 3.8.10 for Win7) ===
call "%~dp0resolve_python_win7.bat" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
if not defined LOOK_PYTHON (
  echo [ERROR] LOOK_PYTHON not set.
  echo Example: set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe
  goto :fail
)
for /f "tokens=2 delims= " %%v in ('"%LOOK_PYTHON%" --version 2^>^&1') do set PYVER=%%v
echo Using: %LOOK_PYTHON% ^(%PYVER%^)
echo Python: %LOOK_PYTHON% %PYVER%>> "%LOG%"
echo %PYVER%| findstr /r "^3\.1[1-9] ^3\.13" >nul 2>&1
if not errorlevel 1 (
  echo [ERROR] PySide2 has no wheel for Python 3.11+. Use 3.8.10 or 3.9/3.10 only.
  goto :fail
)

echo.
echo === 2/4 Download wheels PySide2/Qt5 (see client_pack.log) ===
if not exist "%BUNDLE%" mkdir "%BUNDLE%"
if not exist "%WHEELS%" mkdir "%WHEELS%"
echo Wheels dir: %WHEELS%
echo See: LookSearch_Win7\deploy\offline_bundle\wheels\client\README.txt
echo Running pip download...
"%LOOK_PYTHON%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%LOOK_PYTHON%" -m pip download --default-timeout=600 --retries=10 --find-links="%WHEELS%" -r "%WIN7_ROOT%\requirements.txt" pyinstaller -d "%WHEELS%" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pip download failed. See: %LOG%
  echo Or: LookSearch_Win7\deploy\download_client_wheels.bat
  goto :fail
)
echo 2/4 wheels OK.

echo.
echo === 3/4 Create pack_client_venv ===
if exist "%PACK_VENV%" (
  echo Removing old pack_client_venv...
  rmdir /s /q "%PACK_VENV%" 2>nul
  ping -n 2 127.0.0.1 >nul
  if exist "%PACK_VENV%" (
    echo [ERROR] Cannot delete %PACK_VENV%
    goto :fail
  )
)
echo Creating venv with: %LOOK_PYTHON%
"%LOOK_PYTHON%" -m venv "%PACK_VENV%" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
if not exist "%PACK_VENV%\Scripts\python.exe" (
  echo [ERROR] venv python.exe missing.
  goto :fail
)
for /f "tokens=*" %%v in ('"%PACK_VENV%\Scripts\python.exe" --version 2^>^&1') do echo venv Python: %%v
"%PACK_VENV%\Scripts\python.exe" -c "import sys; raise SystemExit(0 if (3,8)<=sys.version_info[:2]<=(3,10) else 1)" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] venv must be Python 3.8-3.10 for PySide2.
  goto :fail
)
echo Installing PySide2 + PyInstaller from local wheels...
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
"%PACK_VENV%\Scripts\python.exe" -m pip install --no-index --find-links="%WHEELS%" -r "%WIN7_ROOT%\requirements.txt" pyinstaller >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pip install failed. See: %LOG%
  goto :fail
)
"%PACK_VENV%\Scripts\python.exe" "%WIN7_ROOT%\deploy\verify_pyside2_pack.py" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] PySide2 QtCore check failed. See: %LOG%
  goto :fail
)
echo 3/4 venv OK.

echo.
echo === 4/4 PyInstaller -^> LookSearch_Win7\ ===
if exist "%BUNDLE%\client_build" rmdir /s /q "%BUNDLE%\client_build"
if exist "%BUNDLE%\client_dist" rmdir /s /q "%BUNDLE%\client_dist"
mkdir "%BUNDLE%\client_dist" 2>nul
"%PACK_VENV%\Scripts\python.exe" -m PyInstaller --noconfirm --distpath "%BUNDLE%\client_dist" --workpath "%BUNDLE%\client_build" "%WIN7_ROOT%\deploy\look_app_client_win7.spec" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] PyInstaller failed. See: %LOG%
  goto :fail
)
if not exist "%CLIENT_OUT%\LookSearch.exe" (
  echo [ERROR] Missing %CLIENT_OUT%\LookSearch.exe
  goto :fail
)

echo.
echo DONE: %CLIENT_OUT%\LookSearch.exe
echo Python: %PYVER%
echo [%DATE% %TIME%] === Win7 client pack OK === >> "%LOG%"
echo Copy LookSearch_Win7\ folder + LookSearch_Win7\deploy\client_launcher.bat to 10.179.128.22
pause
exit /b 0

:fail
echo.
echo ========== WIN7 PACK FAILED ==========
echo Log: LookSearch_Win7\deploy\offline_bundle\client_pack.log
echo [%DATE% %TIME%] === Win7 client pack FAILED === >> "%LOG%"
pause
exit /b 1
