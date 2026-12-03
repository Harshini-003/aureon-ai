$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    docker compose exec -T backend python -m pytest -q
    if ($LASTEXITCODE) { throw 'Backend tests failed' }
    docker compose exec -T frontend npm test
    if ($LASTEXITCODE) { throw 'Frontend tests failed' }
} finally { Pop-Location }
