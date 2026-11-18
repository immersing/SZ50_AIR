[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Write-Output ("=== 当前时间: " + (Get-Date -Format 'yyyy/MM/dd HH:mm:ss') + " ===")
Write-Output ''
Write-Output '=== RNDIS 网卡 / IP ==='
$o = ipconfig /all
foreach ($l in ($o -split "`r?`n")) {
  if ($l -match 'NDIS|192\.168\.0|169\.254|媒体状态|媒体已断开|默认网关|自动配置') { Write-Output ("  " + $l.Trim()) }
}
Write-Output ''
Write-Output '=== ARP 表中的 192.168.0.x ==='
(arp -a) | Select-String '192.168.0' | ForEach-Object { Write-Output ("  " + $_.Line.Trim()) }
Write-Output ''
Write-Output '=== 逗口/串口 AT 探测（每个口等 2.5 秒）==='
foreach ($p in @('COM3','COM4','COM5','COM8')) {
  $sp = $null
  try {
    $sp = New-Object System.IO.Ports.SerialPort $p, 115200, 'None', 8, 'One'
    $sp.ReadTimeout = 2500
    $sp.WriteTimeout = 1500
    $sp.DtrEnable = $true
    $sp.RtsEnable = $true
    $sp.Open()
    Start-Sleep -Milliseconds 200
    $sp.DiscardInBuffer()
    $sp.Write("AT`r`n")
    Start-Sleep -Milliseconds 900
    $resp = ''
    try { $resp = $sp.ReadExisting() } catch { $resp = '<读取异常: ' + $_.Exception.Message + '>' }
    Write-Output ("  " + $p + " [已打开] 响应: [" + ($resp -replace "`r",'\r' -replace "`n",'\n') + "]")
  } catch {
    Write-Output ("  " + $p + " 打开失败: " + $_.Exception.Message)
  } finally {
    if ($sp -ne $null) { try { if ($sp.IsOpen) { $sp.Close() } } catch {} ; $sp.Dispose() }
  }
}
