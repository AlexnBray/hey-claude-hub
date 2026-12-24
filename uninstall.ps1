# Stops everything and removes the autostart and the status line.
& (Join-Path $PSScriptRoot "stop.ps1")
Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "claude-hub.vbs") -ErrorAction SilentlyContinue
Remove-Item (Join-Path $HOME ".claude/hub.json") -ErrorAction SilentlyContinue
$f=Join-Path $HOME ".claude/settings.json"
if(Test-Path $f){
    $j=[IO.File]::ReadAllText($f)|ConvertFrom-Json
    if($j.statusLine.command -match "hub\.py"){
        $j.PSObject.Properties.Remove("statusLine")
        [IO.File]::WriteAllText($f,($j|ConvertTo-Json -Depth 20))
    }
}
Write-Host "Removed. To delete the firewall rules too, run this in an admin PowerShell:"
Write-Host '  Remove-NetFirewallRule -DisplayName "Claude Hub","Claude Hub Voice"'
$d=Join-Path $env:LOCALAPPDATA "claude-hub-voice"
if(Test-Path $d){Write-Host "Your voice keys, settings and speech models are still in $d. Delete that folder if you do not want them."}
