[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Write-Output '=== 近 3 小时：USB / NDIS / Kernel-PnP / 串口 相关事件 ==='
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-3)} -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -match 'NDIS|USB|Kernel-PnP|Serial|BTHUSB' } |
  Sort-Object TimeCreated |
  ForEach-Object {
    $m = ($_.Message -replace "`r?`n", ' ')
    if ($m.Length -gt 260) { $m = $m.Substring(0,260) + '...' }
    Write-Output ('[' + $_.TimeCreated.ToString('HH:mm:ss') + '] ' + $_.ProviderName + ' id=' + $_.Id + ' : ' + $m)
  }
Write-Output ''
Write-Output '=== 该 USB 复合设备的 最后到达/最后移除 时间 ==='
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like '*VID_2DEE*' } | ForEach-Object {
  $id = $_.InstanceId
  $props = Get-PnpDeviceProperty -InstanceId $id -ErrorAction SilentlyContinue | Where-Object { $_.KeyName -match 'LastArrivalDate|LastRemovalDate|ProblemCode|ConfigManagerErrorCode|DeviceProblem' }
  Write-Output ('-- ' + $_.FriendlyName)
  foreach ($p in $props) { Write-Output ('     ' + $p.KeyName + ' = ' + $p.Data) }
}
Write-Output ''
Write-Output '=== TCP 探测设备端口（各 3 秒超时，看是超时还是拒绝）==='
foreach ($port in @(18080, 8080, 80, 7681)) {
  $c = New-Object System.Net.Sockets.TcpClient
  $sw = [System.Diagnostics.Stopwatch]::StartNew()
  try {
    $ar = $c.BeginConnect('192.168.0.1', $port, $null, $null)
    $ok = $ar.AsyncWaitHandle.WaitOne(3000, $false)
    $sw.Stop()
    if ($ok -and $c.Connected) { Write-Output ("  port " + $port + " : 已连接 (" + $sw.ElapsedMilliseconds + " ms)") }
    else { Write-Output ("  port " + $port + " : 超时/无响应 (" + $sw.ElapsedMilliseconds + " ms)") }
  } catch {
    $sw.Stop()
    Write-Output ("  port " + $port + " : 异常 " + $_.Exception.Message + " (" + $sw.ElapsedMilliseconds + " ms)")
  } finally { $c.Close() }
}
