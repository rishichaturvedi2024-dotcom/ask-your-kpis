# Runs a private MySQL for this project. No Windows service and no administrator rights needed.
#   .\scripts\db.ps1 setup   create .env, the data folder, the logins and the data
#   .\scripts\db.ps1 start   start MySQL
#   .\scripts\db.ps1 stop    stop MySQL
param([Parameter(Mandatory)][ValidateSet('setup', 'start', 'stop')][string]$Action)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root '.env'
# The name must not start with a dot: MySQL skips such folders and then fails to start.
$data = Join-Path $root 'mysql-data'
$pidFile = Join-Path $root 'mysql-data\project.pid'

function Find-Tool($name, $folders) {
    $command = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    $found = Get-ChildItem $folders -Recurse -Filter $name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.FullName }
    throw "$name was not found. Install it first (see README.md)."
}

function Read-EnvValue($name) {
    $line = Get-Content $envFile | Where-Object { $_ -match "^$name=" } | Select-Object -First 1
    return ($line -replace "^$name=", '').Trim()
}

function New-Password {
    $bytes = New-Object byte[] 24
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    $generator.GetBytes($bytes)
    $generator.Dispose()
    return -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

function Test-Port($port) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}

function Start-Database([string]$initFile) {
    $port = [int](Read-EnvValue 'DB_PORT')
    if (Test-Port $port) { throw "Port $port is already in use. Stop that program or change DB_PORT in .env." }
    $mysqld = Find-Tool 'mysqld.exe' 'C:\Program Files\MySQL'
    $options = @('--no-defaults', '--no-monitor', "--datadir=`"$data`"", "--port=$port", '--bind-address=127.0.0.1',
        '--mysqlx=OFF', '--local-infile=OFF', '--secure-file-priv=NULL',
        "--pid-file=`"$pidFile`"", "--log-error=`"$(Join-Path $data 'server.log')`"")
    if ($initFile) { $options += "--init-file=`"$initFile`"" }
    $process = Start-Process $mysqld -ArgumentList $options -WindowStyle Hidden -PassThru
    for ($i = 0; $i -lt 60; $i++) {
        if ($process.HasExited) { throw "MySQL stopped while starting: $((Get-Content (Join-Path $data 'server.log') -ErrorAction SilentlyContinue | Select-String '\[ERROR\]' | Select-Object -First 1))" }
        if (Test-Port $port) { Write-Host "MySQL is running on 127.0.0.1:$port."; return }
        Start-Sleep -Milliseconds 500
    }
    throw 'MySQL did not start within 30 seconds. See mysql-data\server.log.'
}

switch ($Action) {
    'setup' {
        if (Test-Path $data) { throw 'Already set up: mysql-data exists. Use "start".' }
        $uv = Find-Tool 'uv.exe' "$env:LOCALAPPDATA\Microsoft\WinGet\Packages"
        $mysqld = Find-Tool 'mysqld.exe' 'C:\Program Files\MySQL'
        if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $root '.env.example') $envFile }

        # Fill in only the passwords that are still blank.
        $lines = Get-Content $envFile | ForEach-Object {
            if ($_ -match '^DB_(ROOT|ADMIN|READER)_PASSWORD=\s*$') { ($_.Trim()) + (New-Password) } else { $_ }
        }
        [IO.File]::WriteAllLines($envFile, $lines)
        $rootPassword = Read-EnvValue 'DB_ROOT_PASSWORD'
        if ($rootPassword -notmatch '^[A-Za-z0-9]+$') { throw 'DB_ROOT_PASSWORD may hold only letters and digits.' }

        $initialize = Start-Process $mysqld -Wait -PassThru -WindowStyle Hidden -ArgumentList @(
            '--no-defaults', '--no-monitor', '--initialize-insecure', "--datadir=`"$data`"")
        if ($initialize.ExitCode -ne 0) { throw "MySQL could not create its data folder (exit $($initialize.ExitCode))." }

        # MySQL runs this file before it accepts any connection, so root is never open.
        $initFile = Join-Path $data 'init.sql'
        [IO.File]::WriteAllText($initFile, "ALTER USER 'root'@'localhost' IDENTIFIED BY '$rootPassword';")
        try { Start-Database $initFile }
        catch {
            # Nothing is in this folder yet, so clear it and let setup be run again.
            Remove-Item $data -Recurse -Force -ErrorAction SilentlyContinue
            throw
        } finally { Remove-Item $initFile -Force -ErrorAction SilentlyContinue }

        Push-Location $root
        try {
            & $uv run python -m db.bootstrap
            if ($LASTEXITCODE -ne 0) { throw 'Creating the logins failed.' }
            & $uv run python -m db.seed
            if ($LASTEXITCODE -ne 0) { throw 'Loading the data failed.' }
        } finally { Pop-Location }
    }
    'start' {
        if (-not (Test-Path $data)) { throw 'Not set up yet. Run: .\scripts\db.ps1 setup' }
        Start-Database
    }
    'stop' {
        if (-not (Test-Path $pidFile)) { Write-Host 'MySQL is not running.'; return }
        $process = Get-Process -Id ([int](Get-Content $pidFile)) -ErrorAction SilentlyContinue
        if (-not $process -or $process.ProcessName -ne 'mysqld') { Write-Host 'MySQL is not running.'; return }
        $mysqladmin = Find-Tool 'mysqladmin.exe' 'C:\Program Files\MySQL'
        $env:MYSQL_PWD = Read-EnvValue 'DB_ROOT_PASSWORD'
        try { & $mysqladmin --no-defaults --host=127.0.0.1 "--port=$(Read-EnvValue 'DB_PORT')" --user=root shutdown }
        finally { Remove-Item Env:MYSQL_PWD }
        if ($LASTEXITCODE -ne 0) { throw 'MySQL did not accept the shutdown request.' }
        Write-Host 'MySQL has stopped.'
    }
}
