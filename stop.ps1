# Stops the hidden dashboard and check-in. They start again at the next login.
$app=[regex]::Escape((Join-Path $PSScriptRoot "hub.py"))
Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and (
        $_.CommandLine -match $app -or
        $_.CommandLine -match "claude-hub-checkin" -or
        $_.CommandLine -match "claude-hub\.vbs")
} | ForEach-Object {Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}
