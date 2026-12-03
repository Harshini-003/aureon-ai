Push-Location (Split-Path $PSScriptRoot)
try {
    docker compose exec -T backend alembic upgrade head
    if ($LASTEXITCODE) { throw 'Migration failed' }
} finally { Pop-Location }
