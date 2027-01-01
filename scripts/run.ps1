# Starts everything and opens the app: .\scripts\run.ps1
# Ctrl+C stops the app. MySQL keeps running until: .\scripts\db.ps1 stop
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

$uv = (Get-Command uv -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $uv) {
    $uv = (Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter uv.exe -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
}
if (-not $uv) { throw 'uv was not found. Install it first (see README.md).' }

if (-not (Test-Path 'mysql-data')) { & "$PSScriptRoot\db.ps1" setup }
else {
    $port = [int]((Get-Content .env | Where-Object { $_ -match '^DB_PORT=' }) -replace '^DB_PORT=', '')
    if (-not (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)) {
        & "$PSScriptRoot\db.ps1" start
    }
}

if (-not (Test-Path 'frontend\dist\index.html')) {
    Push-Location frontend
    try {
        npm.cmd ci
        if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' }
        npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw 'Building the interface failed.' }
    } finally { Pop-Location }
}

# The app still opens without the model, so this only warns.
if ((Get-Content .env) -match '^LLM_BASE_URL=http://(127\.0\.0\.1|localhost):11434' -and
    -not (Get-NetTCPConnection -State Listen -LocalPort 11434 -ErrorAction SilentlyContinue)) {
    Write-Warning 'Ollama is not running, so questions will fail. Open the Ollama app, then ask again.'
}

Write-Host 'Open http://localhost:8000'
& $uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000
