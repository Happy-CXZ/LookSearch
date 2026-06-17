@echo off
chcp 65001 >nul
cd /d "%~dp0.."
set ROOT=%CD%
echo === LookSearch 221 deploy check ===
echo ROOT: %ROOT%
echo.

if exist "%ROOT%\backend\.env" (echo [OK] backend\.env) else (echo [MISS] backend\.env)
if exist "%ROOT%\deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe" (
  echo [OK] LookSearchAPI.exe
) else (
  echo [MISS] LookSearchAPI.exe
  echo       %ROOT%\deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe
)
if exist "%ROOT%\deploy\LookSearch\LookSearch.exe" (echo [OK] deploy\LookSearch\LookSearch.exe) else (echo [MISS] deploy\LookSearch\LookSearch.exe ^(for client test^))
if exist "%ROOT%\deploy\client_launcher_221_test.bat" (echo [OK] client_launcher_221_test.bat) else (echo [MISS] client_launcher_221_test.bat)
echo.

tasklist /FI "IMAGENAME eq LookSearchAPI.exe" 2>nul | find /I "LookSearchAPI.exe" >nul
if errorlevel 1 (echo API process: not running) else (echo API process: RUNNING)

echo.
echo Test health (needs API running):
curl -s http://127.0.0.1:8000/health 2>nul
if errorlevel 1 echo curl failed or API not up
echo.
pause
