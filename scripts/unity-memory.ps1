# Report only by default. Normal window close, with PID reuse protection.
param([string[]]$Approved = @())
$ErrorActionPreference = 'Stop'
$windows = Get-Process | Where-Object {
    $_.MainWindowHandle -ne 0 -and $_.SessionId -eq (Get-Process -Id $PID).SessionId -and
    $_.ProcessName -match '^(chrome|firefox|msedge|brave|opera|steam|steamwebhelper|Discord|Spotify|Telegram|WhatsApp|vlc|EpicGamesLauncher|Slack|Zoom|Teams|ms-teams)$'
}
$top = Get-CimInstance Win32_PerfFormattedData_PerfProc_Process
$report = foreach ($group in ($windows | Group-Object ProcessName)) {
    $ids = @(Get-Process -Name $group.Name -ErrorAction SilentlyContinue).Id
    $sum = ($top | Where-Object IDProcess -In $ids | Measure-Object WorkingSetPrivate -Sum).Sum
    foreach ($w in $group.Group) {
        $key = "$($w.Id)-$($w.StartTime.ToUniversalTime().Ticks)-$($w.MainWindowHandle)"
        if ($Approved.Count -eq 0) {
            [pscustomobject]@{App=$group.Name; GroupMiB=[int]($sum/1MB); WindowKey=$key}
        } elseif ($key -in $Approved) {
            [pscustomobject]@{App=$group.Name; Requested=$w.CloseMainWindow()}
        }
    }
}
$report | Sort-Object GroupMiB -Descending
