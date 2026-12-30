@echo off
chcp 65001 >nul 2>nul
setlocal EnableExtensions
title OnlyMage Universal Windows Installer - RORYROCKINLAND
cd /d "%~dp0"

echo ==============================================================
echo   OnlyMage v1.2 Pro - Universal Windows Installer (Win 10/11)
echo   By Rory Prayana (RORYROCKINLAND) - MIT License
echo   100%% Lokal ^| Anti-Hang PC Kentang ^| Tanpa Hak Admin
echo ==============================================================
echo.

REM If arguments were passed (e.g. --standard, --lite, --full, --rebuild-ui), run non-interactively
if not "%~1"=="" (
    call "%~dp0scripts\install.bat" %*
    goto after_install
)

echo Pilih profil model AI yang ingin dipasang:
echo   [1] Ringan / Hemat Kuota  (PC RAM 4-8 GB, u2netp ~4.6 MB)
echo   [2] Tajam Pro 1024px      (Direkomendasikan: IS-Net 1024px, rambut ^& logo super bersih)
echo   [3] Lengkap (Full)        (IS-Net + BiRefNet + Real-ESRGAN GPU)
echo.
set "CHOICE=2"
set /p "CHOICE=Masukkan pilihan [1/2/3] lalu tekan Enter (Default: 2): "

if "%CHOICE%"=="1" (
    call "%~dp0scripts\install.bat" --lite --rebuild-ui --no-pause
) else if "%CHOICE%"=="3" (
    call "%~dp0scripts\install.bat" --full --rebuild-ui --no-pause
) else (
    call "%~dp0scripts\install.bat" --standard --rebuild-ui --no-pause
)

:after_install
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Instalasi belum selesai sempurna. Periksa pesan di atas.
    pause
    exit /b 1
)

REM Create convenient Desktop shortcut (non-admin, works on all Windows 10/11)
echo.
echo [+] Membuat shortcut "OnlyMage Studio" di Desktop...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $desk = [Environment]::GetFolderPath('Desktop'); $sc = $ws.CreateShortcut((Join-Path $desk 'OnlyMage Studio.lnk')); $sc.TargetPath = '%~dp0START_ONLYMAGE.bat'; $sc.WorkingDirectory = '%~dp0'; $sc.Description = 'OnlyMage Studio - Local AI Cutout & Vectorizer'; if (Test-Path '%~dp0frontend\public\favicon.ico') { $sc.IconLocation = '%~dp0frontend\public\favicon.ico' }; $sc.Save()" >nul 2>nul

echo.
echo ==============================================================
echo   INSTALASI BERHASIL!
echo   - Shortcut "OnlyMage Studio" sudah dibuat di Desktop Anda.
echo   - Atau klik 2x file START_ONLYMAGE.bat di folder ini.
echo ==============================================================
echo.
set "LAUNCH=Y"
set /p "LAUNCH=Jalankan OnlyMage sekarang? [Y/n] (Default: Y): "
if /I not "%LAUNCH%"=="N" (
    call "%~dp0START_ONLYMAGE.bat"
)
