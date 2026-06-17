@echo off
chcp 65001 >nul
REM 静态演示：无需 MySQL、无需启动后端，仅依赖 PySide6 + requests（requests 在演示中可不触发网络，但 main 未改 import）
cd /d "%~dp0"
call D:\APP\Anaconda\Scripts\activate.bat PyQt6
set LOOK_DEMO=1
echo 演示模式 ON ^(LOOK_DEMO=1^) — 任意非空用户名/密码可登录
echo Demo hint: pip install -r requirements.txt if PySide6 is missing
echo.
python main.py
pause
