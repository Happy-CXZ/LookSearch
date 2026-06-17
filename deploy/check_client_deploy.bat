@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "CLIENT=%~dp0LookSearch"
echo === LookSearch client deploy check ===
echo Client dir: %CLIENT%
echo.

if not exist "%CLIENT%\LookSearch.exe" (
  echo [MISS] LookSearch\LookSearch.exe
  echo 请复制 offline_bundle\client_dist\LookSearch 整个文件夹到 deploy\LookSearch
  goto :fail
)
echo [OK] LookSearch.exe

if not exist "%CLIENT%\_internal\PySide6\Qt6Core.dll" (
  echo [MISS] _internal\PySide6\Qt6Core.dll
  echo 常见原因: 只复制了 exe，未复制 _internal 子目录。
  goto :fail
)
echo [OK] PySide6\Qt6Core.dll

if not exist "%CLIENT%\_internal\PySide6\plugins\platforms\qwindows.dll" (
  echo [MISS] PySide6\plugins\platforms\qwindows.dll
  echo 客户端包不完整，请在开发机重跑 prepare_offline_client.bat 后整包覆盖。
  goto :fail
)
echo [OK] qwindows.dll platform plugin

for /f %%c in ('dir /s /b "%CLIENT%\*.*" 2^>nul ^| find /c /v ""') do set FILECOUNT=%%c
echo File count under LookSearch: %FILECOUNT%
if %FILECOUNT% LSS 200 (
  echo [WARN] 文件数偏少（正常约 300+），可能拷贝不完整。
)

ver | find "10.0.14393" >nul
if not errorlevel 1 (
  echo.
  echo [WARN] 当前系统为 Windows Server 2016 ^(10.0.14393^)。
  echo        PySide6/Qt6 客户端在此系统上可能无法启动（QtCore DLL 报错）。
  echo        建议在 Win10 办公电脑上运行客户端；221 上只跑 API 即可。
  echo        若必须在 221 测客户端，请升级到 Server 2019+ 或安装 VC++ 2015-2022 x64 后再试。
)

echo.
echo Check passed.
pause
exit /b 0

:fail
echo.
echo Check FAILED.
pause
exit /b 1
