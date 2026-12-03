$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    if (-not (Test-Path '.env')) {
        function New-Secret {
            $bytes = New-Object byte[] 32
            $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
            try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
            return ([BitConverter]::ToString($bytes)).Replace('-', '').ToLowerInvariant()
        }
        $settings = @(
            'MYSQL_DATABASE=aureon', 'MYSQL_USER=aureon',
            "MYSQL_PASSWORD=$(New-Secret)", "MYSQL_ROOT_PASSWORD=$(New-Secret)",
            "JWT_SECRET=$(New-Secret)", 'AI_PROVIDER=demo', 'EMBEDDING_MODE=lexical'
        )
        Set-Content -LiteralPath '.env' -Encoding Ascii -Value $settings
    }
} finally { Pop-Location }
