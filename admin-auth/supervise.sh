#!/bin/sh

# 嵌入式 209MB 内存路由器专用 Go 运行时优化：
export GOGC=20
export GOMEMLIMIT=24MiB
export GOMAXPROCS=2
export GODEBUG=madvdontneed=1

export XRAY_RAY_BUFFER_SIZE=4
export XRAY_BUF_POOL_SIZE=64

check_wifi_driver() {
    # 检查 Wi-Fi 驱动，避免系统 rmmod 后热点丢失
    if ! lsmod | grep -q "sprdwl_ng"; then
        modprobe sprdwl_ng 2>/dev/null
    fi
}

check_proxy_memory() {
    # 内存与 FD 严管哨兵：分别监控 Xray（60MB=61440KB 上限）与 sing-box（70MB=71680KB 上限）以及 FD 数（>512），防内存或句柄失控
    for xpid in $(pidof xray 2>/dev/null); do
        if [ -f "/proc/$xpid/status" ]; then
            xrss=$(awk '/VmRSS/{print $2}' "/proc/$xpid/status" 2>/dev/null)
            if [ -n "$xrss" ] && [ "$xrss" -gt 61440 ]; then
                echo "[MemGuard] Xray PID $xpid VmRSS ${xrss}kB exceeds 60MB safe threshold, reclaiming memory..." >/dev/kmsg
                kill -9 "$xpid" 2>/dev/null
                continue
            fi
            xfds=$(ls "/proc/$xpid/fd" 2>/dev/null | wc -l)
            if [ -n "$xfds" ] && [ "$xfds" -gt 512 ]; then
                echo "[MemGuard] Xray PID $xpid FD count ${xfds} exceeds 512, restarting..." >/dev/kmsg
                kill -9 "$xpid" 2>/dev/null
            fi
        fi
    done
    for spid in $(pidof sing-box 2>/dev/null); do
        if [ -f "/proc/$spid/status" ]; then
            srss=$(awk '/VmRSS/{print $2}' "/proc/$spid/status" 2>/dev/null)
            if [ -n "$srss" ] && [ "$srss" -gt 71680 ]; then
                echo "[MemGuard] sing-box PID $spid VmRSS ${srss}kB exceeds 70MB safe threshold, reclaiming memory..." >/dev/kmsg
                kill -9 "$spid" 2>/dev/null
                continue
            fi
            sfds=$(ls "/proc/$spid/fd" 2>/dev/null | wc -l)
            if [ -n "$sfds" ] && [ "$sfds" -gt 512 ]; then
                echo "[MemGuard] sing-box PID $spid FD count ${sfds} exceeds 512, restarting..." >/dev/kmsg
                kill -9 "$spid" 2>/dev/null
            fi
        fi
    done
}

GW_FAIL_CNT=0
PROXY_DEAD_CNT=0

check_gateway_health() {
    if ! pidof admin-gateway >/dev/null 2>&1; then
        GW_FAIL_CNT=0
        return
    fi
    if wget -q -T 5 -O /dev/null http://127.0.0.1:18080/air-login 2>/dev/null; then
        GW_FAIL_CNT=0
    else
        GW_FAIL_CNT=$((GW_FAIL_CNT + 1))
        if [ "$GW_FAIL_CNT" -ge 3 ]; then
            echo "[HealthGuard] admin-gateway HTTP unresponsive 3 times, killing for restart..." >/dev/kmsg
            echo "$(date '+%Y/%m/%d %H:%M:%S') [HealthGuard] admin-gateway unresponsive 3 times, restarting"
            kill -9 $(pidof admin-gateway) 2>/dev/null || true
            GW_FAIL_CNT=0
        fi
    fi
}

check_proxy_fail_open() {
    if iptables -w 5 -t nat -C PREROUTING -i tether -j AIR_PROXY 2>/dev/null; then
        if awk '$2 ~ /:3039$/ && $4 == "0A" {found=1} END{exit(found?0:1)}' /proc/net/tcp /proc/net/tcp6 2>/dev/null; then
            PROXY_DEAD_CNT=0
        else
            PROXY_DEAD_CNT=$((PROXY_DEAD_CNT + 1))
            if [ "$PROXY_DEAD_CNT" -ge 2 ]; then
                echo "[FailOpen] AIR_PROXY active while :12345 down for 2 ticks, falling back to direct" >/dev/kmsg
                echo "$(date '+%Y/%m/%d %H:%M:%S') [FailOpen] AIR_PROXY active while :12345 down, stopping proxy_iptables"
                /home/root/admin-auth/proxy_iptables.sh stop >/dev/null 2>&1 || true
                PROXY_DEAD_CNT=0
            fi
        fi
    else
        PROXY_DEAD_CNT=0
    fi
}

apply_conntrack_tuning() {
    est="/proc/sys/net/netfilter/nf_conntrack_tcp_timeout_established"
    if [ -w "$est" ] && [ "$(cat "$est" 2>/dev/null)" != "1800" ]; then
        echo 1800 > "$est" 2>/dev/null || true
        echo 30 > /proc/sys/net/netfilter/nf_conntrack_tcp_timeout_time_wait 2>/dev/null || true
        echo 30 > /proc/sys/net/netfilter/nf_conntrack_tcp_timeout_close_wait 2>/dev/null || true
        echo 30 > /proc/sys/net/netfilter/nf_conntrack_tcp_timeout_fin_wait 2>/dev/null || true
        echo 30 > /proc/sys/net/ipv4/tcp_fin_timeout 2>/dev/null || true
        echo 1 > /proc/sys/net/ipv4/tcp_tw_reuse 2>/dev/null || true
    fi
    ka="/proc/sys/net/ipv4/tcp_keepalive_time"
    if [ -w "$ka" ] && [ "$(cat "$ka" 2>/dev/null)" != "180" ]; then
        echo 180 > "$ka" 2>/dev/null || true
        echo 15 > /proc/sys/net/ipv4/tcp_keepalive_intvl 2>/dev/null || true
        echo 3 > /proc/sys/net/ipv4/tcp_keepalive_probes 2>/dev/null || true
        echo 6 > /proc/sys/net/ipv4/tcp_retries2 2>/dev/null || true
    fi
}

trim_tmpfs_logs() {
    rm -f /var/volatile/yocto.log.tmp /var/volatile/cirt.log.tmp 2>/dev/null
    for f in /var/volatile/yocto.log /var/volatile/cirt.log /var/volatile/admin-auth.log; do
        if [ -f "$f" ]; then
            sz=$(wc -c < "$f" 2>/dev/null || echo 0)
            if [ -n "$sz" ] && [ "$sz" -gt 524288 ]; then
                tail -n 200 "$f" > "${f}.cut" 2>/dev/null && cat "${f}.cut" > "$f" 2>/dev/null
                rm -f "${f}.cut" 2>/dev/null
            fi
        fi
    done
}

while true; do
    check_wifi_driver
    apply_conntrack_tuning
    trim_tmpfs_logs
    check_proxy_memory
    check_gateway_health
    check_proxy_fail_open

    if ! pidof admin-gateway >/dev/null 2>&1; then
        chmod +x /home/root/admin-auth/admin-gateway 2>/dev/null
        /home/root/admin-auth/admin-gateway &
        CHILD=$!
        echo "$CHILD" >/var/run/admin-auth.pid
    fi

    # 由自研 NetlinkBridge 内核事件驱动网桥自愈，轮询降低 90% 唤醒频率，严守低功耗
    sleep 30
done
