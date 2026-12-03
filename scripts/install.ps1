$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    python -m venv backend/.venv
    if ($LASTEXITCODE) { throw 'Python environment setup failed' }
    & backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
    if ($LASTEXITCODE) { throw 'Python dependency installation failed' }
    npm.cmd --prefix frontend ci
    if ($LASTEXITCODE) { throw 'Frontend dependency installation failed' }
} finally { Pop-Location }
