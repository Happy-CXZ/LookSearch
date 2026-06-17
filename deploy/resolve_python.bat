@echo off
REM 解析用于打包的 Python 3.10+，避免 PATH 中旧的 3.8 被选中。
REM 成功: 设置 LOOK_PYTHON 并 exit 0
setlocal EnableDelayedExpansion
set "LOOK_PYTHON="

if defined LOOK_PYTHON_OVERRIDE (
  set "LOOK_PYTHON=%LOOK_PYTHON_OVERRIDE%"
  goto :verify
)

REM 1) 用户已激活 Conda 时，优先当前 python（若版本够新）
python -c "import sys; raise SystemExit(0 if sys.version_info[:2]>=(3,10) else 1)" 2>nul
if not errorlevel 1 (
  for /f "delims=" %%i in ('python -c "import sys; print(sys.executable)"') do set "LOOK_PYTHON=%%i"
  goto :verify
)

REM 2) Windows py 启动器（推荐安装 python.org 时勾选）
where py >nul 2>&1
if not errorlevel 1 (
  REM 优先 3.11/3.10：3.13 打出的 Qt6 客户端在 Windows Server 2016 上易报 QtCore DLL 错
  for %%V in (311 310 312 313) do (
    py -%%V -c "import sys; raise SystemExit(0 if sys.version_info[:2]>=(3,10) else 1)" 2>nul
    if not errorlevel 1 (
      for /f "delims=" %%i in ('py -%%V -c "import sys; print(sys.executable)"') do set "LOOK_PYTHON=%%i"
      goto :verify
    )
  )
)

REM 3) 常见 Anaconda 路径（未激活 Conda 时双击 bat 会用到）
for %%P in (
  "D:\APP\Anaconda\python.exe"
  "%USERPROFILE%\anaconda3\python.exe"
  "%USERPROFILE%\miniconda3\python.exe"
  "C:\ProgramData\anaconda3\python.exe"
) do (
  if exist %%P (
    %%P -c "import sys; raise SystemExit(0 if sys.version_info[:2]>=(3,10) else 1)" 2>nul
    if not errorlevel 1 (
      set "LOOK_PYTHON=%%~P"
      goto :verify
    )
  )
)

echo.
echo [错误] 未找到 Python 3.10 或更高版本。
echo   当前 PATH 里的 python 可能是 3.8（D:\environment\Python），不能用于打包。
echo.
echo   请任选一种方式后重试:
echo   1^) 打开 Anaconda Prompt，conda activate 你的环境，再运行打包 bat
echo   2^) set LOOK_PYTHON_OVERRIDE=D:\APP\Anaconda\python.exe
echo   3^) 安装 Python 3.11+ 并使用 py -3.11
exit /b 1

:verify
for /f "tokens=*" %%v in ('"%LOOK_PYTHON%" --version 2^>^&1') do set "LOOK_PYVER=%%v"
echo 打包用 Python: %LOOK_PYVER%
echo 路径: %LOOK_PYTHON%
endlocal & set "LOOK_PYTHON=%LOOK_PYTHON%" & exit /b 0
