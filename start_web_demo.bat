@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist "web\dist\index.html" (
  echo [ERROR] web\dist\ not found. Build first:
  echo   cd web
  echo   npm install
  echo   npm run build
  echo.
  pause
  exit /b 1
)

where python >nul 2>&1
if errorlevel 1 (
  echo [ERROR] python not found.
  pause
  exit /b 1
)

echo Look Search Web Demo - no MySQL needed
echo Open: http://127.0.0.1:8000/?demo=1
echo Login with any non-empty username and password.
echo.

start "LookSearch-API-Web" cmd /k "cd /d "%~dp0backend" && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
pause
