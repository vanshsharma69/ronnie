# Native tools (pip, PyInstaller) write progress to stderr; Windows PowerShell 5.1 treats that
# as a fatal error under 'Stop', so failures are detected with $LASTEXITCODE instead.
$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot)
if (!(Test-Path .venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
if (!(Test-Path .venv\Scripts\python.exe)) { throw 'Install Python 3.12 with the Windows launcher.' }
& .\scripts\install.ps1
& .\scripts\voices.ps1
