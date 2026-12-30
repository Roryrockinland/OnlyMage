@echo off
setlocal EnableExtensions
title OnlyMage Studio Server - RORYROCKINLAND
cd /d "%~dp0\.."

set "PORT=8000"
if not "%~1"=="" set "PORT=%~1"

if not exist ".venv\Scripts\python.exe" (
    echo Environment belum ada, menjalankan auto-installer terlebih dahulu...
    call scripts\install.bat
    if not exist ".venv\Scripts\python.exe" (
        echo [ERROR] Instalasi belum selesai. Tidak bisa menjalankan server.
        pause
        exit /b 1
    )
)

REM Build frontend automatically if missing and npm is available
if not exist "frontend\dist\index.html" (
    where npm >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        echo [INFO] frontend\dist belum ada, membangun Web UI...
        pushd frontend
        call npm install --no-audit --no-fund && call npm run build
        popd
    ) else (
        echo [WARN] frontend\dist belum dibangun & Node.js belum terpasang!
        echo        Halaman utama mungkin hanya tampil JSON API. Install Node.js LTS dari https://nodejs.org/
    )
)

REM Windows anti-freeze guards: keep CPU/RAM usage gentle so Explorer & Task Manager stay snappy
set "OMP_NUM_THREADS=2"
set "OPENBLAS_NUM_THREADS=2"
set "MKL_NUM_THREADS=2"
set "NUMEXPR_NUM_THREADS=2"
set "OMP_WAIT_POLICY=PASSIVE"
if not defined ONLYMAGE_THREADS set "ONLYMAGE_THREADS=2"

cd backend
echo.
echo ==================================================
echo   OnlyMage berjalan di http://127.0.0.1:%PORT%
echo   Mode aman Windows aktif (prioritas rendah, anti-hang)
echo   Tutup jendela ini untuk menghentikan server.
echo ==================================================
echo.
..\.venv\Scripts\python.exe -m app.cli serve --host 127.0.0.1 --port %PORT% --open-browser
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Server berhenti dengan error (port %PORT% mungkin sedang dipakai).
    echo Coba jalankan dengan port lain: scripts\start.bat 8001
    echo.
    pause
)
