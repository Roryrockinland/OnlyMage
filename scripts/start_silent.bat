@echo off
setlocal EnableExtensions
title OnlyMage Silent Launcher
cd /d "%~dp0\.."

set "PORT=8000"
if not "%~1"=="" set "PORT=%~1"

if not exist ".venv\Scripts\pythonw.exe" (
    call scripts\start.bat %PORT%
    exit /b %ERRORLEVEL%
)

start "" wscript.exe //B //NoLogo "%~dp0start_silent.vbs" --port %PORT% --open-browser
exit /b 0
