$ErrorActionPreference = 'SilentlyContinue'
Write-Output "=== USB device arrival/removal (VID_2DEE = SZ50) ==="
$devs = Get-PnpDevice | Where-Object { $_.InstanceId -like '*VID_2DEE*' }
foreach ($d in $devs) {
    $arr = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_LastArrivalDate').Data
    $rem = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_LastRemovalDate').Data
    $prb = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_ProblemCode').Data
    Write-Output ("{0,-46} status={1,-8} problem={2}" -f $d.FriendlyName, $d.Status, $prb)
    Write-Output ("    arrived: {0}" -f $arr)
    Write-Output ("    removed: {0}" -f $rem)
}
Write-Output ""
Write-Output "=== RNDIS / ADB interfaces (all, incl. phantom) ==="
Get-PnpDevice | Where-Object { $_.FriendlyName -match 'NDIS|ADB' } | ForEach-Object {
    Write-Output ("{0,-46} {1,-8} {2}" -f $_.FriendlyName, $_.Status, $_.InstanceId)
}
Write-Output ""
Write-Output "=== USB events (last 20, Kernel-PnP / USB) ==="
$since = (Get-Date).AddHours(-4)
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -MaxEvents 400 |
    Where-Object { $_.ProviderName -match 'USB|NDIS|Kernel-PnP|WLAN' } |
    Select-Object -First 25 |
    ForEach-Object { Write-Output ("{0}  [{1}] id={2}  {3}" -f $_.TimeCreated.ToString('HH:mm:ss'), $_.ProviderName, $_.Id, ($_.Message -split "`n")[0]) }
Write-Output ""
Write-Output "=== WLAN connect/disconnect events (last 4h) ==="
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-WLAN-AutoConfig/Operational'; StartTime=$since} -MaxEvents 200 |
    Where-Object { $_.Id -in 8001,8003,11004,8002 } |
    Select-Object -First 20 |
    ForEach-Object { Write-Output ("{0}  id={1}  {2}" -f $_.TimeCreated.ToString('HH:mm:ss'), $_.Id, (($_.Message -split "`n") | Where-Object {$_ -match 'SSID|适配器|Adapter|原因|Reason'} | Select-Object -First 3) -join ' / ') }
