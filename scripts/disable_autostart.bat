@echo off
setlocal EnableExtensions
title Nonaktifkan Auto-Startup OnlyMage
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Menghapus entri registry auto-startup langsung...
    reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v OnlyMage /f >nul 2>nul
    echo [OK] Auto-startup OnlyMage dinonaktifkan.
    pause
    exit /b 0
)

pushd backend
..\.venv\Scripts\python.exe -m app.cli autostart --disable
popd

echo.
echo [OK] Auto-startup OnlyMage telah dinonaktifkan.
echo.
pause
