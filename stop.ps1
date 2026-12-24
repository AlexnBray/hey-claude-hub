# Stops the hidden dashboard, voice and check-in. They start again at the next login.
$apps="hub.py","voice.py" | ForEach-Object {[regex]::Escape((Join-Path $PSScriptRoot $_))}
Get-CimInstance Win32_Process | Where-Object {
    $_.ProcessId -ne $PID -and (
        $_.CommandLine -match $apps[0] -or
        $_.CommandLine -match $apps[1] -or
        $_.CommandLine -match "claude-hub-checkin" -or
        $_.CommandLine -match "claude-hub\.vbs")
} | ForEach-Object {Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}
