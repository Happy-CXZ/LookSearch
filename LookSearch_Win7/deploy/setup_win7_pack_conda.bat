@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
REM Win7 pack: conda env lookpack_win7 = Python 3.8 only; PySide2/PyInstaller from local wheels.
setlocal EnableDelayedExpansion
cd /d "%~dp0.."
set WIN7_ROOT=%CD%
set "ENV_NAME=lookpack_win7"
set WHEELS=%WIN7_ROOT%\deploy\offline_bundle\wheels\client
set LOG=%WIN7_ROOT%\deploy\offline_bundle\setup_conda.log

echo [%DATE% %TIME%] === setup lookpack_win7 === > "%LOG%"

where conda >nul 2>&1
if errorlevel 1 (
  echo [ERROR] conda not in PATH. Use Anaconda Prompt.
  pause
  exit /b 1
)

echo.
echo === Conda env %ENV_NAME%: Python 3.8 only ===
echo PySide2 + PyInstaller from local wheels:
echo   %WHEELS%
echo.

conda env list | findstr /i /c:"%ENV_NAME% " >nul 2>&1
if errorlevel 1 (
  call conda create -n %ENV_NAME% -y python=3.8 pip >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo [ERROR] conda create failed. See: %LOG%
    pause
    exit /b 1
  )
) else (
  echo Env %ENV_NAME% already exists, skip conda create.
)

dir /b "%WHEELS%\PySide2-*.whl" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] No PySide2 wheel in %WHEELS%
  echo Run: LookSearch_Win7\deploy\download_client_wheels.bat
  pause
  exit /b 1
)

echo.
echo === pip install from wheels ^(no download^) ===
call conda run -n %ENV_NAME% python -m pip install --upgrade pip >> "%LOG%" 2>&1
call conda run -n %ENV_NAME% python -m pip install --no-index --find-links="%WHEELS%" -r "%WIN7_ROOT%\requirements.txt" pyinstaller >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] pip install from wheels failed. See: %LOG%
  pause
  exit /b 1
)

for /f "delims=" %%i in ('conda run -n %ENV_NAME% python -c "import sys; print(sys.executable)"') do set "CONDA_PY=%%i"
if not exist "!CONDA_PY!" (
  echo [ERROR] Cannot find python in %ENV_NAME%
  pause
  exit /b 1
)

echo.
echo === Verify PySide2 ===
conda run -n %ENV_NAME% python "%WIN7_ROOT%\deploy\verify_pyside2_pack.py" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] PySide2 check failed. Install VC++ 2015-2022 x64, reboot, rerun.
  pause
  exit /b 1
)

echo.
echo ========== %ENV_NAME% READY ==========
echo Python: !CONDA_PY!
echo.
echo Pack:
echo   conda activate %ENV_NAME%
echo   LookSearch_Win7\deploy\prepare_offline_client.bat
echo.
pause
exit /b 0
