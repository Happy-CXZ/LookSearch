@echo off
REM Debug: run in this console, show API URL and any Python/Qt errors
setlocal
cd /d "%~dp0"
set "LOOK_API_BASE=http://192.168.100.221:8000"
set "EXE=%~dp0LookSearch\LookSearch.exe"

echo LOOK_API_BASE=%LOOK_API_BASE%
echo EXE=%EXE%
echo.

if not exist "%EXE%" (
  echo [ERROR] LookSearch.exe not found.
  pause
  exit /b 1
)

cd /d "%~dp0LookSearch"
echo Starting...
"%EXE%"
echo.
echo Exit code: %ERRORLEVEL%
pause
endlocal
