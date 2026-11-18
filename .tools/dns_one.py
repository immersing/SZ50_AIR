#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快速查指定域名的 A 记录（经设备透明劫持）。用法: python .tools/dns_one.py <port> <domain>..."""
import socket, struct, sys, time

DST = '192.168.0.1'
PORT = int(sys.argv[1])
DOMAINS = sys.argv[2:]


def build(domain, tid=0x2222):
    q = b''.join(bytes([len(p)]) + p.encode() for p in domain.split('.')) + b'\x00'
    return struct.pack('!HHHHHH', tid, 0x0100, 1, 0, 0, 0) + q + struct.pack('!HH', 1, 1)


def parse_ips(data):
    if len(data) < 12:
        return -1, []
    _, flags, qd, an, _, _ = struct.unpack('!HHHHHH', data[:12])
    p = 12
    for _ in range(qd):
        while data[p] != 0:
            p += data[p] + 1
        p += 5
    ips = []
    for _ in range(an):
        if data[p] & 0xC0 == 0xC0:
            p += 2
        else:
            while data[p] != 0:
                p += data[p] + 1
            p += 1
        rt, _, _, rl = struct.unpack('!HHIH', data[p:p + 10])
        p += 10
        if rt == 1 and rl == 4:
            ips.append(socket.inet_ntoa(data[p:p + 4]))
        p += rl
    return flags & 0xF, ips


for d in DOMAINS:
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.settimeout(9)
    u.bind(('192.168.0.200', 0))
    t0 = time.time()
    try:
        u.sendto(build(d), (DST, PORT))
        data, _ = u.recvfrom(4096)
        rc, ips = parse_ips(data)
        print('  %-20s %5.0f ms  rcode=%d  %s' % (d, (time.time() - t0) * 1000, rc, ','.join(ips[:4]) or 'NO-ANSWER'))
    except Exception as e:
        print('  %-20s FAIL %s' % (d, type(e).__name__))
    finally:
        u.close()
