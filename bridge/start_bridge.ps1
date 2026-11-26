$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $PSScriptRoot ".env"

if (-not (Test-Path $EnvFile)) {
    $Bytes = New-Object byte[] 32
    $Rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $Rng.GetBytes($Bytes)
    $Token = ($Bytes | ForEach-Object { $_.ToString("x2") }) -join ""
    "BRIDGE_TOKEN=$Token" | Set-Content -Path $EnvFile -Encoding UTF8
    Write-Host "Generated new BRIDGE_TOKEN in $EnvFile" -ForegroundColor Green
}

Get-Content $EnvFile | ForEach-Object {
    if ($_ -match "^\s*([^#=]+)=(.+)$") {
        [Environment]::SetEnvironmentVariable($Matches[1].Trim(), $Matches[2].Trim(), "Process")
    }
}

$env:PROJECT_DIR = $ProjectDir
Write-Host "Starting pc_bridge_mcp on http://127.0.0.1:8787/mcp" -ForegroundColor Cyan
Write-Host "PROJECT_DIR = $env:PROJECT_DIR" -ForegroundColor DarkGray
& "$ProjectDir\.venv\Scripts\python.exe" "$PSScriptRoot\pc_bridge_mcp.py"
