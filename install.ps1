# Sets up the dashboard and "Hey Claude", and starts them hidden at every login.
# .\install.ps1 [-Hub "Hub name or IP"] [-GitHub username] [-Mic "part of its name"] [-NoVoice] [-NoFirewall] [-From 7] [-To 23]
param(
    [string]$Hub="",
    [ValidatePattern("^[A-Za-z0-9-]*$")][string]$GitHub="",
    [string]$Mic="",
    [switch]$NoVoice,
    [switch]$NoFirewall,
    [ValidateRange(0,23)][int]$From=7,
    [ValidateRange(0,23)][int]$To=23
)
$ErrorActionPreference="Stop"
$ProgressPreference="SilentlyContinue"
$app=Join-Path $PSScriptRoot "hub.py"
$voice=Join-Path $PSScriptRoot "voice.py"
foreach($c in "python","claude"){
    if(!(Get-Command $c -ErrorAction SilentlyContinue)){throw "$c isn't installed or isn't on PATH"}
}
Write-Host "Installing what the dashboard needs"
python -m pip install -q --disable-pip-version-check -r (Join-Path $PSScriptRoot "requirements.txt")
if($LASTEXITCODE){throw "pip install failed"}

# Find the Hub. Scan lines look like "IP - name - maker and model"
if(!$Hub){
    Write-Host "Looking for your Hub"
    $found=@(python -m catt.cli scan | Where-Object {$_ -match "^\d+\.\d+\.\d+\.\d+ - .+ - .*Hub"})
    if($found.Count -eq 1){
        $Hub=($found[0] -split " - ")[0]
        Write-Host "Found $($found[0])"
    }elseif($found.Count){
        throw "Found more than one. Run this again with -Hub and one of these addresses:`n$($found -join "`n")"
    }else{
        throw "Couldn't find a Nest Hub. Run this again with -Hub and its IP address, which is in the Google Home app under the Hub's settings, Device information."
    }
}

if(!$NoVoice){
    # The speech toolkit gets its own environment. Casting still uses the main Python
    $dir=Join-Path $env:LOCALAPPDATA "claude-hub-voice"
    $models=Join-Path $dir "models"
    $venv=Join-Path $dir "venv"
    New-Item -ItemType Directory -Force $models | Out-Null
    Write-Host "Installing the speech toolkit"
    if(!(Test-Path (Join-Path $venv "Scripts\python.exe"))){
        python -m venv $venv
        if($LASTEXITCODE){throw "Couldn't create $venv"}
    }
    & (Join-Path $venv "Scripts\python.exe") -m pip install -q --disable-pip-version-check -r (Join-Path $PSScriptRoot "requirements-voice.txt")
    if($LASTEXITCODE){throw "pip install failed"}

    # Speech models, each in its own folder. Finished ones are skipped
    $url="https://github.com/k2-fsa/sherpa-onnx/releases/download"
    $list=@(
        @("dl_sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2","kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2"),
        @("dl_sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2","asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2"),
        @("dl_silero_vad.onnx","asr-models/silero_vad.onnx"),
        @("dl_supertonic","tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2")
    )
    foreach($m in $list){
        $dest=Join-Path $models $m[0]
        if(Test-Path $dest){continue}
        $name=Split-Path $m[1] -Leaf
        Write-Host "Downloading $name"
        $part="$dest.part"
        if(Test-Path $part){Remove-Item $part -Recurse -Force}
        New-Item -ItemType Directory $part | Out-Null
        $file=Join-Path $part $name
        & "$env:SystemRoot\System32\curl.exe" -sSfL --retry 3 -o $file "$url/$($m[1])"
        if($LASTEXITCODE){throw "Couldn't download $name"}
        if($name -like "*.tar.bz2"){
            # Not tar.exe: the one in Windows 10 can hang on .bz2
            python -c "import sys,tarfile;tarfile.open(sys.argv[1]).extractall(sys.argv[2],filter='data')" $file $part
            if($LASTEXITCODE){throw "Couldn't unpack $name"}
            Remove-Item $file
        }
        Move-Item $part $dest
    }
    if($Mic){[IO.File]::WriteAllText((Join-Path $dir "mic.txt"),$Mic)}
}

# Let the Hub load the pages. Only this part needs admin, so Windows asks for permission
if(!$NoFirewall){
    $rules='if(!(Get-NetFirewallRule -DisplayName "Claude Hub" -ErrorAction SilentlyContinue)){New-NetFirewallRule -DisplayName "Claude Hub" -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Action Allow}'
    if(!$NoVoice){$rules+=';if(!(Get-NetFirewallRule -DisplayName "Claude Hub Voice" -ErrorAction SilentlyContinue)){New-NetFirewallRule -DisplayName "Claude Hub Voice" -Direction Inbound -Protocol TCP -LocalPort 8766 -RemoteAddress LocalSubnet -Action Allow}'}
    Write-Host "Windows will ask for permission to let the Hub reach this PC"
    try{
        $enc=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes('$ErrorActionPreference="Stop";'+$rules))
        $r=Start-Process powershell -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList "-NoProfile","-EncodedCommand",$enc
        if($r.ExitCode){throw "exit code $($r.ExitCode)"}
    }catch{
        Write-Warning "The firewall rules weren't added, so the Hub may not load the page. The README shows how to add them by hand."
    }
}

# Claude Code status line, keeping any other settings
$dir=Join-Path $HOME ".claude"
$f=Join-Path $dir "settings.json"
New-Item -ItemType Directory -Force $dir | Out-Null
$j=$null
if(Test-Path $f){
    if(!(Test-Path "$f.bak")){Copy-Item $f "$f.bak"}
    $j=[IO.File]::ReadAllText($f)|ConvertFrom-Json
}
if(!$j){$j=[pscustomobject]@{}}
$cmd='python "'+($app -replace '\\','/')+'" status'
if($j.statusLine -and $j.statusLine.command -ne $cmd){Write-Warning "Replacing your current status line. The old settings are in $f.bak"}
$j|Add-Member statusLine @{type="command";command=$cmd} -Force
[IO.File]::WriteAllText($f,($j|ConvertTo-Json -Depth 20))

# Startup script. UTF-16 so names like "Alex's room" with curly quotes survive
$py=python -c "import sys;print(sys.executable)"
$pw=$py -replace 'python\.exe$','pythonw.exe'
if(!(Test-Path $pw)){throw "Can't find pythonw.exe next to $py"}
$gh=if($GitHub){" --github $GitHub"}
$ask="Schedule a recurring task called claude-hub-checkin: every 30 minutes from ${From}:00 to ${To}:30, reply with only the letter k. Do not use any tools when it runs."
$talk=if(!$NoVoice){"WScript.Sleep 45000`r`ns.Run `"`"`"$(Join-Path $venv "Scripts\pythonw.exe")`"`" `"`"$voice`"`" run `"`"$Hub`"`"`",0"}
$vbs=Join-Path ([Environment]::GetFolderPath("Startup")) "claude-hub.vbs"
@"
WScript.Sleep 30000
Set s=CreateObject("WScript.Shell")
s.CurrentDirectory="$PSScriptRoot"
s.Run """$pw"" ""$app"" ""$Hub""$gh",0
s.Run "cmd /c claude --model haiku --effort low ""$ask"" --allowedTools CronCreate",0
$talk
"@ | Set-Content -Encoding Unicode $vbs

& (Join-Path $PSScriptRoot "stop.ps1")
wscript $vbs
Write-Host "Done. The dashboard should be on the Hub in about two minutes."
if(!$NoVoice){Write-Host "When it appears, tap the Hub once for sound, then say `"Hey Claude`"."}
