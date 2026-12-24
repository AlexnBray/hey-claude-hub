# Adds "Hey Claude" to the dashboard. Run install.ps1 first.
# .\install-voice.ps1 -Hub "Hub name or IP" [-Mic "part of its name"] [-AtLogin] [-NoStart]
param(
    [Parameter(Mandatory=$true)][string]$Hub,
    [string]$Mic="",
    [switch]$AtLogin,
    [switch]$NoStart
)
$ErrorActionPreference="Stop"
$ProgressPreference="SilentlyContinue"
$app=Join-Path $PSScriptRoot "voice.py"
$dir=Join-Path $env:LOCALAPPDATA "claude-hub-voice"
$models=Join-Path $dir "models"
$venv=Join-Path $dir "venv"
foreach($c in "python","claude"){
    if(!(Get-Command $c -ErrorAction SilentlyContinue)){throw "$c isn't installed or isn't on PATH"}
}
New-Item -ItemType Directory -Force $models | Out-Null

# The speech toolkit gets its own environment. Casting still uses the main Python
python -m pip install -q -r (Join-Path $PSScriptRoot "requirements.txt")
if($LASTEXITCODE){throw "pip install failed"}
if(!(Test-Path (Join-Path $venv "Scripts\python.exe"))){
    python -m venv $venv
    if($LASTEXITCODE){throw "Couldn't create $venv"}
}
& (Join-Path $venv "Scripts\python.exe") -m pip install -q -r (Join-Path $PSScriptRoot "requirements-voice.txt")
if($LASTEXITCODE){throw "pip install failed"}

# Speech models, each in its own folder. Finished ones are skipped
$from="https://github.com/k2-fsa/sherpa-onnx/releases/download"
$list=@(
    @("dl_sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2","kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2"),
    @("dl_sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2","asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2"),
    @("dl_silero_vad.onnx","asr-models/silero_vad.onnx"),
    @("dl_supertonic","tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2")
)
foreach($m in $list){
    $to=Join-Path $models $m[0]
    if(Test-Path $to){continue}
    $name=Split-Path $m[1] -Leaf
    Write-Host "Downloading $name"
    $part="$to.part"
    if(Test-Path $part){Remove-Item $part -Recurse -Force}
    New-Item -ItemType Directory $part | Out-Null
    $file=Join-Path $part $name
    & "$env:SystemRoot\System32\curl.exe" -sSfL --retry 3 -o $file "$from/$($m[1])"
    if($LASTEXITCODE){throw "Couldn't download $name"}
    if($name -like "*.tar.bz2"){
        # Not tar.exe: the one in Windows 10 can hang on .bz2
        python -c "import sys,tarfile;tarfile.open(sys.argv[1]).extractall(sys.argv[2],filter='data')" $file $part
        if($LASTEXITCODE){throw "Couldn't unpack $name"}
        Remove-Item $file
    }
    Move-Item $part $to
}
if($Mic){[IO.File]::WriteAllText((Join-Path $dir "mic.txt"),$Mic)}

$pw=Join-Path $venv "Scripts\pythonw.exe"
if($AtLogin){
    # UTF-16 so any Hub name survives. Starts after the dashboard
    $vbs=Join-Path ([Environment]::GetFolderPath("Startup")) "claude-hub-voice.vbs"
    @"
WScript.Sleep 90000
Set s=CreateObject("WScript.Shell")
s.CurrentDirectory="$PSScriptRoot"
s.Run """$pw"" ""$app"" run ""$Hub""",0
"@ | Set-Content -Encoding Unicode $vbs
}
if(!$NoStart){
    & (Join-Path $PSScriptRoot "stop-voice.ps1")
    Start-Process $pw -ArgumentList "`"$app`"","run","`"$Hub`"" -WorkingDirectory $PSScriptRoot
    Write-Host "Started. When the Hub reloads, tap it once, then say `"Hey Claude`"."
}
