param([Parameter(Mandatory=$true)] [string] $TunnelId, [string] $Client = 'tunnel-client')
$ErrorActionPreference = 'Stop'
& "$PSScriptRoot/.venv/Scripts/python.exe" "$PSScriptRoot/start_tunnel.py" --tunnel-id $TunnelId --client $Client
exit $LASTEXITCODE
