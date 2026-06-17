@echo off
REM Win7: run LookSearch_Win7 with LOOK_API_BASE
setlocal
cd /d "%~dp0"

set "LOOK_API_BASE=http://192.168.100.221:8000"
set "EXE_DIR=%~dp0LookSearch_Win7"
set "EXE=%EXE_DIR%\LookSearch.exe"

> "%~dp0api_base.txt" echo %LOOK_API_BASE%

if not exist "%EXE%" (
  echo [ERROR] Not found:
  echo   %EXE%
  echo.
  echo Copy client_dist\LookSearch_Win7 folder here.
  pause
  exit /b 1
)

start "LookSearch_Win7" /D "%EXE_DIR%" cmd /c "set LOOK_API_BASE=%LOOK_API_BASE%&& LookSearch.exe"
timeout /t 3 /nobreak >nul
endlocal
exit /b 0
