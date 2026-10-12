param([string] $Python, [string] $WorkspaceUrl)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    if ($Python) {
        & $Python -m venv .venv
    } elseif (Get-Command py -ErrorAction SilentlyContinue) {
        py -3 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        python -m venv .venv
    } else {
        throw 'Install Python 3.10 or newer, or pass -Python with the path to python.exe.'
    }
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is required.' }
}
& './.venv/Scripts/python.exe' -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
if ($WorkspaceUrl) {
    & './.venv/Scripts/python.exe' configure_workspace.py --url $WorkspaceUrl
    if ($LASTEXITCODE -ne 0) { throw 'Workspace configuration failed.' }
} elseif (-not (Test-Path -LiteralPath 'config.local.json') -and -not $env:ROCKET_CHAT_URL) {
    $workspaceInput = Read-Host 'Rocket.Chat workspace URL (https://chat.example.com)'
    & './.venv/Scripts/python.exe' configure_workspace.py --url $workspaceInput
    if ($LASTEXITCODE -ne 0) { throw 'Workspace configuration failed.' }
}
& './.venv/Scripts/python.exe' configure_claude.py
if ($LASTEXITCODE -ne 0) { throw 'Could not create the Claude configuration.' }
Write-Host 'Ready. Run connect.ps1 to sign in, then add the generated settings to Claude Desktop.'
