@echo off
setlocal EnableExtensions
title Aktifkan Auto-Startup OnlyMage
cd /d "%~dp0\.."

set "OPEN_FLAG=--open-browser"
if /I "%~1"=="--no-browser" set "OPEN_FLAG=--no-browser"

if not exist ".venv\Scripts\python.exe" (
    echo [WARN] Environment .venv belum ada. Menjalankan install.bat terlebih dahulu...
    call scripts\install.bat
    if not exist ".venv\Scripts\python.exe" (
        echo [ERROR] Instalasi belum selesai. Auto-startup tidak diaktifkan.
        pause
        exit /b 1
    )
)

pushd backend
..\.venv\Scripts\python.exe -m app.cli autostart --enable %OPEN_FLAG%
set "RC=%ERRORLEVEL%"
popd

echo.
if %RC% EQU 0 (
    echo [OK] Auto-startup OnlyMage AKTIF!
    echo      Saat Windows login: System Tray + Server lokal + Browser langsung terbuka
    echo      dalam mode IDLE hemat memori (tanpa jendela CMD hitam, prioritas rendah anti-hang).
    echo      Klik kanan ikon OnlyMage di System Tray untuk: Server ON/OFF, Auto-Startup ON/OFF,
    echo      Kosongkan RAM, Buka Folder Hasil, dan Quit.
) else (
    echo [ERROR] Gagal mengaktifkan auto-startup.
)
echo.
pause
