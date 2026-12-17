#!/bin/sh
# 全机透明代理 iptables / ip6tables 规则管理 (sing-box v1.13.21 引擎版)
#
# 用法:
#   proxy_iptables.sh start <server_ip> [dns_port] [ipv6_mode] [ipv6_udp_reject] [quic_reject] [udp_strict] [server_ipv6]
#   proxy_iptables.sh stop
#   proxy_iptables.sh status
#
#   server_ip       : 代理节点服务器 IPv4（多个用空格分隔），自动进白名单防路由自环
#   dns_port        : 下游 DNS 劫持目标端口，默认 1054 (sing-box dns-in)
#   ipv6_mode       : "proxy" (IPv6 TCP 经 ip6tables nat REDIRECT 到 12345)
#                     "reject" / "1" (向 tether 下游下发 IPv6 快速拒止链 AIR_PROXY6，逼退 IPv4)
#                     "direct" / "0" (IPv6 原生直通)
#   ipv6_udp_reject : 1 = 在 reject 或 proxy 模式下拒止 IPv6 UDP，防止 IPv6 UDP/QUIC 漏网直连
#   quic_reject     : 1 = 拒止下游 IPv4 UDP 443（QUIC 收口，逼客户端回退 TCP 落进代理）
#   udp_strict      : 1 = 超级严格模式：拒止下游全部 IPv4 UDP（WebRTC / 游戏 / QUIC 一并拦下）
#   server_ipv6     : 代理节点服务器 IPv6（多个用空格分隔），在 ipv6_mode=proxy 时跳过防自环
#
# 注意: 端口 12345 必须与 proxy.go 的 proxyTCPPort 保持一致。
set -eu

ACTION="${1:-status}"
SERVER_IP="${2:-}"
DNS_PORT="${3:-1054}"
RAW_IPV6_MODE="${4:-reject}"
IPV6_UDP_REJECT="${5:-1}"
QUIC_REJECT="${6:-0}"
UDP_STRICT="${7:-0}"
SERVER_IPV6="${8:-}"

case "$RAW_IPV6_MODE" in
  0|direct) IPV6_MODE="direct" ;;
  *)        IPV6_MODE="reject" ;;
esac

# 清理 IPv6 拒止链（幂等）
reset_ipv6_chain() {
  ip6tables -w 10 -t filter -D FORWARD -i tether -j AIR_PROXY6 2>/dev/null || true
  ip6tables -w 10 -t filter -F AIR_PROXY6 2>/dev/null || true
  ip6tables -w 10 -t filter -X AIR_PROXY6 2>/dev/null || true
}

