#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接 UDP 探测：从笔记本经 RNDIS 向设备的 dokodemo UDP 入站发 DNS 查询。
用法: python .tools/udp_raw_test.py <dst_ip> <dst_port> <label>
"""
import socket, struct, sys, time


def dns_query(domain='example.com', qtype=1):
    tid = b'\x12\x34'
    flags = b'\x01\x00'
    qdcount = b'\x00\x01'
    rest = b'\x00\x00' * 3
    q = b''.join(bytes([len(p)]) + p.encode() for p in domain.split('.')) + b'\x00'
    return tid + flags + qdcount + rest + q + struct.pack('!HH', qtype, 1)


def main():
    dst_ip = sys.argv[1]
    dst_port = int(sys.argv[2])
    label = sys.argv[3] if len(sys.argv) > 3 else '%s:%d' % (dst_ip, dst_port)
    q = dns_query('example.com')
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.settimeout(8)
    u.bind(('192.168.0.200', 0))
    t0 = time.time()
    u.sendto(q, (dst_ip, dst_port))
    try:
        data, addr = u.recvfrom(4096)
        dt = (time.time() - t0) * 1000
        ancount = struct.unpack('!H', data[6:8])[0] if len(data) > 12 else -1
        print('OK   %-26s %.0f ms  from=%s  resp=%d bytes  ancount=%d' % (label, dt, addr[0], len(data), ancount))
        return 0
    except socket.timeout:
        print('FAIL %-26s TIMEOUT after %.0fs (无响应)' % (label, time.time() - t0))
        return 1
    except Exception as e:
        print('FAIL %-26s %s: %s' % (label, type(e).__name__, e))
        return 1


if __name__ == '__main__':
    sys.exit(main())
