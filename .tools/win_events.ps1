$ErrorActionPreference = 'SilentlyContinue'
$s = Get-Date '2026-09-28 16:40:00'
$e = Get-Date '2026-09-28 17:05:00'
Write-Output "=== System log 16:40-17:05 (all providers) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$s; EndTime=$e} -MaxEvents 300 |
  Sort-Object TimeCreated |
  ForEach-Object { Write-Output ("{0}  [{1}] id={2}  {3}" -f $_.TimeCreated.ToString('HH:mm:ss'), $_.ProviderName, $_.Id, (($_.Message -split "`n")[0]).Trim()) }
Write-Output ""
Write-Output "=== WLAN-AutoConfig 16:00-17:05 ==="
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-WLAN-AutoConfig/Operational'; StartTime=(Get-Date '2026-09-28 16:00:00'); EndTime=$e} -MaxEvents 300 |
  Sort-Object TimeCreated |
  ForEach-Object { Write-Output ("{0}  id={1}  {2}" -f $_.TimeCreated.ToString('HH:mm:ss'), $_.Id, (($_.Message -split "`n")[0]).Trim()) }
Write-Output ""
Write-Output "=== battery / power events 16:40-17:05 ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$s; EndTime=$e} -MaxEvents 300 |
  Where-Object { $_.ProviderName -match 'Kernel-Power|Battery|ACPI|UserPnp|USB|NDIS|Disk' } |
  Sort-Object TimeCreated |
  ForEach-Object { Write-Output ("{0}  [{1}] id={2}" -f $_.TimeCreated.ToString('HH:mm:ss'), $_.ProviderName, $_.Id) }
