@echo off
chcp 65001 >nul 2>nul
setlocal EnableExtensions
title OnlyMage Studio - RORYROCKINLAND
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] OnlyMage belum terpasang. Menjalankan INSTALL_WINDOWS.bat...
    call "%~dp0INSTALL_WINDOWS.bat"
    exit /b %ERRORLEVEL%
)

call "%~dp0scripts\start.bat" %*
