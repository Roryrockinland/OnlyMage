@echo off
setlocal EnableExtensions
title OnlyMage Installer - RORYROCKINLAND
cd /d "%~dp0\.."

set "MODEL_PROFILE=lite"
set "SKIP_MODELS=0"
:parse_args
if "%~1"=="" goto args_done
if /I "%~1"=="--standard" set "MODEL_PROFILE=standard"
if /I "%~1"=="--full" set "MODEL_PROFILE=full"
if /I "%~1"=="--lite" set "MODEL_PROFILE=lite"
if /I "%~1"=="--skip-models" set "SKIP_MODELS=1"
shift
goto parse_args
:args_done

echo ==================================================
echo   OnlyMage Auto-Installer (Ringan ^& Stabil Windows)
echo   By Rory Prayana (RORYROCKINLAND) - MIT License
echo   Profil model: %MODEL_PROFILE%
echo ==================================================
echo.

REM Add common uv locations to PATH in case uv was just installed
if exist "%USERPROFILE%\.local\bin" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
if exist "%USERPROFILE%\.cargo\bin" set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"
if exist "%LOCALAPPDATA%\uv\bin" set "PATH=%LOCALAPPDATA%\uv\bin;%PATH%"

REM 1. Find Python or uv (NO mandatory PowerShell script if Python already exists!)
set "USE_UV=0"
set "PY_CMD="
where uv >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    set "USE_UV=1"
    echo [1/6] uv terdeteksi.
) else (
    echo [1/6] uv tidak ditemukan, mengecek Python sistem...
)

if exist ".venv\Scripts\python.exe" (
    echo [2/6] Environment .venv sudah ada.
    goto install_deps
)

if "%USE_UV%"=="1" (
    echo [2/6] Menyiapkan environment Python 3.12 dengan uv...
    uv venv .venv --python 3.12
    if not exist ".venv\Scripts\python.exe" (
        echo [WARN] uv gagal membuat venv Python 3.12, mencoba Python sistem...
        set "USE_UV=0"
    )
)

if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        py -3.12 --version >nul 2>nul && set "PY_CMD=py -3.12"
        if not defined PY_CMD py -3.11 --version >nul 2>nul && set "PY_CMD=py -3.11"
        if not defined PY_CMD py -3.10 --version >nul 2>nul && set "PY_CMD=py -3.10"
        if not defined PY_CMD py -3 --version >nul 2>nul && set "PY_CMD=py -3"
    )
    if not defined PY_CMD (
        where python >nul 2>nul
        if %ERRORLEVEL% EQU 0 set "PY_CMD=python"
    )
    if not defined PY_CMD (
        echo [2/6] Python belum terpasang. Mencoba install uv otomatis...
        powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
        if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
        if exist "%USERPROFILE%\.cargo\bin\uv.exe" set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"
        where uv >nul 2>nul
        if %ERRORLEVEL% EQU 0 (
            set "USE_UV=1"
            uv venv .venv --python 3.12
        )
    ) else (
        echo [2/6] Membuat .venv menggunakan: %PY_CMD%
        %PY_CMD% -m venv .venv
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo [ERROR] Gagal menemukan/membuat Python!
    echo Silakan install Python 3.12 (centang "Add Python to PATH") dari:
    echo   https://www.python.org/downloads/
    echo Lalu jalankan ulang scripts\install.bat
    echo.
    pause
    exit /b 1
)

:install_deps
REM 3. Install Python dependencies (prefer prebuilt wheels so Windows never tries compiling C++)
echo [3/6] Menginstall dependensi ringan dari requirements.txt...
set "PIP_OK=0"
if "%USE_UV%"=="1" (
    uv pip install --python .venv\Scripts\python.exe -r requirements.txt
    if %ERRORLEVEL% EQU 0 set "PIP_OK=1"
)
if "%PIP_OK%"=="0" (
    echo [INFO] Menggunakan pip (--prefer-binary)...
    .venv\Scripts\python.exe -m ensurepip --upgrade >nul 2>nul
    .venv\Scripts\python.exe -m pip install --upgrade pip --quiet
    .venv\Scripts\python.exe -m pip install --prefer-binary -r requirements.txt
    if %ERRORLEVEL% NEQ 0 (
        echo.
        echo [ERROR] Gagal menginstall paket Python!
        echo Pastikan koneksi internet stabil dan ruang disk cukup, lalu coba lagi.
        echo.
        pause
        exit /b 1
    )
)

REM 4. Build Web UI frontend if frontend/dist is missing
echo [4/6] Mengecek tampilan Web UI (frontend\dist)...
if not exist "frontend\dist\index.html" (
    where npm >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        echo [INFO] Membangun Web UI React (sekali saja)...
        pushd frontend
        if exist "package-lock.json" (
            call npm ci --no-audit --no-fund
        ) else (
            call npm install --no-audit --no-fund
        )
        if %ERRORLEVEL% EQU 0 (
            call npm run build
        ) else (
            echo [WARN] npm ci gagal, mencoba npm install...
            call npm install --no-audit --no-fund && call npm run build
        )
        popd
    ) else (
        echo [WARN] Node.js / npm belum terpasang!
        echo        Web UI membutuhkan build frontend\dist.
        echo        Install Node.js LTS dari https://nodejs.org/ lalu jalankan ulang install.bat
    )
) else (
    echo [OK] frontend\dist sudah siap.
)

REM 5. Download lightweight model (default: u2netp ~4.6 MB) — skip Real-ESRGAN by default to keep it light!
echo [5/6] Menyiapkan model AI profil '%MODEL_PROFILE%'...
if "%SKIP_MODELS%"=="1" (
    echo [INFO] Dilewati (--skip-models). Model bisa diunduh nanti dari tab "Model & Tools".
) else (
    .venv\Scripts\python.exe scripts\download_models.py --profile %MODEL_PROFILE%
    if %ERRORLEVEL% NEQ 0 (
        echo [WARN] Model belum berhasil diunduh. Anda tetap bisa mengunduhnya nanti di tab "Model & Tools".
    )
    if /I "%MODEL_PROFILE%"=="full" (
        .venv\Scripts\python.exe scripts\fetch_binaries.py --optional
    ) else (
        echo [INFO] Real-ESRGAN Vulkan dilewati agar ringan (Make HD pakai Lanczos4+Unsharp).
        echo        Jika PC punya GPU kuat, jalankan: .venv\Scripts\python.exe scripts\fetch_binaries.py --optional
    )
)

REM 6. Run OnlyMage Doctor
echo [6/6] Menjalankan OnlyMage Doctor...
set "OMP_NUM_THREADS=2"
set "OPENBLAS_NUM_THREADS=2"
set "MKL_NUM_THREADS=2"
pushd backend
..\.venv\Scripts\python.exe -m app.cli doctor
popd

echo.
echo ==================================================
echo   Instalasi selesai!
echo   Jalankan scripts\start.bat untuk membuka OnlyMage
echo   di http://127.0.0.1:8000
echo   (Tips kualitas lebih tajam: scripts\install.bat --standard)
echo ==================================================
pause
