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
    ic6="/proc/sys/net/ipv6/icmp/ratelimit"
    if [ -w "$ic6" ] && [ "$(cat "$ic6" 2>/dev/null)" != "0" ]; then
        echo 0 > "$ic6" 2>/dev/null || true
    fi
    smax="/proc/sys/net/core/somaxconn"
    if [ -w "$smax" ] && [ "$(cat "$smax" 2>/dev/null)" != "1024" ]; then
        echo 1024 > "$smax" 2>/dev/null || true
    fi
    mtup="/proc/sys/net/ipv4/tcp_mtu_probing"
    if [ -w "$mtup" ] && [ "$(cat "$mtup" 2>/dev/null)" != "1" ]; then
        echo 1 > "$mtup" 2>/dev/null || true
    fi
    if [ -w /sys/power/wake_lock ] && ! grep -qw "sz50_always_on" /sys/power/wake_lock 2>/dev/null; then
        echo "sz50_always_on" > /sys/power/wake_lock 2>/dev/null || true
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

sync_local_dns_redirect() {
    # 网关内置高并发本省 DNS (1053=0x041D) 在线时，在 IPv4/IPv6 PREROUTING 接管下游 :53 查询，
    # 彻底替代原厂单线程丢包 connmand :53（开启代理时排在 AIR_PROXY / ip6tables PREROUTING 1054 之后；掉线自动 Fail-Open 摘除）
    if awk '$2 ~ /:(041D|041d)$/ {found=1} END{exit(found?0:1)}' /proc/net/udp /proc/net/udp6 2>/dev/null; then
        for FW in iptables ip6tables; do
            $FW -w 5 -t nat -N AIR_LOCAL_DNS 2>/dev/null || true
            $FW -w 5 -t nat -C AIR_LOCAL_DNS -p udp --dport 53 -j REDIRECT --to-ports 1053 2>/dev/null || {
                $FW -w 5 -t nat -F AIR_LOCAL_DNS 2>/dev/null || true
                $FW -w 5 -t nat -A AIR_LOCAL_DNS -p udp --dport 53 -j REDIRECT --to-ports 1053 2>/dev/null || true
                $FW -w 5 -t nat -A AIR_LOCAL_DNS -p tcp --dport 53 -j REDIRECT --to-ports 1053 2>/dev/null || true
            }
        done
        iptables -w 5 -t nat -C PREROUTING -i tether -m addrtype --dst-type LOCAL -p udp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null ||
            iptables -w 5 -t nat -A PREROUTING -i tether -m addrtype --dst-type LOCAL -p udp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
        iptables -w 5 -t nat -C PREROUTING -i tether -m addrtype --dst-type LOCAL -p tcp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null ||
            iptables -w 5 -t nat -A PREROUTING -i tether -m addrtype --dst-type LOCAL -p tcp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
        # 关代理时下游终端若向公网/链路本地 IPv6 DNS 发起查询，也统一重定向至本机双栈 :1053
        ip6tables -w 5 -t nat -C PREROUTING -i tether -p udp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null ||
            ip6tables -w 5 -t nat -A PREROUTING -i tether -p udp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
        ip6tables -w 5 -t nat -C PREROUTING -i tether -p tcp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null ||
            ip6tables -w 5 -t nat -A PREROUTING -i tether -p tcp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
    else
        iptables -w 5 -t nat -D PREROUTING -i tether -m addrtype --dst-type LOCAL -p udp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
        iptables -w 5 -t nat -D PREROUTING -i tether -m addrtype --dst-type LOCAL -p tcp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
        ip6tables -w 5 -t nat -D PREROUTING -i tether -p udp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
        ip6tables -w 5 -t nat -D PREROUTING -i tether -p tcp --dport 53 -j AIR_LOCAL_DNS 2>/dev/null || true
    fi
}

while true; do
    check_wifi_driver
    apply_conntrack_tuning
    trim_tmpfs_logs
    check_proxy_memory
    check_gateway_health
    check_proxy_fail_open
    sync_local_dns_redirect

    if ! pidof admin-gateway >/dev/null 2>&1; then
        chmod +x /home/root/admin-auth/admin-gateway 2>/dev/null
        /home/root/admin-auth/admin-gateway &
        CHILD=$!
        echo "$CHILD" >/var/run/admin-auth.pid
        sleep 2
        sync_local_dns_redirect
    fi

    # 由自研 NetlinkBridge 内核事件驱动网桥自愈，轮询降低 90% 唤醒频率，严守低功耗
    sleep 30
done
