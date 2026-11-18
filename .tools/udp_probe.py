#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从笔记本强制经 RNDIS 发 UDP 到外网，用于验证下游 UDP 是否被拒止。
用法: python .tools/udp_probe.py <ip> <port> [count]
"""
import re, socket, struct, subprocess, sys, time


def rndis_ifindex():
    """从 ipconfig 里以 192.168.0.200 为锚点向上找 fe80::...%NN，取接口索引。"""
    try:
        out = subprocess.run(['ipconfig'], capture_output=True, text=True,
                             encoding='gbk', errors='replace').stdout
    except Exception:
        return None
    lines = out.split('\n')
    anchor = next((i for i, l in enumerate(lines) if '192.168.0.200' in l), None)
    if anchor is None:
        return None
    for j in range(anchor, max(-1, anchor - 40), -1):
        m = re.search(r'%(\d+)', lines[j])
        if m:
            return int(m.group(1))
    return None


def main():
    dst = sys.argv[1] if len(sys.argv) > 1 else '1.1.1.1'
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 443
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    idx = rndis_ifindex()
    print('RNDIS ifindex = %s' % idx)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if idx:
        s.setsockopt(socket.IPPROTO_IP, 31, struct.pack('!I', idx))  # IP_UNICAST_IF
    s.bind(('192.168.0.200', 0))
    s.settimeout(4)
    sent = 0
    for i in range(count):
        try:
            s.sendto(b'\xc0\x00\x00\x00\x01\x00\x08' + bytes(8) + b'\x00\x00', (dst, port))
            sent += 1
        except Exception as e:
            print('  发包 %d 异常: %s' % (i, e))
            break
        time.sleep(0.12)
    print('已发 %d 个 UDP 包 → %s:%d' % (sent, dst, port))
    try:
        data, addr = s.recvfrom(2048)
        print('  收到响应 %d 字节 from %s（说明没被拦）' % (len(data), addr))
    except socket.timeout:
        print('  无响应（被 REJECT/DROP 或目标不回应；看 iptables 计数区分）')
    except ConnectionResetError as e:
        print('  ICMP 不可达 → 被 REJECT: %s' % e)
    except Exception as e:
        print('  %s: %s' % (type(e).__name__, e))
    finally:
        s.close()


if __name__ == '__main__':
    main()
