@echo off
chcp 65001 >nul
REM Start API with console (for debugging on 221)
REM Daily use: deploy\start_production_offline.vbs
cd /d "%~dp0.."
set ROOT=%CD%
set EXE=%ROOT%\deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe
set PY=%ROOT%\backend\venv\Scripts\python.exe
set LOG=%ROOT%\backend\logs\api.log

echo ROOT=%ROOT%
echo EXE=%EXE%
echo.

if not exist "%ROOT%\backend\.env" (
  echo [ERROR] Missing backend\.env
  echo Copy deploy\env.production.example to backend\.env and edit it.
  pause
  exit /b 1
)

if not exist "%EXE%" (
  echo [ERROR] LookSearchAPI.exe not found.
  echo Expected: %EXE%
  echo Copy deploy\offline_bundle\api_dist\LookSearchAPI\ from dev machine.
  if exist "%PY%" (
    echo.
    echo Fallback: backend\venv found, starting uvicorn...
    cd /d "%ROOT%\backend"
    "%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
    pause
    exit /b 0
  )
  pause
  exit /b 1
)

cd /d "%ROOT%\backend"
echo Starting LookSearchAPI.exe on 0.0.0.0:8000 ...
echo Working dir: %CD%
echo Log file: %LOG%
echo.
"%EXE%"
echo.
echo API process exited. Exit code: %ERRORLEVEL%
echo If failed immediately, check backend\logs\api.log or run from cmd to see errors.
pause
