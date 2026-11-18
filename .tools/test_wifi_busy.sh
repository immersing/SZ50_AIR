#!/bin/bash
# 验证「扫描持锁期间，Wi-Fi 开关请求被快速拒绝（503 设备正忙）而不是无限排队」
# 说明：扫描约 5.7 秒，本脚本在扫描开始 1.2 秒后发开关请求 —— 该请求完整落在扫描窗口内。
# 安全性：enable=true 是幂等操作（Wi-Fi 本来就是开的），不改变设备状态。
cd /c/Users/19835/Desktop/SZ50_AIR_远程工具 || exit 1
ADB="./原始工具/SZ50_AIR一键破解/adb.exe"
P=$(MSYS_NO_PATHCONV=1 $ADB shell "sed -n 's/.*\"password\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p' /home/root/admin-auth/credentials.json" | tr -d '\r')
BASE="http://127.0.0.1:18890"

echo "[$(date +%T)] 1) 后台启动强制扫描（占住服务端锁 ~5.7s）"
curl -s -m 120 -u "admin:$P" "$BASE/air-api/wifi/radar?force=1" -o /tmp/r3.json \
     -w "[$(date +%T)] radar http=%{http_code} 耗时=%{time_total}s\n" &
RPID=$!

sleep 1.2

echo "[$(date +%T)] 2) 扫描进行中，发起 Wi-Fi 开关请求"
curl -s -m 60 -u "admin:$P" -H 'Content-Type: application/json' -d '{"enable":true}' -o /tmp/p3.json \
     -w "[$(date +%T)] wifi/power http=%{http_code} 耗时=%{time_total}s\n" "$BASE/air-api/wifi/power"
echo "    响应体: $(cat /tmp/p3.json)"

wait $RPID
echo "[$(date +%T)] 完成"
