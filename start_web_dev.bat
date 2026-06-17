@echo off
setlocal EnableExtensions
cd /d "%~dp0"

rem Ensure Node.js is on PATH when launched by double-click
if exist "%ProgramFiles%\nodejs\node.exe" (
  set "PATH=%ProgramFiles%\nodejs;%PATH%"
)
if exist "%LocalAppData%\Programs\node\node.exe" (
  set "PATH=%LocalAppData%\Programs\node;%PATH%"
)

echo ========================================
echo  Look Search Web - dev
echo ========================================
echo  API:  http://127.0.0.1:8000
echo  Web:  http://localhost:5173  or  http://127.0.0.1:5173
echo  Demo: http://127.0.0.1:5173/?demo=1
echo ========================================
echo.

where node >nul 2>&1
if errorlevel 1 (
  echo [ERROR] node not found. Please install Node.js LTS from https://nodejs.org/
  echo         Choose: Windows Installer (.msi^), NOT Docker.
  echo         After install, CLOSE and REOPEN this window, then run again.
  echo.
  pause
  exit /b 1
)

where npm >nul 2>&1
if errorlevel 1 (
  echo [ERROR] npm not found. Reinstall Node.js or restart computer after install.
  echo.
  pause
  exit /b 1
)

where python >nul 2>&1
if errorlevel 1 (
  echo [ERROR] python not found. Please install Python 3.10+ or activate conda.
  echo.
  pause
  exit /b 1
)

if not exist "web\node_modules\" (
  echo First run: npm install ...
  pushd web
  call npm install
  if errorlevel 1 (
    echo.
    echo [ERROR] npm install failed.
    popd
    pause
    exit /b 1
  )
  popd
  echo.
)

echo Starting backend in new window ...
echo Note: Demo ?demo=1 works without backend. Backend needs conda Python 3.10+
start "LookSearch-API" cmd /k "cd /d "%~dp0backend" && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 2 /nobreak >nul

echo Starting frontend in new window ...
start "LookSearch-Web" cmd /k "cd /d "%~dp0web" && npm run dev"

echo.
echo Done. Open Chrome: http://127.0.0.1:5173/?demo=1
echo Demo mode does NOT need backend. Ignore API window errors if using ?demo=1
echo For real API: open Anaconda Prompt, conda activate, then run start_backend.bat
echo Close the two new windows to stop services.
echo.
pause
