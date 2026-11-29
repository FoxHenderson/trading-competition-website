param(
    [switch]$BuildOnly,
    [ValidateRange(1024, 65535)][int]$Port = 8000
)

$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $competitionPython = Join-Path $PSScriptRoot '.venv-win\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $competitionPython)) {
        py -3.11 -m venv .venv-win
        if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 or later using the Windows Python launcher.' }
    }

    & $competitionPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
    & $competitionPython scripts/build_site.py
    if ($LASTEXITCODE -ne 0) { throw 'Static website build failed.' }
    if ($BuildOnly) { return }
    Write-Host "Website: http://127.0.0.1:$Port"
    Write-Host 'Edit content files, then rerun this script to rebuild the preview.'
    & $competitionPython -m http.server $Port --bind 127.0.0.1 --directory dist
}
finally {
    Pop-Location
}

