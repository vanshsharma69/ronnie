$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Force models/voices | Out-Null
foreach ($voice in 'en_US-ljspeech-medium','hi_IN-pratham-medium') {
    $locale,$name,$quality=$voice.Split('-')
    $lang=$locale.Substring(0,2)
    foreach ($suffix in '.onnx.json','.onnx') {
        $file=$voice+$suffix
        if (Test-Path -LiteralPath "models/voices/$file") {continue}
        Invoke-WebRequest -UseBasicParsing -OutFile "models/voices/$file.part" -Uri "https://huggingface.co/rhasspy/piper-voices/resolve/main/$lang/$locale/$name/$quality/$file"
        Rename-Item -LiteralPath "models/voices/$file.part" -NewName $file
    }
}
