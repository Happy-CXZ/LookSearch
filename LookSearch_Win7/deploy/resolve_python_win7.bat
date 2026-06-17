@echo off
REM 解析用于 Win7 客户端打包的 Python 3.8～3.10（推荐 3.8.10，目标系统 Win7 SP1+）
REM 成功: 设置 LOOK_PYTHON 并 exit 0
setlocal EnableDelayedExpansion
set "LOOK_PYTHON="

if defined LOOK_PYTHON_OVERRIDE (
  set "LOOK_PYTHON=%LOOK_PYTHON_OVERRIDE%"
  goto :verify
)

REM 0) 项目内专用打包环境（setup_win7_pack_env.bat 创建）
set "WIN7_PACK_ENV=%~dp0win7_pack_env\Scripts\python.exe"
if exist "%WIN7_PACK_ENV%" (
  set "LOOK_PYTHON=%WIN7_PACK_ENV%"
  goto :verify
)

REM 1) 当前激活的 conda/venv（须 3.8～3.10，勿用 base 3.13）
python -c "import sys; raise SystemExit(0 if (3,8) <= sys.version_info[:2] <= (3,10) else 1)" 2>nul
if not errorlevel 1 (
  for /f "delims=" %%i in ('python -c "import sys; print(sys.executable)"') do set "LOOK_PYTHON=%%i"
  goto :verify
)

REM 1b) conda env lookpack_win7（未 activate 时）
if defined CONDA_EXE (
  for /f "delims=" %%i in ('conda run -n lookpack_win7 python -c "import sys; print(sys.executable)" 2^>nul') do set "LOOK_PYTHON=%%i"
  if exist "!LOOK_PYTHON!" goto :verify
)
for %%P in (
  "%USERPROFILE%\anaconda3\envs\lookpack_win7\python.exe"
  "%USERPROFILE%\miniconda3\envs\lookpack_win7\python.exe"
  "D:\APP\Anaconda\envs\lookpack_win7\python.exe"
) do (
  if exist %%P (
    set "LOOK_PYTHON=%%~P"
    goto :verify
  )
)

REM 2) Windows py 启动器：优先 3.8（Win7 兼容），其次 3.9/3.10
where py >nul 2>&1
if not errorlevel 1 (
  for %%V in (38 39 310) do (
    py -%%V -c "import sys; raise SystemExit(0 if (3,8) <= sys.version_info[:2] <= (3,10) else 1)" 2>nul
    if not errorlevel 1 (
      for /f "delims=" %%i in ('py -%%V -c "import sys; print(sys.executable)"') do set "LOOK_PYTHON=%%i"
      goto :verify
    )
  )
)

REM 3) 常见路径
for %%P in (
  "C:\Python38\python.exe"
  "C:\Python39\python.exe"
  "D:\Python38\python.exe"
  "D:\Python39\python.exe"
  "%USERPROFILE%\AppData\Local\Programs\Python\Python38\python.exe"
  "%USERPROFILE%\AppData\Local\Programs\Python\Python39\python.exe"
) do (
  if exist %%P (
    %%P -c "import sys; raise SystemExit(0 if (3,8) <= sys.version_info[:2] <= (3,10) else 1)" 2>nul
    if not errorlevel 1 (
      set "LOOK_PYTHON=%%~P"
      goto :verify
    )
  )
)

echo.
echo [错误] 未找到 Python 3.8～3.10（Win7 客户端打包用）。
echo   Win10 版客户端请用仓库根 deploy\prepare_offline_client.bat（Python 3.10+）。
echo.
echo   请任选一种方式后重试:
echo   1^) Conda: LookSearch_Win7\deploy\setup_win7_pack_conda.bat
echo   2^) 安装 Python 3.8.10 amd64 或 set LOOK_PYTHON_OVERRIDE=...
exit /b 1

:verify
for /f "tokens=*" %%v in ('"%LOOK_PYTHON%" --version 2^>^&1') do set "LOOK_PYVER=%%v"
echo 打包用 Python: %LOOK_PYVER%
echo 路径: %LOOK_PYTHON%
endlocal & set "LOOK_PYTHON=%LOOK_PYTHON%" & exit /b 0
