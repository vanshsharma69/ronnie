$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$python = '.\.venv\Scripts\python.exe'
& $python -m pytest -q
if ($LASTEXITCODE) { throw 'Tests failed' }
& $python scripts/icon.py
if ($LASTEXITCODE) { throw 'Icon generation failed' }
& $python scripts/inventory.py
if ($LASTEXITCODE) { throw 'Inventory failed' }
& $python -m PyInstaller --noconfirm Ronnie.spec
if ($LASTEXITCODE) { throw 'Packaging failed' }
if (Test-Path models/tiny/model.bin) {
    New-Item -Type Directory -Force dist/Ronnie/models | Out-Null
    Copy-Item -LiteralPath models/tiny -Destination dist/Ronnie/models -Recurse -Force
}
if (!(Test-Path models/voices/hi_IN-pratham-medium.onnx)) { & .\scripts\voices.ps1 }
New-Item -Type Directory -Force dist/Ronnie/models | Out-Null
if (Test-Path models/base/model.bin) {
    Copy-Item -LiteralPath models/base -Destination dist/Ronnie/models -Recurse -Force
}
Copy-Item -LiteralPath models/voices -Destination dist/Ronnie/models -Recurse -Force
Write-Output 'Ready at dist\Ronnie\Ronnie.exe'