# 清理 IPv6 NAT 透明重定向链（幂等）
reset_ipv6_nat_chain() {
  ip6tables -w 10 -t nat -D PREROUTING -i tether -j AIR_PROXY6_NAT 2>/dev/null || true
  ip6tables -w 10 -t nat -F AIR_PROXY6_NAT 2>/dev/null || true
  ip6tables -w 10 -t nat -X AIR_PROXY6_NAT 2>/dev/null || true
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

    # (1) 单设备代理开关 OFF：保留现有规则不被重载清空，整条链路（含 DNS）直接跳过走原生直连
    iptables -w 10 -t nat -N AIR_PROXY_BYPASS 2>/dev/null || true
    iptables -w 10 -t nat -A AIR_PROXY -j AIR_PROXY_BYPASS

    # (2) DNS 劫持 —— 必须排在私有网段 RETURN 之前
    iptables -w 10 -t nat -A AIR_PROXY -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"
    iptables -w 10 -t nat -A AIR_PROXY -p tcp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"

    # ---- IPv6 单设备免代理链与 DNS 透明劫持（保留 AIR_PROXY6_BYPASS，不清空已写入的免代理 IPv6）----
    ip6tables -w 10 -t nat -N AIR_PROXY6_BYPASS 2>/dev/null || true
    ip6tables -w 10 -t filter -N AIR_PROXY6_BYPASS 2>/dev/null || true
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -j AIR_PROXY6_BYPASS 2>/dev/null; do :; done
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT" 2>/dev/null; do :; done
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p tcp --dport 53 -j REDIRECT --to-ports "$DNS_PORT" 2>/dev/null; do :; done
    ip6tables -w 10 -t filter -D FORWARD -i tether -p udp --dport 53 -j REJECT --reject-with icmp6-port-unreachable 2>/dev/null || true
    ip6tables -w 10 -t filter -D FORWARD -i tether -p tcp --dport 53 -j REJECT --reject-with tcp-reset 2>/dev/null || true
    if [ "$IPV6_MODE" != "direct" ]; then
      ip6tables -w 10 -t nat -I PREROUTING 1 -i tether -j AIR_PROXY6_BYPASS 2>/dev/null || true
      ip6tables -w 10 -t nat -I PREROUTING 2 -i tether -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT" 2>/dev/null || true
      ip6tables -w 10 -t nat -I PREROUTING 3 -i tether -p tcp --dport 53 -j REDIRECT --to-ports "$DNS_PORT" 2>/dev/null || true
    fi

    # (3) 私有 / 本地网段直连（管理后台、局域网 10808、设备互访不受干扰）
    iptables -w 10 -t nat -A AIR_PROXY -d 0.0.0.0/8 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 10.0.0.0/8 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 127.0.0.0/8 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 169.254.0.0/16 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 172.16.0.0/12 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 192.168.0.0/16 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 224.0.0.0/4 -j RETURN
    iptables -w 10 -t nat -A AIR_PROXY -d 240.0.0.0/4 -j RETURN

    # (4) 代理节点服务器 IPv4 白名单，防路由自循环
    if [ -n "$SERVER_IP" ]; then
      for ip in $SERVER_IP; do
        iptables -w 10 -t nat -A AIR_PROXY -d "$ip" -j RETURN
      done
    fi

    # (5) 其余 TCP 全量重定向到 sing-box redirect-in
    iptables -w 10 -t nat -A AIR_PROXY -p tcp -j REDIRECT --to-ports 12345

    # 插入到 tether 入向最前端
    iptables -w 10 -t nat -I PREROUTING 1 -i tether -j AIR_PROXY

    # ---- TCP MSS 钳制（Linux 4.14 xt_TCPMSS 限制 --clamp-mss-to-pmtu 不可用于 INPUT 链，改为 PREROUTING --set-mss 1360 + OUTPUT --clamp-mss-to-pmtu）----
    iptables -w 10 -t mangle -D PREROUTING -i tether -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --set-mss 1360 2>/dev/null || true
    iptables -w 10 -t mangle -I PREROUTING 1 -i tether -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --set-mss 1360 2>/dev/null || true
    iptables -w 10 -t mangle -D OUTPUT -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null || true
    iptables -w 10 -t mangle -I OUTPUT 1 -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null || true

    # 代理上下行吞吐计数链（供速率曲线与日流量统计精准读数，必须使用 RETURN 避免提前放行绕过 INPUT DROP）
    iptables -w 10 -t filter -N AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -F AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -N AIR_CLIENT_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -A AIR_PROXY_STATS -j AIR_CLIENT_PROXY_STATS
    if [ -n "$SERVER_IP" ]; then
      for ip in $SERVER_IP; do
        iptables -w 10 -t filter -A AIR_PROXY_STATS -s "$ip" -j RETURN
        iptables -w 10 -t filter -A AIR_PROXY_STATS -d "$ip" -j RETURN
      done
    fi
    iptables -w 10 -t filter -A AIR_PROXY_STATS -p tcp --sport 12345 -j RETURN
    iptables -w 10 -t filter -A AIR_PROXY_STATS -p tcp --dport 12345 -j RETURN
    iptables -w 10 -t filter -D INPUT -j AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -D OUTPUT -j AIR_PROXY_STATS 2>/dev/null || true
    iptables -w 10 -t filter -I INPUT 1 -j AIR_PROXY_STATS
    iptables -w 10 -t filter -I OUTPUT 1 -j AIR_PROXY_STATS

    # ---- FORWARD 统一策略入口链（先匹配单设备免代理 RETURN，再执行 QUIC 收口 / UDP 严格拒止）----
    iptables -w 10 -t filter -N AIR_PROXY_FWD 2>/dev/null || true
    iptables -w 10 -t filter -D AIR_PROXY_FWD -j AIR_PROXY_QUIC 2>/dev/null || true
    iptables -w 10 -t filter -D AIR_PROXY_FWD -j AIR_PROXY_STRICT 2>/dev/null || true
    iptables -w 10 -t filter -D FORWARD -i tether -j AIR_PROXY_FWD 2>/dev/null || true

    # ---- QUIC 收口（独立开关）----
    reset_quic_chain
    if [ "$QUIC_REJECT" = "1" ]; then
      iptables -w 10 -t filter -N AIR_PROXY_QUIC
      iptables -w 10 -t filter -A AIR_PROXY_QUIC -p udp --dport 443 -j REJECT --reject-with icmp-port-unreachable
      iptables -w 10 -t filter -A AIR_PROXY_FWD -j AIR_PROXY_QUIC
    fi

    # ---- IPv6 策略：reject（快速拒止并回退 IPv4）/ direct（原生直通）----
    reset_ipv6_chain
    reset_ipv6_nat_chain
    if [ "$IPV6_MODE" = "reject" ]; then
      ip6tables -w 10 -t filter -N AIR_PROXY6
      ip6tables -w 10 -t filter -A AIR_PROXY6 -j AIR_PROXY6_BYPASS 2>/dev/null || true
      ip6tables -w 10 -t filter -A AIR_PROXY6 -p tcp -j REJECT --reject-with tcp-reset
      if [ "$IPV6_UDP_REJECT" = "1" ]; then
        ip6tables -w 10 -t filter -A AIR_PROXY6 -p udp -j REJECT --reject-with icmp6-port-unreachable
      fi
      ip6tables -w 10 -t filter -I FORWARD 1 -i tether -j AIR_PROXY6
    fi

    # ---- 超级严格模式（IPv4 UDP 全量拒止）----
    reset_strict_chain
    if [ "$UDP_STRICT" = "1" ]; then
      iptables -w 10 -t filter -N AIR_PROXY_STRICT
      iptables -w 10 -t filter -A AIR_PROXY_STRICT -p udp -j REJECT --reject-with icmp-port-unreachable
      iptables -w 10 -t filter -A AIR_PROXY_FWD -j AIR_PROXY_STRICT
    fi

    iptables -w 10 -t filter -I FORWARD 1 -i tether -j AIR_PROXY_FWD

    echo "AIR_PROXY started: dns=$DNS_PORT ipv6_mode=$IPV6_MODE ipv6udp=$IPV6_UDP_REJECT quic=$QUIC_REJECT udp_strict=$UDP_STRICT"
    ;;

  stop)
    iptables -w 10 -t mangle -D PREROUTING -i tether -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --set-mss 1360 2>/dev/null || true
    iptables -w 10 -t mangle -D OUTPUT -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null || true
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

    ip6tables -w 10 -t filter -D FORWARD -i tether -p udp --dport 53 -j REJECT --reject-with icmp6-port-unreachable 2>/dev/null || true
    ip6tables -w 10 -t filter -D FORWARD -i tether -p tcp --dport 53 -j REJECT --reject-with tcp-reset 2>/dev/null || true
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -j AIR_PROXY6_BYPASS 2>/dev/null; do :; done
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p udp --dport 53 -j REDIRECT --to-ports 1054 2>/dev/null; do :; done
    while ip6tables -w 10 -t nat -D PREROUTING -i tether -p tcp --dport 53 -j REDIRECT --to-ports 1054 2>/dev/null; do :; done
    iptables -w 10 -t filter -D FORWARD -i tether -j AIR_PROXY_FWD 2>/dev/null || true
    iptables -w 10 -t filter -F AIR_PROXY_FWD 2>/dev/null || true
    reset_strict_chain
    reset_quic_chain
    iptables -w 10 -t filter -X AIR_PROXY_FWD 2>/dev/null || true
    reset_ipv6_chain
    reset_ipv6_nat_chain
    ip6tables -w 10 -t nat -F AIR_PROXY6_BYPASS 2>/dev/null || true
    ip6tables -w 10 -t nat -X AIR_PROXY6_BYPASS 2>/dev/null || true
    ip6tables -w 10 -t filter -F AIR_PROXY6_BYPASS 2>/dev/null || true
    ip6tables -w 10 -t filter -X AIR_PROXY6_BYPASS 2>/dev/null || true

    echo "AIR_PROXY stopped successfully"
    ;;

  status)
    if iptables -w 10 -t nat -C PREROUTING -i tether -j AIR_PROXY 2>/dev/null; then
      echo "RUNNING"
    else
      echo "STOPPED"
    fi
    if ip6tables -w 10 -t nat -C PREROUTING -i tether -j AIR_PROXY6_NAT 2>/dev/null; then
      echo "IPV6_MODE:PROXY"
    elif ip6tables -w 10 -t filter -C FORWARD -i tether -j AIR_PROXY6 2>/dev/null; then
      if ip6tables -w 10 -t filter -C AIR_PROXY6 -p udp -j REJECT 2>/dev/null; then
        echo "IPV6_MODE:REJECT_TCP_UDP"
      else
        echo "IPV6_MODE:REJECT_TCP"
      fi
    else
      echo "IPV6_MODE:DIRECT"
    fi
    if iptables -w 10 -t filter -C AIR_PROXY_FWD -j AIR_PROXY_QUIC 2>/dev/null || iptables -w 10 -t filter -C FORWARD -i tether -j AIR_PROXY_QUIC 2>/dev/null; then
      echo "QUIC_REJECT:ON"
    else
      echo "QUIC_REJECT:OFF"
    fi
    if iptables -w 10 -t filter -C AIR_PROXY_FWD -j AIR_PROXY_STRICT 2>/dev/null || iptables -w 10 -t filter -C FORWARD -i tether -j AIR_PROXY_STRICT 2>/dev/null; then
      echo "UDP_STRICT:ON"
    else
      echo "UDP_STRICT:OFF"
    fi
    ;;

  *)
    echo "Usage: $0 {start <server_ip> [dns_port] [ipv6_mode] [ipv6_udp_reject] [quic_reject] [udp_strict] [server_ipv6] | stop | status}"
    exit 1
    ;;

esac
