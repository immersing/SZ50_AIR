#!/bin/sh

# 嵌入式 209MB 内存路由器专用 Go 运行时优化：
# 限制软上限 GOMEMLIMIT=20MiB，适配 300Mbps 极速吞吐，强制归还物理页 GODEBUG=madvdontneed=1，严控在 38MB 以下。
export GOGC=10
export GOMEMLIMIT=20MiB
export GOMAXPROCS=1
export GODEBUG=madvdontneed=1
export xray.ray.buffer.size=4
export XRAY_RAY_BUFFER_SIZE=4
export xray.buf.pool.size=64
export XRAY_BUF_POOL_SIZE=64

check_wifi_and_connman() {
    # 1. 检查 Wi-Fi 驱动，避免系统 rmmod 后热点丢失
    if ! lsmod | grep -q "sprdwl_ng"; then
        modprobe sprdwl_ng 2>/dev/null
        sleep 1
    fi

    # 2. 检查 connmand 守护进程，如果挂掉自动重启
    if ! pidof connmand >/dev/null 2>&1; then
        /usr/sbin/connmand 2>/dev/null &
    fi

    # 3. 核心网桥自愈守护：仅在 Wi-Fi 热点广播中（hostapd 存活）时确保 wlan0 桥接到 tether
    # 用户在后台关闭 Wi-Fi 时（hostapd 停止），本守护完全静默，绝不干涉用户的关闭意图
    if pidof hostapd >/dev/null 2>&1 && ifconfig wlan0 >/dev/null 2>&1; then
        if ! brctl show tether 2>/dev/null | grep -q "wlan0"; then
            brctl addif tether wlan0 2>/dev/null
        fi
    fi

    # 4. USB 网卡与以太网桥全自动自愈：usb0 / sipa_usb0 只要存在且未被桥接，秒级自动接入 tether
    for udev in usb0 sipa_usb0; do
        if ifconfig "$udev" >/dev/null 2>&1; then
            if ! brctl show tether 2>/dev/null | grep -q "$udev"; then
                brctl addif tether "$udev" 2>/dev/null
                connmanctl enable gadget 2>/dev/null || true
                connmanctl tether gadget on 2>/dev/null || true
            fi
        fi
    done
}

check_proxy_memory() {
    # 内存严管哨兵：严防 Xray 内存飙升 (留有缓冲，超过 40MB 时自动回收: 40 * 1024 = 40960 KB)
    for xpid in $(pidof xray 2>/dev/null); do
        if [ -f "/proc/$xpid/status" ]; then
            xrss=$(awk '/VmRSS/{print $2}' "/proc/$xpid/status" 2>/dev/null)
            if [ -n "$xrss" ] && [ "$xrss" -gt 40960 ]; then
                echo "[MemGuard] Xray PID $xpid VmRSS ${xrss}kB exceeds threshold, reclaiming memory..." >/dev/kmsg
                kill -9 "$xpid" 2>/dev/null
            fi
        fi
    done
}

while true; do
    check_wifi_and_connman
    check_proxy_memory

    if ! pidof admin-gateway >/dev/null 2>&1; then
        chmod +x /home/root/admin-auth/admin-gateway 2>/dev/null
        /home/root/admin-auth/admin-gateway &
        CHILD=$!
        echo "$CHILD" >/var/run/admin-auth.pid
    fi

    sleep 3
done
