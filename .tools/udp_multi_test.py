#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多目标 / 多轮次 UDP 稳定性测试：经 RNDIS 向设备 dokodemo UDP 入站打 DNS 查询。"""
import socket, struct, sys, time

DST = '192.168.0.1'
PROXY_TARGETS = [
    (15353, '1.1.1.1 (Cloudflare)', 5),
    (15355, '8.8.8.8 (Google)', 5),
    (15356, '9.9.9.9 (Quad9)', 5),
    (15357, '208.67.222.222 (OpenDNS)', 5),
]
DIRECT_TARGETS = [(15358, '1.1.1.1 direct 对照', 1)]


def dns_query(domain='example.com'):
    q = b''.join(bytes([len(p)]) + p.encode() for p in domain.split('.')) + b'\x00'
    return b'\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00' + q + struct.pack('!HH', 1, 1)


def one(port, label, rounds=5, timeout=8):
    q = dns_query()
    oks, lats, errs = 0, [], []
    for i in range(rounds):
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.settimeout(timeout)
        u.bind(('192.168.0.200', 0))
        t0 = time.time()
        try:
            u.sendto(q, (DST, port))
            data, _ = u.recvfrom(4096)
            dt = (time.time() - t0) * 1000
            oks += 1
            lats.append(dt)
        except Exception as e:
            errs.append(type(e).__name__)
        finally:
            u.close()
        time.sleep(0.3)
    if lats:
        print('%-30s OK %d/%d  min=%.0f max=%.0f avg=%.0f ms  %s' % (
            label, oks, rounds, min(lats), max(lats), sum(lats) / len(lats),
            ('errs=' + ','.join(sorted(set(errs)))) if errs else ''))
    else:
        print('%-30s FAIL 0/%d  %s' % (label, rounds, ','.join(sorted(set(errs))) or 'no-response'))


print('--- 隧道 (proxy route) ---')
for p, l, r in PROXY_TARGETS:
    one(p, l, rounds=r)
print('--- 直连 (direct route, 对照组) ---')
for p, l, r in DIRECT_TARGETS:
    one(p, l, rounds=5)

print('--- 大包 (EDNS0 4096, 查 google.com) ---')


def big():
    q = b'\xab\xcd\x01\x00\x00\x01\x00\x00\x00\x00\x00\x01' + \
        b''.join(bytes([len(p)]) + p.encode() for p in 'www.google.com'.split('.')) + b'\x00' + \
        struct.pack('!HH', 1, 1) + b'\x00\x00\x29\x10\x00\x00\x00\x00\x00\x00\x00'
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.settimeout(8)
    u.bind(('192.168.0.200', 0))
    t0 = time.time()
    try:
        u.sendto(q, (DST, 15353))
        data, _ = u.recvfrom(8192)
        print('大包 proxy   OK %.0f ms resp=%d bytes' % ((time.time() - t0) * 1000, len(data)))
    except Exception as e:
        print('大包 proxy   FAIL %s' % type(e).__name__)
    finally:
        u.close()


big()
