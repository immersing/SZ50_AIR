#!/bin/sh

# 嵌入式 209MB 内存路由器专用 Go 运行时优化：
# 降低 GOGC 避免内存囤积，限制软上限 GOMEMLIMIT=25MiB，限制并发核数 GOMAXPROCS=1 防止 CPU 100% 触发硬件看门狗复位。
export GOGC=10
export GOMEMLIMIT=25MiB
export GOMAXPROCS=1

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

while true; do
    check_wifi_and_connman

    if ! pidof admin-gateway >/dev/null 2>&1; then
        chmod +x /home/root/admin-auth/admin-gateway 2>/dev/null
        /home/root/admin-auth/admin-gateway &
        CHILD=$!
        echo "$CHILD" >/var/run/admin-auth.pid
    fi

    sleep 3
done
