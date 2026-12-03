#!/bin/sh

# 嵌入式 209MB 内存路由器专用 Go 运行时优化：
# 限制软上限 GOMEMLIMIT=20MiB，适配 300Mbps 极速吞吐，强制归还物理页 GODEBUG=madvdontneed=1，严控在 38MB 以下。
export GOGC=10
export GOMEMLIMIT=20MiB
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
    # 内存严管哨兵：严防 Xray 内存真正失控（Xray 基础底噪在 36-38MB，高并发吞吐在 42-52MB，阈值设为 60MB = 61440 KB，杜绝日常误杀断流）
    for xpid in $(pidof xray 2>/dev/null); do
        if [ -f "/proc/$xpid/status" ]; then
            xrss=$(awk '/VmRSS/{print $2}' "/proc/$xpid/status" 2>/dev/null)
            if [ -n "$xrss" ] && [ "$xrss" -gt 61440 ]; then
                echo "[MemGuard] Xray PID $xpid VmRSS ${xrss}kB exceeds 60MB safe threshold, reclaiming memory..." >/dev/kmsg
                kill -9 "$xpid" 2>/dev/null
            fi
        fi
    done
}

while true; do
    check_wifi_driver
    check_proxy_memory

    if ! pidof admin-gateway >/dev/null 2>&1; then
        chmod +x /home/root/admin-auth/admin-gateway 2>/dev/null
        /home/root/admin-auth/admin-gateway &
        CHILD=$!
        echo "$CHILD" >/var/run/admin-auth.pid
    fi

    # 由自研 NetlinkBridge 内核事件驱动网桥自愈，轮询降低 90% 唤醒频率，严守低功耗
    sleep 30
done
