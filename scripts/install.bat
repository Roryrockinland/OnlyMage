@echo off
setlocal EnableExtensions
title OnlyMage Installer - RORYROCKINLAND
cd /d "%~dp0\.."

echo ==================================================
echo   OnlyMage Auto-Installer (MIT License)
echo   By Rory Prayana (RORYROCKINLAND)
echo   Instagram: @roryrockinland
echo ==================================================
echo.

REM 1. Check Git (optional, helpful for cloning/updating from GitHub)
where git >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [1/6] Git tidak ditemukan (opsional). Jika ingin auto-update via Git:
    echo       https://git-scm.com/download/win
) else (
    for /f "tokens=*" %%v in ('git --version') do echo [1/6] %%v terdeteksi.
)

REM 2. Check / Install uv package manager
where uv >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [2/6] Menginstall uv package manager...
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
) else (
    echo [2/6] uv sudah terpasang.
)

REM 3. Create isolated Python 3.12 virtualenv
echo [3/6] Menyiapkan environment Python 3.12 (.venv)...
if not exist ".venv\Scripts\python.exe" (
    uv venv .venv --python 3.12
)

REM 4. Install all Python dependencies from requirements.txt (including pymatting & onnxruntime)
echo [4/6] Menginstall seluruh penunjang dari requirements.txt...
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo [WARN] Gagal dengan uv, mencoba fallback pip...
    .venv\Scripts\python.exe -m ensurepip --upgrade >nul 2>nul
    .venv\Scripts\python.exe -m pip install -r requirements.txt
)

REM 5. Fetch optional portable Real-ESRGAN Vulkan & lite MIT model
echo [5/6] Mengunduh binary portabel opsional ^& model profil Lite...
.venv\Scripts\python.exe scripts\fetch_binaries.py --optional
.venv\Scripts\python.exe scripts\download_models.py --profile lite

REM 6. Run OnlyMage Doctor
echo [6/6] Menjalankan OnlyMage Doctor...
pushd backend
..\.venv\Scripts\python.exe -m app.cli doctor
popd

echo.
echo ==================================================
echo   Instalasi selesai! Jalankan scripts\start.bat
echo   untuk membuka OnlyMage di http://127.0.0.1:8000
echo ==================================================
pause
