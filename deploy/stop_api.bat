@echo off
chcp 65001 >nul
REM 停止后台运行的 LookSearchAPI.exe
tasklist /FI "IMAGENAME eq LookSearchAPI.exe" 2>nul | find /I "LookSearchAPI.exe" >nul
if errorlevel 1 (
  echo API 未在运行。
) else (
  taskkill /IM LookSearchAPI.exe /F >nul
  echo 已停止 LookSearchAPI.exe
)
pause
