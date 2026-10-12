$ErrorActionPreference = 'Stop'
$connectorPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $connectorPython -PathType Leaf)) {
    throw "The Python environment is missing. Run: powershell -NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot/install.ps1`""
}
& $connectorPython "$PSScriptRoot/connect_account.py" @args
exit $LASTEXITCODE
