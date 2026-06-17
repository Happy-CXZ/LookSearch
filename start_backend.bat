@echo off
chcp 65001 >nul
REM ============================================================
REM 使用 Conda 时：必须用「已激活了该环境」的终端来运行本脚本，
REM 否则下面的 python 可能是系统自带的，里面没有装 uvicorn。
REM   1) 打开 Anaconda Prompt
REM   2) conda activate 你的环境名
REM   3) cd 到本 bat 所在目录，再双击本文件；或先 cd 再运行本 bat
REM 依赖要装在「运行 python 的同一个环境」里：
REM   pip install -r backend\requirements.txt   （API 服务）
REM   pip install -r requirements.txt          （桌面客户端，含 PySide6）
REM ============================================================
cd /d "%~dp0backend"
echo.
echo 启动 API: http://127.0.0.1:8000   文档: http://127.0.0.1:8000/docs
echo 请先 conda activate 你的环境，并 pip install -r backend\requirements.txt
echo.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
  echo.
  echo 若提示 No module named uvicorn：请在【当前】conda 环境里执行:
  echo   pip install -r "%~dp0backend\requirements.txt"
  pause
)
