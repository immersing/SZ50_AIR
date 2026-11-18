#!/bin/sh
# 全机透明代理 iptables / ip6tables 规则管理
#
# 用法:
#   proxy_iptables.sh start <server_ip> [dns_port] [ipv6_reject] [ipv6_udp_reject] [quic_reject]
#   proxy_iptables.sh stop
#   proxy_iptables.sh status
#
#   server_ip       : 代理节点服务器 IP（多个用空格分隔），自动进白名单防路由自环
#   dns_port        : 下游 DNS 劫持目标端口，默认 1054
#                     Xray `dns-in` 监听口 —— 国内中立 DNS 223.5.5.5 直连解析。
#                     不经代理隧道：实测本节点 VLESS + xtls-rprx-vision 不承载 UDP 转发。
#   ipv6_reject     : 1 = 向 tether 下游下发 IPv6 快速拒止链 AIR_PROXY6（触发 Happy Eyeballs 回退 IPv4）
#                     仅全局代理模式使用；智能分流模式保留 IPv6 直通
#   ipv6_udp_reject : 1 = 该链同时拒止 UDP（默认；置 0 则只拒 TCP，放行 IPv6 QUIC 直连）
#   quic_reject     : 1 = 拒止下游 UDP 443（QUIC 收口，逼客户端回退 TCP 落进代理）
#   udp_strict      : 1 = 超级严格模式：拒止下游全部 UDP（WebRTC / 游戏 / QUIC 一并拦下）
#                     不影响局域网 DHCP、本地 DNS 解析（已被劫持到 1054）与设备管理页
#
# 注意: 端口 12345 必须与 proxy.go 的 proxyTCPPort 保持一致。
set -eu

ACTION="${1:-status}"
SERVER_IP="${2:-}"
DNS_PORT="${3:-1054}"
IPV6_REJECT="${4:-0}"
IPV6_UDP_REJECT="${5:-1}"
QUIC_REJECT="${6:-0}"
UDP_STRICT="${7:-0}"

# 清理 IPv6 拒止链（幂等）
reset_ipv6_chain() {
  ip6tables -w 10 -t filter -D FORWARD -i tether -j AIR_PROXY6 2>/dev/null || true
  ip6tables -w 10 -t filter -F AIR_PROXY6 2>/dev/null || true
  ip6tables -w 10 -t filter -X AIR_PROXY6 2>/dev/null || true
}

# 清理 QUIC 收口链（幂等）
reset_quic_chain() {
  iptables -w 10 -t filter -D FORWARD -i tether -j AIR_PROXY_QUIC 2>/dev/null || true
  iptables -w 10 -t filter -F AIR_PROXY_QUIC 2>/dev/null || true
  iptables -w 10 -t filter -X AIR_PROXY_QUIC 2>/dev/null || true
}

# 清理超级严格链（幂等）
reset_strict_chain() {
  iptables -w 10 -t filter -D FORWARD -i tether -j AIR_PROXY_STRICT 2>/dev/null || true
  iptables -w 10 -t filter -F AIR_PROXY_STRICT 2>/dev/null || true
  iptables -w 10 -t filter -X AIR_PROXY_STRICT 2>/dev/null || true
}

