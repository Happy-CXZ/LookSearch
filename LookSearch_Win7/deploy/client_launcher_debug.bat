@echo off
REM Win7 debug: run in this console, show API URL and any Python/Qt errors
setlocal
cd /d "%~dp0"
set "LOOK_API_BASE=http://192.168.100.221:8000"
set "EXE=%~dp0LookSearch_Win7\LookSearch.exe"

echo LOOK_API_BASE=%LOOK_API_BASE%
echo EXE=%EXE%
echo.

if not exist "%EXE%" (
  echo [ERROR] LookSearch.exe not found.
  echo Copy deploy\offline_bundle\client_dist\LookSearch_Win7\ here.
  pause
  exit /b 1
)

> "%~dp0api_base.txt" echo %LOOK_API_BASE%
cd /d "%~dp0LookSearch_Win7"
echo Starting...
set LOOK_API_BASE=%LOOK_API_BASE%
"%EXE%"
echo.
echo Exit code: %ERRORLEVEL%
pause
endlocal
