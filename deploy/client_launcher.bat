@echo off
REM Run LookSearch client with LOOK_API_BASE (same folder as LookSearch\)
REM Edit LOOK_API_BASE if 221 IP is not 192.168.100.221
setlocal
cd /d "%~dp0"

set "LOOK_API_BASE=http://192.168.100.221:8000"
set "EXE_DIR=%~dp0LookSearch"
set "EXE=%EXE_DIR%\LookSearch.exe"

REM Keep api_base.txt in sync so double-click LookSearch.exe also works
> "%~dp0api_base.txt" echo %LOOK_API_BASE%

if not exist "%EXE%" (
  echo [ERROR] Not found:
  echo   %EXE%
  echo.
  echo Copy the whole folder from:
  echo   deploy\offline_bundle\client_dist\LookSearch
  echo to this directory and name it LookSearch
  echo.
  pause
  exit /b 1
)

REM Use cmd /c so LOOK_API_BASE reaches the exe (start alone may drop env on some PCs)
start "LookSearch" /D "%EXE_DIR%" cmd /c "set LOOK_API_BASE=%LOOK_API_BASE%&& LookSearch.exe"

REM If nothing opened, window stays 3s so you can read errors from a crashed exe
timeout /t 3 /nobreak >nul
endlocal
exit /b 0
