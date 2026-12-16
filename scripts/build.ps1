# Native tools (pip, PyInstaller) write progress to stderr; Windows PowerShell 5.1 treats that
# as a fatal error under 'Stop', so failures are detected with $LASTEXITCODE instead.
$ErrorActionPreference = 'Continue'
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
# Only the English voice is shipped. The Hindi voice is CC BY-NC-SA (non-commercial), so the
# app downloads it for each user on first use instead of it being redistributed here.
New-Item -Type Directory -Force dist/Ronnie/models/voices | Out-Null
Remove-Item dist/Ronnie/models/voices/hi_IN-* -ErrorAction SilentlyContinue
Copy-Item models/voices/en_US-ljspeech-medium.onnx* -Destination dist/Ronnie/models/voices -Force
Write-Output 'Ready at dist\Ronnie\Ronnie.exe'