case "$ACTION" in
  start)
    # ---- IPv4 透明重定向 ----
    iptables -w 10 -t nat -D PREROUTING -i tether -j AIR_PROXY 2>/dev/null || true
    iptables -w 10 -t nat -F AIR_PROXY 2>/dev/null || true
    iptables -w 10 -t nat -X AIR_PROXY 2>/dev/null || true

    iptables -w 10 -t nat -N AIR_PROXY

    # (1) 单设备代理开关 OFF：整条链路（含 DNS）直接跳过，走原生直连
    iptables -w 10 -t nat -N AIR_PROXY_BYPASS 2>/dev/null || iptables -w 10 -t nat -F AIR_PROXY_BYPASS
    iptables -w 10 -t nat -A AIR_PROXY -j AIR_PROXY_BYPASS

    # (2) DNS 劫持 —— 必须排在私有网段 RETURN 之前。
    #     下游经 RA/DHCP 拿到的 DNS 就是网关自身地址 192.168.0.1（私网地址），
    #     若本规则排在私网白名单之后会被 RETURN 放行，劫持永远不命中（实测 dpt:53 计数恒为 0）。
    iptables -w 10 -t nat -A AIR_PROXY -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"
    iptables -w 10 -t nat -A AIR_PROXY -p tcp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"

    # ---- IPv6 DNS 快速拒止 —— 彻底清除错误的 nat REDIRECT，改用 0.01ms 快速拒绝 ----
    # 绝不能在 ip6tables 做 53 端口 REDIRECT 到 1054：Linux 内核对 UDP IPv6 REDIRECT 的源地址反向 NAT
    # 存在严重缺陷，客户端收不到回包必卡 2 秒超时！
    # 改为在 FORWARD 链直接 REJECT：当下游客户端向蜂窝残留的失效 IPv6 DNS 发包时，
    # 路由器在 0.01 毫秒内秒回 ICMPv6 port-unreachable，迫使客户端立即无缝使用 IPv4 192.168.0.1 DNS，彻底抹平 2 秒超时！
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT" 2>/dev/null; do :; done
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p tcp --dport 53 -j REDIRECT --to-ports "$DNS_PORT" 2>/dev/null; do :; done
    ip6tables -w 10 -t filter -D FORWARD -i tether -p udp --dport 53 -j REJECT --reject-with icmp6-port-unreachable 2>/dev/null || true
    ip6tables -w 10 -t filter -D FORWARD -i tether -p tcp --dport 53 -j REJECT --reject-with tcp-reset 2>/dev/null || true
    ip6tables -w 10 -t filter -I FORWARD 1 -i tether -p udp --dport 53 -j REJECT --reject-with icmp6-port-unreachable
    ip6tables -w 10 -t filter -I FORWARD 2 -i tether -p tcp --dport 53 -j REJECT --reject-with tcp-reset

    # (3) 私有 / 本地网段直连（管理后台、设备互访不受干扰）
    iptables -w 10 -t nat -A AIR_PROXY -d 0.0.0.0/8 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 10.0.0.0/8 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 127.0.0.0/8 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 169.254.0.0/16 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 172.16.0.0/12 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 192.168.0.0/16 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 224.0.0.0/4 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 240.0.0.0/4 -j RETURN

    # (4) 代理节点服务器 IP 白名单，让代理自身出站直达服务器，杜绝路由自循环
    if [ -n "$SERVER_IP" ]; then
      for ip in $SERVER_IP; do
        iptables -w 10 -t nat -A AIR_PROXY -d "$ip" -j RETURN
      done
    fi

    # (5) 其余 TCP 全量重定向到代理核心
    iptables -w 10 -t nat -A AIR_PROXY -p tcp -j REDIRECT --to-ports 12345

    # 插入到 tether 入向的最前端
    iptables -w 10 -t nat -I PREROUTING 1 -i tether -j AIR_PROXY

    # 代理上下行吞吐计数链
    iptables -w 10 -t filter -N AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -F AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -N AIR_CLIENT_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -F AIR_CLIENT_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -A AIR_PROXY_STATS -j AIR_CLIENT_PROXY_STATS
    if [ -n "$SERVER_IP" ]; then
      for ip in $SERVER_IP; do
        iptables -w 10 -t filter -A AIR_PROXY_STATS -s "$ip" -j ACCEPT
        iptables -w 10 -t filter -A AIR_PROXY_STATS -d "$ip" -j ACCEPT
      done
    fi
    iptables -w 10 -t filter -A AIR_PROXY_STATS -p tcp --sport 12345 -j ACCEPT
    iptables -w 10 -t filter -A AIR_PROXY_STATS -p tcp --dport 12345 -j ACCEPT
    iptables -w 10 -t filter -D INPUT -j AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -D OUTPUT -j AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -I INPUT 1 -j AIR_PROXY_STATS
    iptables -w 10 -t filter -I OUTPUT 1 -j AIR_PROXY_STATS

    # ---- QUIC 收口（独立开关）----
    # 拒止下游 UDP 443，客户端收到 ICMP 不可达后立刻回退 TCP 443 落进代理；
    # 代价是国内外站点的 HTTP/3 一并回退（国内 CDN 的 TCP 同样快，通常无感）。
    reset_quic_chain
    if [ "$QUIC_REJECT" = "1" ]; then
      iptables -w 10 -t filter -N AIR_PROXY_QUIC
      iptables -w 10 -t filter -A AIR_PROXY_QUIC -p udp --dport 443 -j REJECT --reject-with icmp-port-unreachable
      iptables -w 10 -t filter -I FORWARD 1 -i tether -j AIR_PROXY_QUIC
    fi

    # ---- IPv6 策略（独立开关）----
    # 智能分流模式: 下游 IPv6 保持原生直通（国内低延迟、高带宽）
    # 全局代理模式: 拒止下游 IPv6，迫使客户端 Happy Eyeballs 回退 IPv4 走代理，
    #               否则现代客户端会 100% 优先 IPv6 原生直连，造成"假全局"与真实 IP 泄露
    reset_ipv6_chain
    if [ "$IPV6_REJECT" = "1" ]; then
      ip6tables -w 10 -t filter -N AIR_PROXY6
      # 必须放行发往运营商/公网的 IPv6 DNS 查询（UDP 53），
      # 避免双栈客户端（Win/iOS/Android）首选运营商分配的 IPv6 DNS 时遭遇几秒的不可达重试卡顿；
      # 客户端拿到 IP 后发起 TCP 连接，会被随后的 TCP RST 瞬时（<20ms）逼退到 IPv4 走代理隧道。
      ip6tables -w 10 -t filter -A AIR_PROXY6 -p udp --dport 53 -j ACCEPT
      ip6tables -w 10 -t filter -A AIR_PROXY6 -p udp --sport 53 -j ACCEPT
      ip6tables -w 10 -t filter -A AIR_PROXY6 -p tcp -j REJECT --reject-with tcp-reset
      if [ "$IPV6_UDP_REJECT" = "1" ]; then
        ip6tables -w 10 -t filter -A AIR_PROXY6 -p udp -j REJECT --reject-with icmp6-port-unreachable
      fi
      ip6tables -w 10 -t filter -I FORWARD 1 -i tether -j AIR_PROXY6
    fi


    # ---- 超级严格模式（独立开关）----
    # 拒止下游全部 UDP（WebRTC / 联机游戏 / QUIC 一起拦）。
    # 不影响：局域网 DHCP（二层广播，走 INPUT）、DNS（已被 nat 劫持到本地 1054，不经 FORWARD）、
    #         下游访问设备自身管理页（走 INPUT）、桥内二层互访。
    reset_strict_chain
    if [ "$UDP_STRICT" = "1" ]; then
      iptables -w 10 -t filter -N AIR_PROXY_STRICT
      iptables -w 10 -t filter -A AIR_PROXY_STRICT -p udp -j REJECT --reject-with icmp-port-unreachable
      iptables -w 10 -t filter -I FORWARD 1 -i tether -j AIR_PROXY_STRICT
    fi

    echo "AIR_PROXY started: dns=$DNS_PORT ipv6=$IPV6_REJECT ipv6udp=$IPV6_UDP_REJECT quic=$QUIC_REJECT udp_strict=$UDP_STRICT"
    ;;

  stop)
    # ---- IPv4 ----
    iptables -w 10 -t nat -D PREROUTING -i tether -j AIR_PROXY 2>/dev/null || true
    iptables -w 10 -t nat -F AIR_PROXY_BYPASS 2>/dev/null || true
    iptables -w 10 -t nat -X AIR_PROXY_BYPASS 2>/dev/null || true
    iptables -w 10 -t nat -F AIR_PROXY 2>/dev/null || true
    iptables -w 10 -t nat -X AIR_PROXY 2>/dev/null || true

    iptables -w 10 -t filter -D INPUT -j AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -D OUTPUT -j AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -F AIR_CLIENT_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -X AIR_CLIENT_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -F AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -X AIR_PROXY_STATS 2>/dev/null || true

    # ---- QUIC 收口 / IPv6 拒止 / IPv6 DNS ----
    ip6tables -w 10 -t filter -D FORWARD -i tether -p udp --dport 53 -j REJECT --reject-with icmp6-port-unreachable 2>/dev/null || true
    ip6tables -w 10 -t filter -D FORWARD -i tether -p tcp --dport 53 -j REJECT --reject-with tcp-reset 2>/dev/null || true
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p udp --dport 53 -j REDIRECT --to-ports 1054 2>/dev/null; do :; done
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p tcp --dport 53 -j REDIRECT --to-ports 1054 2>/dev/null; do :; done
    reset_strict_chain
    reset_quic_chain
    reset_ipv6_chain

    echo "AIR_PROXY stopped successfully"
    ;;

  status)
    if iptables -w 10 -t nat -C PREROUTING -i tether -j AIR_PROXY 2>/dev/null; then
      echo "RUNNING"
    else
      echo "STOPPED"
    fi
    if ip6tables -w 10 -t filter -C FORWARD -i tether -j AIR_PROXY6 2>/dev/null; then
      if ip6tables -w 10 -t filter -C AIR_PROXY6 -p udp -j REJECT 2>/dev/null; then
        echo "IPV6_REJECT:TCP+UDP"
      else
        echo "IPV6_REJECT:TCP"
      fi
    else
      echo "IPV6_PASSTHROUGH"
    fi
    if iptables -w 10 -t filter -C FORWARD -i tether -j AIR_PROXY_QUIC 2>/dev/null; then
      echo "QUIC_REJECT:ON"
    else
      echo "QUIC_REJECT:OFF"
    fi

    if iptables -w 10 -t filter -C FORWARD -i tether -j AIR_PROXY_STRICT 2>/dev/null; then
      echo "UDP_STRICT:ON"
    else
      echo "UDP_STRICT:OFF"
    fi
    ;;

  *)
    echo "Usage: $0 {start <server_ip> [dns_port] [ipv6_reject] [ipv6_udp_reject] [quic_reject] [udp_strict] | stop | status}"
    exit 1
    ;;

esac
