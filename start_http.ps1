$ErrorActionPreference = 'Stop'
& "$PSScriptRoot/.venv/Scripts/python.exe" "$PSScriptRoot/server.py" --transport streamable-http
exit $LASTEXITCODE
