# Build OnlyMage Windows Portable Bundle (Embeddable Python 3.12 + prebuilt wheels + frontend/dist)
# Output:
#   dist\OnlyMage\                        (staged folder for Inno Setup installer.iss)
#   dist\OnlyMage-Portable-win64.zip      (2x-click portable archive)

param(
    [string]$PythonVersion = "3.12.8",
    [string]$Version = "1.2.0",
    [ValidateSet("Lite", "Pro")]
    [string]$Variant = "Lite",
    [switch]$SkipModel,
    [switch]$AddProOnly
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$DistRoot = Join-Path $Root "dist"
$Stage = Join-Path $DistRoot "OnlyMage"
$PyDir = Join-Path $Stage "python"
$ZipOut = Join-Path $DistRoot "OnlyMage-Portable-$Version-$Variant-win64.zip"

if (-not $AddProOnly) {
    Write-Host "==> [1/6] Cleaning staging folder..." -ForegroundColor Green
    if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
    if (Test-Path $ZipOut) { Remove-Item -Force $ZipOut }
    New-Item -ItemType Directory -Force -Path $Stage, $PyDir | Out-Null

    Write-Host "==> [2/6] Building React frontend (frontend/dist)..." -ForegroundColor Green
    Push-Location (Join-Path $Root "frontend")
    if (Test-Path "package-lock.json") {
        npm ci --no-audit --no-fund
    } else {
        npm install --no-audit --no-fund
    }
    if ($LASTEXITCODE -ne 0) { throw "npm install failed with exit code $LASTEXITCODE" }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm run build failed with exit code $LASTEXITCODE" }
    Pop-Location

    Write-Host "==> [3/6] Downloading Python $PythonVersion Embeddable (win-amd64)..." -ForegroundColor Green
    $PyZipUrl = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-embed-amd64.zip"
    $PyZip = Join-Path $DistRoot "python-embed.zip"
    Invoke-WebRequest -Uri $PyZipUrl -OutFile $PyZip -UseBasicParsing
    Expand-Archive -Path $PyZip -DestinationPath $PyDir -Force
    Remove-Item -Force $PyZip

    # Enable site-packages and add ..\backend to python312._pth (must be ONE entry per line!)
    $PthFile = Get-ChildItem -Path $PyDir -Filter "python*._pth" | Select-Object -First 1
    if (-not $PthFile) { throw "Cannot find python*._pth in $PyDir" }
    $ZipEntry = "$($PthFile.BaseName).zip"
    [string[]]$PthLines = @(
        $ZipEntry
        "."
        "..\backend"
        "Lib\site-packages"
        "import site"
    )
    [System.IO.File]::WriteAllLines($PthFile.FullName, $PthLines, [System.Text.Encoding]::ASCII)
    Write-Host "Wrote $($PthFile.Name):" -ForegroundColor DarkGray
    Get-Content $PthFile.FullName

    Write-Host "==> [4/6] Installing pip & prebuilt wheels from requirements.txt..." -ForegroundColor Green
    $GetPip = Join-Path $DistRoot "get-pip.py"
    Invoke-WebRequest -Uri "https://bootstrap.pypa.io/get-pip.py" -OutFile $GetPip -UseBasicParsing
    & (Join-Path $PyDir "python.exe") $GetPip --no-warn-script-location
    if ($LASTEXITCODE -ne 0) { throw "get-pip.py failed with exit code $LASTEXITCODE" }
    Remove-Item -Force $GetPip

    # Embeddable Python's ._pth forces isolated=1 (ignoring PYTHONPATH), so pip build-isolation overlays fail.
    # Install build helpers directly and pass --no-build-isolation so sdist packages (scour, pytoshop) install cleanly.
    & (Join-Path $PyDir "python.exe") -m pip install --no-cache-dir --prefer-binary --no-warn-script-location setuptools wheel
    if ($LASTEXITCODE -ne 0) { throw "pip install setuptools/wheel failed with exit code $LASTEXITCODE" }

    & (Join-Path $PyDir "python.exe") -m pip install --no-cache-dir --prefer-binary --no-build-isolation --no-warn-script-location -r (Join-Path $Root "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "pip install failed with exit code $LASTEXITCODE" }

    Write-Host "==> [5/6] Copying application files..." -ForegroundColor Green
    Copy-Item (Join-Path $Root "BRANDING.json"), (Join-Path $Root "LICENSE"), (Join-Path $Root "README.md"), (Join-Path $Root "README.en.md"), (Join-Path $Root "requirements.txt") -Destination $Stage
    Copy-Item -Recurse (Join-Path $Root "backend") -Destination (Join-Path $Stage "backend")
    Copy-Item -Recurse (Join-Path $Root "scripts") -Destination (Join-Path $Stage "scripts")
    Copy-Item -Recurse (Join-Path $Root "assets") -Destination (Join-Path $Stage "assets")
    New-Item -ItemType Directory -Force -Path (Join-Path $Stage "frontend") | Out-Null
    Copy-Item -Recurse (Join-Path $Root "frontend\dist") -Destination (Join-Path $Stage "frontend\dist")
    New-Item -ItemType Directory -Force -Path (Join-Path $Stage "models"), (Join-Path $Stage "models\custom"), (Join-Path $Stage "bin"), (Join-Path $Stage "workspace") | Out-Null

    # Remove dev caches/tests from bundle
    Get-ChildItem -Path $Stage -Recurse -Include "__pycache__",".pytest_cache" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path (Join-Path $Stage "backend\tests")) {
        Remove-Item -Recurse -Force (Join-Path $Stage "backend\tests")
    }

    if (-not $SkipModel) {
        Write-Host "==> [5b/6] Downloading Lite models (u2netp + silueta)..." -ForegroundColor Green
        & (Join-Path $PyDir "python.exe") (Join-Path $Stage "scripts\download_models.py") --profile lite
        if ($LASTEXITCODE -ne 0) { throw "download_models.py (lite) failed with exit code $LASTEXITCODE" }
    }
}

if (($Variant -eq "Pro") -and (-not $SkipModel)) {
    Write-Host "==> [5c/6] Downloading Pro 1024px model (isnet-general-use)..." -ForegroundColor Green
    & (Join-Path $PyDir "python.exe") (Join-Path $Stage "scripts\download_models.py") --model isnet-general-use
    if ($LASTEXITCODE -ne 0) { throw "download_models.py (isnet-general-use) failed with exit code $LASTEXITCODE" }
}

if (Test-Path $ZipOut) { Remove-Item -Force $ZipOut }
Write-Host "==> [6/6] Creating portable archive $ZipOut ..." -ForegroundColor Green
Compress-Archive -Path (Join-Path $Stage "*") -DestinationPath $ZipOut -CompressionLevel Optimal
Write-Host "DONE! Portable bundle ready: $ZipOut" -ForegroundColor Cyan
