@echo off
chcp 65001 >nul
REM 一键：221 服务端包 + 办公电脑客户端包（均需有网打包机）
call "%~dp0prepare_offline_server.bat"
if errorlevel 1 exit /b 1
call "%~dp0prepare_offline_client.bat"
