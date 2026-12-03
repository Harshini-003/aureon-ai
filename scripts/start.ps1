$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    & "$PSScriptRoot/setup.ps1"
    docker compose up --build -d --wait
    if ($LASTEXITCODE) { throw 'Docker Compose startup failed' }
} finally { Pop-Location }
