#!/bin/sh

# Go 运行时 GC 调优：默认 GOGC=100（堆翻倍才回收），在 209MB 内存的设备上会让
# admin-gateway 与 xray 的 RSS 一路爬高（实测 xray 达 41.7MB）。降到 40 让回收更积极。
# 只影响 GC 频率，不改变任何功能行为。两个程序都从这个父进程继承该变量。
export GOGC=40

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
}

while true; do
    check_wifi_and_connman

    if ! pidof admin-gateway >/dev/null 2>&1; then
        /home/root/admin-auth/admin-gateway &
        CHILD=$!
        echo "$CHILD" >/var/run/admin-auth.pid
    fi

    sleep 3
done
