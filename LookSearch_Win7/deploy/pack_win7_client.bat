@echo off
REM Pack Win7 client using win7_pack_env (run setup_win7_pack_env.bat first)
setlocal
set "PACK_PY=%~dp0win7_pack_env\Scripts\python.exe"
if not exist "%PACK_PY%" (
  echo [ERROR] win7_pack_env not found.
  echo Run: LookSearch_Win7\deploy\setup_win7_pack_env.bat
  pause
  exit /b 1
)
set LOOK_PYTHON_OVERRIDE=%PACK_PY%
call "%~dp0prepare_offline_client.bat"
endlocal
