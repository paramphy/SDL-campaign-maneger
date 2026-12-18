$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root 'logs\campaign_manager.pid'
if (-not (Test-Path -LiteralPath $PidFile)) {
    Write-Output 'No Campaign Manager PID file was found. It may already be stopped.'
    exit 0
}
$SavedPid = 0
[int]::TryParse((Get-Content -LiteralPath $PidFile -Raw).Trim(), [ref]$SavedPid) | Out-Null
if ($SavedPid -gt 0) {
    $Existing = Get-CimInstance Win32_Process -Filter "ProcessId = $SavedPid" -ErrorAction SilentlyContinue
    if ($Existing -and $Existing.CommandLine -match 'uvicorn app\.main:app') {
        Stop-Process -Id $SavedPid -Force
        Write-Output "Stopped Campaign Manager (PID $SavedPid)."
    } else {
        Write-Output 'The saved process is no longer the Campaign Manager.'
    }
}
Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
