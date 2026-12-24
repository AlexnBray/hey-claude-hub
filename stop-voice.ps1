# Stops "Hey Claude". The dashboard comes back by itself. -Uninstall also stops it starting at login.
param([switch]$Uninstall)
$app=[regex]::Escape((Join-Path $PSScriptRoot "voice.py"))
Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object {$_.CommandLine -match $app} |
    ForEach-Object {Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}
if($Uninstall){
    Remove-Item (Join-Path ([Environment]::GetFolderPath("Startup")) "claude-hub-voice.vbs") -ErrorAction SilentlyContinue
    Write-Host "Removed. Your keys, settings and speech models are still in $env:LOCALAPPDATA\claude-hub-voice"
    Write-Host 'If you added the firewall rule, delete it from an admin PowerShell:'
    Write-Host '  Remove-NetFirewallRule -DisplayName "Claude Hub Voice"'
}
