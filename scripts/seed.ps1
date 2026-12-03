param([Parameter(Mandatory)][string]$Email)
python "$PSScriptRoot/seed.py" $Email
if ($LASTEXITCODE) { throw 'Synthetic document seeding failed' }
