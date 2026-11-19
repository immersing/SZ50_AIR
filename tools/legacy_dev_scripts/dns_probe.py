#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DNS 探测：向设备 dokodemo DNS 入站查指定域名，打印 rcode / A 记录 / AAAA / TXT 与耗时。
用法: python .tools/dns_probe.py [port]
"""
import socket, struct, sys, time

DST = '192.168.0.1'
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 15353


def build(domain, qtype=1, tid=0x1234):
    q = b''.join(bytes([len(p)]) + p.encode() for p in domain.split('.')) + b'\x00'
    return struct.pack('!HHHHHH', tid, 0x0100, 1, 0, 0, 0) + q + struct.pack('!HH', qtype, 1)


def parse(data):
    if len(data) < 12:
        return -1, [], []
    _, flags, qd, an, _, _ = struct.unpack('!HHHHHH', data[:12])
    rcode = flags & 0xF
    p = 12
    for _ in range(qd):
        if data[p] & 0xC0 == 0xC0:
            p += 2
        else:
            while data[p] != 0:
                p += data[p] + 1
            p += 1
        p += 4
    ips, txts = [], []
    for _ in range(an):
        if data[p] & 0xC0 == 0xC0:
            p += 2
        else:
            while data[p] != 0:
                p += data[p] + 1
            p += 1
        rtype, _, _, rdlen = struct.unpack('!HHIH', data[p:p + 10])
        p += 10
        rdata = data[p:p + rdlen]
        if rtype == 1 and rdlen == 4:
            ips.append(socket.inet_ntoa(rdata))
        elif rtype == 16:
            i = 0
            while i < len(rdata):
                ln = rdata[i]
                txts.append(rdata[i + 1:i + 1 + ln].decode('utf-8', 'replace'))
                i += 1 + ln
        p += rdlen
    return rcode, ips, txts


def query(domain, qtype=1, rounds=1):
    for i in range(rounds):
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.settimeout(10)
        u.bind(('192.168.0.200', 0))
        t0 = time.time()
        try:
            u.sendto(build(domain, qtype, 0x1234 + i), (DST, PORT))
            data, _ = u.recvfrom(8192)
            dt = (time.time() - t0) * 1000
            rcode, ips, txts = parse(data)
            if ips:
                body = ','.join(ips[:5])
            elif txts:
                body = '|'.join(txts)[:130]
            else:
                body = 'NO-ANSWER'
            print('  %-32s %6.0f ms  rcode=%d  %s' % (domain, dt, rcode, body))
        except Exception as e:
            print('  %-32s FAIL %s' % (domain, type(e).__name__))
        finally:
            u.close()
        time.sleep(0.2)


print('--- 国内域名 ---')
for d in ['www.baidu.com', 'www.taobao.com', 'www.bilibili.com', 'www.qq.com']:
    query(d, rounds=2)
print('--- 国外域名 ---')
for d in ['www.google.com', 'www.cloudflare.com', 'github.com']:
    query(d, rounds=2)
print('--- TXT 查询（非 IP 查询是否被拒）---')
query('o-o.myaddr.l.google.com', qtype=16, rounds=2)
