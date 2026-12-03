param([Parameter(Mandatory)][uri]$BackendOrigin, [switch]$Portfolio)

if (-not $BackendOrigin.IsAbsoluteUri -or $BackendOrigin.Scheme -ne 'https' -or
    $BackendOrigin.AbsolutePath -ne '/' -or $BackendOrigin.Query -or
    $BackendOrigin.Fragment -or $BackendOrigin.UserInfo) {
    throw 'Specify the HTTPS API origin without credentials, a path, or a query.'
}

$origin = $BackendOrigin.GetLeftPart([UriPartial]::Authority)
$config = @{
    '$schema' = 'https://openapi.vercel.sh/vercel.json'
    framework = 'vite'
    headers = @(@{
        source = '/(.*)'
        headers = @(
            @{ key = 'X-Content-Type-Options'; value = 'nosniff' }
            @{ key = 'Referrer-Policy'; value = 'no-referrer' }
            @{ key = 'X-Frame-Options'; value = 'DENY' }
            @{ key = 'Strict-Transport-Security'; value = 'max-age=31536000' }
            @{ key = 'Permissions-Policy'; value = 'camera=(), microphone=(), geolocation=()' }
            @{ key = 'Content-Security-Policy'; value = "default-src 'self'; base-uri 'self'; frame-ancestors 'none'; object-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-src blob:" }
        )
    })
    rewrites = @(
        @{ source = '/api/v1/:path*'; destination = "$origin/api/v1/:path*" }
        @{ source = '/((?!api/|assets/|mark[.]svg).*)'; destination = '/index.html' }
    )
}

$projectRoot = Split-Path $PSScriptRoot
if ($Portfolio) {
    if ($BackendOrigin.Host -notlike '*.onrender.com' -or -not $BackendOrigin.IsDefaultPort) {
        throw 'Portfolio mode requires the assigned HTTPS onrender.com service origin.'
    }
    $template = Get-Content -Raw (Join-Path $projectRoot 'frontend/vercel.portfolio.json') | ConvertFrom-Json
    $template.rewrites[0].destination = "$origin/api/v1/:path*"
    $config.rewrites = $template.rewrites
}
$destination = Join-Path $projectRoot 'frontend/vercel.json'
if (Test-Path -LiteralPath $destination) { throw 'frontend/vercel.json already exists. Review its routes before replacing it.' }
$json = $config | ConvertTo-Json -Depth 8
[IO.File]::WriteAllText($destination, $json + [Environment]::NewLine)
Write-Output "Created $destination"

