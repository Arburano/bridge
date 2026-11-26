$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $PSScriptRoot ".env"
$Cloudflared = Join-Path $PSScriptRoot "bin\cloudflared.exe"

if (-not (Test-Path $EnvFile)) {
    throw "Missing $EnvFile"
}

Get-Content $EnvFile | ForEach-Object {
    if ($_ -match "^\s*([^#=]+)=(.+)$") {
        [Environment]::SetEnvironmentVariable($Matches[1].Trim(), $Matches[2].Trim(), "Process")
    }
}

if (-not $env:CLOUDFLARE_TUNNEL_TOKEN) {
    throw "CLOUDFLARE_TUNNEL_TOKEN is not set in $EnvFile"
}

Write-Host "Starting named Cloudflare tunnel (http2)..." -ForegroundColor Cyan
& $Cloudflared tunnel --protocol http2 run --token $env:CLOUDFLARE_TUNNEL_TOKEN
