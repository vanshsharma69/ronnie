$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (!(Test-Path .venv\Scripts\python.exe)) { & .\scripts\setup.ps1 }
& .\.venv\Scripts\python.exe -m app.main
