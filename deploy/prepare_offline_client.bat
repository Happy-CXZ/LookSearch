@echo off
chcp 65001 >nul
REM Client pack - run on ONLINE Windows PC. Output: offline_bundle\client_dist\LookSearch\
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set ROOT=%CD%
set BUNDLE=%ROOT%\deploy\offline_bundle
set WHEELS=%BUNDLE%\wheels\client
set CLIENT_OUT=%BUNDLE%\client_dist\LookSearch
set PACK_VENV=%BUNDLE%\pack_client_venv
set LOG=%BUNDLE%\client_pack.log
set PYVER=

echo [%DATE% %TIME%] === client pack start === > "%LOG%"

echo.
echo === 1/4 Check Python (need 3.10+, not PATH 3.8) ===
call "%~dp0resolve_python.bat" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail
if not defined LOOK_PYTHON (
  echo [ERROR] LOOK_PYTHON not set. Try: set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe
  goto :fail
)
for /f "tokens=2 delims= " %%v in ('"%LOOK_PYTHON%" --version 2^>^&1') do set PYVER=%%v
echo Using: %LOOK_PYTHON% ^(%PYVER%^)
echo Python: %LOOK_PYTHON% %PYVER%>> "%LOG%"
echo %PYVER%| findstr /r "^3\.13" >nul 2>&1
if not errorlevel 1 (
  echo.
  echo [WARN] Python 3.13 detected. For Win7/Server2016 targets prefer 3.10 or 3.11:
  echo        set LOOK_PYTHON_OVERRIDE=D:\Python311\python.exe
  echo.
)

echo.
echo === 2/4 Download client wheels (may take 10-30 min, see client_pack.log) ===
if not exist "%BUNDLE%" mkdir "%BUNDLE%"
if not exist "%WHEELS%" mkdir "%WHEELS%"
echo Wheels dir: %WHEELS%
echo You may put .whl files there manually; see wheels\client\README.txt
echo Running pip download... output in deploy\offline_bundle\client_pack.log
"%LOOK_PYTHON%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%LOOK_PYTHON%" -m pip download --default-timeout=600 --retries=10 --find-links="%WHEELS%" -r "%ROOT%\requirements.txt" pyinstaller -d "%WHEELS%" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pip download failed. Check: %LOG%
  echo Or run: deploy\download_client_wheels.bat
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
    echo [ERROR] Cannot delete pack_client_venv
    echo Close Cursor/IDE and any python.exe, then manually delete:
    echo   %PACK_VENV%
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
for /f "tokens=*" %%v in ('"%PACK_VENV%\Scripts\python.exe" --version 2^>^&1') do (
  echo venv Python: %%v
  echo venv Python: %%v>> "%LOG%"
)
"%PACK_VENV%\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info[:2]>=(3,10) else 1)" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pack_client_venv is not Python 3.10+. Delete folder and retry:
  echo   %PACK_VENV%
  goto :fail
)
echo Installing PySide6 + PyInstaller from local wheels...
"%PACK_VENV%\Scripts\python.exe" -m pip install --no-index --find-links="%WHEELS%" -r "%ROOT%\requirements.txt" pyinstaller >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pip install in venv failed. See: %LOG%
  goto :fail
)
"%PACK_VENV%\Scripts\python.exe" "%ROOT%\deploy\verify_pyside6_pack.py" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] PySide6 QtCore check failed. See: %LOG%
  goto :fail
)
"%PACK_VENV%\Scripts\python.exe" -c "import PyInstaller" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] PyInstaller not installed.
  goto :fail
)
echo 3/4 venv OK.

echo.
echo === 4/4 PyInstaller (output client_dist\LookSearch\) ===
if exist "%BUNDLE%\client_build" rmdir /s /q "%BUNDLE%\client_build"
if exist "%BUNDLE%\client_dist" rmdir /s /q "%BUNDLE%\client_dist"
mkdir "%BUNDLE%\client_dist" 2>nul
"%PACK_VENV%\Scripts\python.exe" -m PyInstaller --noconfirm --distpath "%BUNDLE%\client_dist" --workpath "%BUNDLE%\client_build" "%ROOT%\deploy\look_app_client.spec" >> "%LOG%" 2>&1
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
(
  echo Win10 client offline bundle
  echo Python: %PYVER%
  echo Built: %DATE% %TIME%
) > "%BUNDLE%\README_client.txt"
echo [%DATE% %TIME%] === client pack OK === >> "%LOG%"
echo Copy client_dist\LookSearch\ and deploy\client_launcher.bat to office PCs.
pause
exit /b 0

:fail
echo.
echo ========== PACK FAILED ==========
echo Log: deploy\offline_bundle\client_pack.log
echo [%DATE% %TIME%] === client pack FAILED === >> "%LOG%"
pause
exit /b 1
