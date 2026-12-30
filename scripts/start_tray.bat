@echo off
setlocal EnableExtensions
title OnlyMage Tray Launcher
cd /d "%~dp0\.."

set "PORT=8000"
if not "%~1"=="" set "PORT=%~1"

if exist ".venv\Scripts\pythonw.exe" (
    start "" wscript.exe //B //NoLogo "%~dp0start_tray.vbs" --port %PORT% --open-browser
    exit /b 0
)
if exist "python\pythonw.exe" (
    start "" wscript.exe //B //NoLogo "%~dp0start_tray.vbs" --port %PORT% --open-browser
    exit /b 0
)

call scripts\start.bat %PORT%
exit /b %ERRORLEVEL%
