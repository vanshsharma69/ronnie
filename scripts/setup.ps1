$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (!(Test-Path .venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
if (!(Test-Path .venv\Scripts\python.exe)) { throw 'Install Python 3.12 with the Windows launcher.' }
& .\scripts\install.ps1
& .\scripts\voices.ps1
