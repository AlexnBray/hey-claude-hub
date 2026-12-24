# Sets up the dashboard and starts it hidden at every login.
# .\install.ps1 -Hub "Hub name or IP" [-GitHub username] [-From 7] [-To 23]
param(
    [Parameter(Mandatory=$true)][string]$Hub,
    [ValidatePattern("^[A-Za-z0-9-]*$")][string]$GitHub="",
    [ValidateRange(0,23)][int]$From=7,
    [ValidateRange(0,23)][int]$To=23
)
$ErrorActionPreference="Stop"
$app=Join-Path $PSScriptRoot "hub.py"
foreach($c in "python","claude"){
    if(!(Get-Command $c -ErrorAction SilentlyContinue)){throw "$c isn't installed or isn't on PATH"}
}
python -m pip install -q -r (Join-Path $PSScriptRoot "requirements.txt")
if($LASTEXITCODE){throw "pip install failed"}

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
$vbs=Join-Path ([Environment]::GetFolderPath("Startup")) "claude-hub.vbs"
@"
WScript.Sleep 30000
Set s=CreateObject("WScript.Shell")
s.CurrentDirectory="$PSScriptRoot"
s.Run """$pw"" ""$app"" ""$Hub""$gh",0
s.Run "cmd /c claude --model haiku --effort low ""$ask"" --allowedTools CronCreate",0
"@ | Set-Content -Encoding Unicode $vbs

& (Join-Path $PSScriptRoot "stop.ps1")
wscript $vbs
Write-Host "Done. The dashboard should be on the Hub in about two minutes."
