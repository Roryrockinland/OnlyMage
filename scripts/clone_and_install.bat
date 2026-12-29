@echo off
title OnlyMage One-Click Git Clone + Install
echo ==================================================
echo   OnlyMage Git Setup & Auto-Installer
echo   By Rory Prayana (RORYROCKINLAND) - MIT License
echo ==================================================

where git >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Git belum terpasang. Install dulu dari:
    echo         https://git-scm.com/download/win
    echo         atau jalankan: winget install Git.Git
    pause
    exit /b 1
)

set "REPO_URL=https://github.com/roryrockinland/OnlyMage.git"
set "TARGET_DIR=OnlyMage"

if exist "%TARGET_DIR%\.git" (
    echo [INFO] Repo sudah ada, melakukan git pull...
    pushd "%TARGET_DIR%"
    git pull
    popd
) else (
    echo [INFO] Melakukan git clone %REPO_URL% ...
    git clone "%REPO_URL%" "%TARGET_DIR%"
    if %ERRORLEVEL% NEQ 0 (
        echo [ERROR] Gagal clone repository. Pastikan URL repo sudah publik/benar.
        pause
        exit /b 1
    )
)

cd /d "%TARGET_DIR%"
call scripts\install.bat
call scripts\start.bat
