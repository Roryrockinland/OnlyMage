@echo off
title OnlyMage Studio Server - RORYROCKINLAND
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
    echo Environment belum ada, menjalankan auto-installer terlebih dahulu...
    call scripts\install.bat
)

cd backend
echo Membuka OnlyMage di http://127.0.0.1:8000 ...
..\.venv\Scripts\python.exe -m app.cli serve --host 127.0.0.1 --port 8000 --open-browser
