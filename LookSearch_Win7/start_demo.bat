@echo off
chcp 65001 >nul
REM Win7 demo - no MySQL, no backend. Needs Python 3.8-3.10 + PySide2.
cd /d "%~dp0"
set LOOK_DEMO=1

echo [Demo] LOOK_DEMO=1 - any non-empty username/password works
echo.

set "PY="
if defined LOOK_PYTHON_OVERRIDE set "PY=%LOOK_PYTHON_OVERRIDE%"
if not defined PY set "PY=python"

"%PY%" -c "import sys; raise SystemExit(0 if (3,8)<=sys.version_info[:2]<=(3,10) else 1)" 2>nul
if errorlevel 1 (
  echo [ERROR] Win7 client needs Python 3.8 - 3.10 with PySide2.
  echo         Current Python is too new ^(e.g. 3.11+^) or too old.
  echo.
  echo   Option A - install Python 3.8.10, then:
  echo     set LOOK_PYTHON_OVERRIDE=C:\Python38\python.exe
  echo     start_demo.bat
  echo.
  echo   Option B - on Win10 dev PC, use repo root demo instead:
  echo     cd .. ^& start_demo.bat   ^(PySide6, Python 3.10+^)
  echo.
  "%PY%" --version 2>nul
  pause
  exit /b 1
)

"%PY%" -c "import PySide2" 2>nul
if errorlevel 1 (
  echo [INFO] PySide2 not found, installing from requirements.txt ...
  "%PY%" -m pip install -r "%~dp0requirements.txt"
  if errorlevel 1 (
    echo [ERROR] pip install failed. See LookSearch_Win7\README.md
    pause
    exit /b 1
  )
)

"%PY%" main.py
pause
