$ErrorActionPreference = 'SilentlyContinue'
$s = Get-Date '2026-09-28 10:00:00'
$e = Get-Date '2026-09-28 17:05:00'
Write-Output "=== WLAN connect/disconnect 10:00-17:05 (8001=connected, 8003=disconnected) ==="
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-WLAN-AutoConfig/Operational'; StartTime=$s; EndTime=$e} -MaxEvents 500 |
  Where-Object { $_.Id -in 8001,8002,8003,11004 } |
  Sort-Object TimeCreated |
  ForEach-Object { Write-Output ("{0}  id={1}" -f $_.TimeCreated.ToString('MM-dd HH:mm:ss'), $_.Id) }
Write-Output ""
Write-Output "=== RNDIS adapter last state (Get-NetAdapter incl hidden) ==="
Get-NetAdapter -IncludeHidden | Where-Object { $_.InterfaceDescription -match 'NDIS|Remote' } |
  ForEach-Object { Write-Output ("{0} | {1} | status={2} | media={3} | ifIndex={4}" -f $_.Name, $_.InterfaceDescription, $_.Status, $_.MediaConnectionState, $_.ifIndex) }
Write-Output ""
Write-Output "=== UDP/TCP neighbors 192.168.0.x ==="
Get-NetNeighbor -AddressFamily IPv4 | Where-Object { $_.IPAddress -like '192.168.0.*' } |
  ForEach-Object { Write-Output ("{0} -> {1} ({2}) {3}" -f $_.IPAddress, $_.LinkLayerAddress, $_.State, $_.InterfaceAlias) }
