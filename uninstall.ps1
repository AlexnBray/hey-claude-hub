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
Write-Host "Removed. If you added the firewall rule, delete it from an admin PowerShell:"
Write-Host '  Remove-NetFirewallRule -DisplayName "Claude Hub"'
