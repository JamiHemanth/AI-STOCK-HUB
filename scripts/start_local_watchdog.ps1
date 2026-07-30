$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$watchdog = Join-Path $projectRoot '.run\localhost-watchdog.ps1'

if (-not (Test-Path -LiteralPath $watchdog)) {
  throw "Watchdog script not found: $watchdog"
}

Start-Process -FilePath 'powershell.exe' `
  -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $watchdog) `
  -WorkingDirectory $projectRoot `
  -WindowStyle Hidden

Write-Host "StockHub watchdog started. Log: $projectRoot\.run\localhost-watchdog.log"
