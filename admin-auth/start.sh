#!/bin/sh
set -eu
ROOT=/home/root/admin-auth

# Ensure sc2355 Wi-Fi driver is loaded
if ! lsmod | grep -q sprdwl_ng; then
    modprobe sprdwl_ng 2>/dev/null || true
fi
(connmanctl disable offline; connmanctl enable wifi; connmanctl enable cellular) </dev/null >/dev/null 2>&1 &

# 209MB RAM 网关协议栈调优：加快断开连接的 conntrack 回收，压低内核 SUnreclaim Slab 占用
for KV in \
    "net/netfilter/nf_conntrack_tcp_timeout_established=1800" \
    "net/netfilter/nf_conntrack_tcp_timeout_time_wait=30" \
    "net/netfilter/nf_conntrack_tcp_timeout_close_wait=30" \
    "net/netfilter/nf_conntrack_tcp_timeout_fin_wait=30" \
    "net/ipv4/tcp_fin_timeout=30" \
    "net/ipv4/tcp_tw_reuse=1" \
    "net/ipv4/tcp_keepalive_time=180" \
    "net/ipv4/tcp_keepalive_intvl=15" \
    "net/ipv4/tcp_keepalive_probes=3" \
    "net/ipv4/tcp_retries2=6" \
    "net/ipv6/icmp/ratelimit=0" \
    "net/core/somaxconn=1024" \
    "net/ipv4/tcp_mtu_probing=1"; do
    P="/proc/sys/${KV%=*}"
    V="${KV#*=}"
    [ -w "$P" ] && echo "$V" > "$P" 2>/dev/null || true
done

# 写入内核常驻唤醒锁，彻底阻止原厂 powerd 自动休眠导致 Wi-Fi 睡死断连
[ -w /sys/power/wake_lock ] && echo "sz50_always_on" > /sys/power/wake_lock 2>/dev/null || true

MANAGED_PORTS=80,8080,7681,9998,5555,18080,18081,17681,19998,1053,1054,12345,10808
# Filter originals even if redirection or the authentication process fails.
for FW in iptables ip6tables; do
    for PORT in 80 8080 7681 9998 5555; do
        $FW -C INPUT ! -i lo -p tcp --dport "$PORT" -j DROP 2>/dev/null ||
            $FW -I INPUT 1 ! -i lo -p tcp --dport "$PORT" -j DROP
    done
    # 透明代理、局域网混合代理与 DNS 入口仅允许本地回环与内网网桥 tether 访问（使用独立链兼容 iptables 1.6.2 单 -i 限制）
    $FW -N AIR_PORT_GUARD 2>/dev/null || true
    $FW -F AIR_PORT_GUARD
    $FW -A AIR_PORT_GUARD -i lo -j RETURN
    $FW -A AIR_PORT_GUARD -i tether -j RETURN
    for PORT in 12345 10808 1054 1053; do
        $FW -A AIR_PORT_GUARD -p tcp --dport "$PORT" -j DROP
    done
    for PORT in 1053 1054 10808; do
        $FW -A AIR_PORT_GUARD -p udp --dport "$PORT" -j DROP
    done
    $FW -D INPUT -j AIR_PORT_GUARD 2>/dev/null || true
    $FW -I INPUT 1 -j AIR_PORT_GUARD
    # 使用独立子链 AIR_WAN_GUARD 收口蜂窝外网封堵规则，消除热升级残留重复规则并保留 -i sipa_eth+ 检测特征
    $FW -w 5 -t mangle -N AIR_WAN_GUARD 2>/dev/null || true
    $FW -w 5 -t mangle -F AIR_WAN_GUARD
    $FW -w 5 -t mangle -A AIR_WAN_GUARD -p tcp -m addrtype --dst-type LOCAL -m multiport --dports "$MANAGED_PORTS" -j DROP
    $FW -w 5 -t mangle -A AIR_WAN_GUARD -p udp -m addrtype --dst-type LOCAL -m multiport --dports 1053,1054,10808 -j DROP
    while $FW -w 5 -t mangle -D PREROUTING -i sipa_eth+ -j AIR_WAN_GUARD 2>/dev/null; do :; done
    $FW -w 5 -t mangle -I PREROUTING 1 -i sipa_eth+ -j AIR_WAN_GUARD
    # 清理历史直接挂在 PREROUTING 的旧规则（含不含 1053 两代）
    for OLD_PORTS in "$MANAGED_PORTS" "80,8080,7681,9998,5555,18080,18081,17681,19998,1054,12345,10808"; do
        $FW -w 5 -t mangle -D PREROUTING -i sipa_eth+ -p tcp -m addrtype --dst-type LOCAL -m multiport --dports "$OLD_PORTS" -j DROP 2>/dev/null || true
    done
    for OLD_UDP in "1053,1054,10808" "1054,10808"; do
        $FW -w 5 -t mangle -D PREROUTING -i sipa_eth+ -p udp -m addrtype --dst-type LOCAL -m multiport --dports "$OLD_UDP" -j DROP 2>/dev/null || true
    done
    for PAIR in 80:18080 8080:18081 7681:17681 9998:19998; do
        PORT=${PAIR%:*}
        TARGET=${PAIR#*:}
        $FW -t nat -C PREROUTING -m addrtype --dst-type LOCAL -p tcp --dport "$PORT" -j REDIRECT --to-ports "$TARGET" 2>/dev/null ||
            $FW -t nat -I PREROUTING 1 -m addrtype --dst-type LOCAL -p tcp --dport "$PORT" -j REDIRECT --to-ports "$TARGET"
    done
    # TCPMSS 钳制：自适应 PMTU 避免大包分片超时
    $FW -t mangle -C FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null ||
        $FW -t mangle -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
done

if ps | grep -q "[s]upervise\.sh"; then
    exit 0
fi
nohup /bin/sh "$ROOT/supervise.sh" >/var/volatile/admin-auth.log 2>&1 </dev/null &
echo $! >/var/run/admin-auth-supervisor.pid
