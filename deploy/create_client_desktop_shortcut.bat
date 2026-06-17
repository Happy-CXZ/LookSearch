@echo off
chcp 65001 >nul
REM 在办公电脑拷好 LookSearch 文件夹后，双击本脚本一次，会在桌面创建「医智互通数据查询」图标
cd /d "%~dp0"
if not exist "%~dp0LookSearch\LookSearch.exe" (
  echo 未找到 LookSearch\LookSearch.exe
  echo 请先复制 client_dist\LookSearch 整个文件夹到本目录。
  pause
  exit /b 1
)
cscript //nologo "%~dp0create_client_desktop_shortcut.vbs"
pause
