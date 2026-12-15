$ErrorActionPreference = 'Stop'
$dir = (Resolve-Path (Join-Path $PSScriptRoot '..\dist\Ronnie')).Path
$exe = Join-Path $dir 'Ronnie.exe'
if (!(Test-Path $exe)) { throw 'Run scripts/build.ps1 first' }
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$file = Join-Path $desktop 'Ronnie.lnk'
if (Test-Path $file) { throw 'A Ronnie shortcut already exists' }
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($file)
$link.TargetPath = $exe
$link.WorkingDirectory = $dir
$link.Save()
