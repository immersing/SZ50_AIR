#!/bin/sh
# SZ50-Air 黑匣子：每分钟把一行系统状态追加到 /mnt/data/blackbox.log
# 用途：整机"假死"后重启，回读本文件即可看到冻结前每一分钟的内存/负载/温度/CPU频率/Xray占用。
#
# 2026-09-27 增补 vbat / ibat / bsoc（单位 uV / uA / %）：
#   实测这台机器 USB 输入被限在 500mA（power_supply/usb 的 INPUT_CURRENT_LIMIT=500009），
#   而设备**空载就在净放电**（ibat≈-350mA，CPU 满载到 -540mA，满速下载更高）。
#   USB 供电顶不上、全靠电池补，电压一旦跌到 PMIC 低压阈值就会**不留任何软件日志地直接复位**
#   —— 这正是"满速下载时自动重启、温度正常、日志无痕迹"的头号原因。
#   所以电量和电源必须和内存/温度一起记：出事后看 vbat/ibat 有没有在重启前塌下去。
#
# 空间占用：约 300 字节/行 → 18 KB/小时 → 432 KB/天。
#   常态保留最后 3000 行（≈900 KB，约 2 天窗口），到顶自动截掉最老的，不会无限增长。
#   分区可用低于 SOFT(kB) 时自动收紧到只留 500 行，避免把 /mnt/data 写满
#   （注意 /mnt/data、/home、/var 是同一个 ubi 卷，写满会连累整个系统）。
# 移除：start-stop-daemon -K -p /run/blackbox.pid ; rm -f /home/root/blackbox.sh /mnt/data/blackbox.log

LOG=/mnt/data/blackbox.log
MAXL=3000
SOFT=2048

while true; do
  TS=$(date '+%m-%d %H:%M:%S')

  LA=$(cut -d' ' -f1-3 /proc/loadavg)
  PB=$(sed -n 's/^procs_blocked //p' /proc/stat)
  PR=$(sed -n 's/^procs_running //p' /proc/stat)

  # 内存（kB）
  MF=$(sed -n 's/^MemFree: *//p' /proc/meminfo)
  MA=$(sed -n 's/^MemAvailable: *//p' /proc/meminfo)
  SF=$(sed -n 's/^SwapFree: *//p' /proc/meminfo)
  ST=$(sed -n 's/^SwapTotal: *//p' /proc/meminfo)

  # CPU 频率（kHz）与温控限频档位
  F0=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq 2>/dev/null)
  F1=$(cat /sys/devices/system/cpu/cpu1/cpufreq/scaling_cur_freq 2>/dev/null)
  CO=$(cat /sys/class/thermal/cooling_device0/cur_state 2>/dev/null)/$(cat /sys/class/thermal/cooling_device0/max_state 2>/dev/null)

  # 关键温度
  SOC="-"; PA="-"; BAT="-"
  for z in /sys/class/thermal/thermal_zone*; do
    t=$(cat $z/type 2>/dev/null)
    case "$t" in
      soc-thmzone)     SOC=$(cat $z/temp 2>/dev/null);;
      pa-thmzone)      PA=$(cat $z/temp 2>/dev/null);;
      battery-thmzone) BAT=$(cat $z/temp 2>/dev/null);;
    esac
  done

  # 供电：电池电压/电流（负=放电）、电量、USB 输入电流上限
  VB=$(cat /sys/class/power_supply/battery/voltage_now 2>/dev/null)
  IB=$(cat /sys/class/power_supply/battery/current_now 2>/dev/null)
  BS=$(cat /sys/class/power_supply/battery/capacity 2>/dev/null)
  IL=$(cat /sys/class/power_supply/usb/current_max 2>/dev/null)
  [ -z "$VB" ] && VB="-"; [ -z "$IB" ] && IB="-"; [ -z "$BS" ] && BS="-"; [ -z "$IL" ] && IL="-"

  # 累积流量（字节），两次采样差分即可算速率
  NT=$(awk '$1=="tether:"{print $2"/"$10}' /proc/net/dev)
  NW=$(awk '$1=="wlan0:"{print $2"/"$10}' /proc/net/dev)

  # Xray 累计 CPU 时间（jiffies，utime+stime）与内存占用
  XPID=$(cat /var/run/xray.pid 2>/dev/null)
  [ -z "$XPID" ] && XPID=$(pidof xray 2>/dev/null)
  if [ -n "$XPID" ] && [ -r /proc/$XPID/stat ]; then
    XC=$(awk '{print $14+$15}' /proc/$XPID/stat 2>/dev/null)
    XM=$(awk '/^VmRSS/{print $2}' /proc/$XPID/status 2>/dev/null)
  else
    XC="-"; XM="-"
  fi

  # D 状态进程数（不可中断等待）与进程总数
  DN=0
  for p in /proc/[0-9]*; do
    [ "$(awk '{print $3}' $p/stat 2>/dev/null)" = "D" ] && DN=$((DN+1))
  done
  PN=$(ls -d /proc/[0-9]* 2>/dev/null | wc -l)

  echo "$TS la=$LA run=$PR blk=$PB D=$DN procs=$PN mem_free=$MF avail=$MA swap=$SF/$ST vbat=$VB ibat=$IB bsoc=$BS ilim=$IL cpu_khz=$F0/$F1 cool=$CO soc=$SOC pa=$PA bat=$BAT teth=$NT wlan=$NW xray_cpu=$XC xray_rss=$XM" >> $LOG

  # 轮转：常态保留 MAXL 行；分区吃紧时收紧到 500 行
  LINES=$(wc -l < $LOG 2>/dev/null)
  LIMIT=$MAXL
  AVAIL=$(df -k /mnt/data 2>/dev/null | awk 'NR==2{print $4}')
  if [ -n "$AVAIL" ] && [ "$AVAIL" -lt "$SOFT" ]; then LIMIT=500; fi
  if [ -n "$LINES" ] && [ "$LINES" -gt "$LIMIT" ]; then
    tail -n $LIMIT $LOG > $LOG.tmp 2>/dev/null && mv $LOG.tmp $LOG
  fi

  sleep 60
done
