Push-Location (Split-Path $PSScriptRoot)
try {
    docker compose stop
    if ($LASTEXITCODE) { throw 'Docker Compose stop failed' }
} finally { Pop-Location }
