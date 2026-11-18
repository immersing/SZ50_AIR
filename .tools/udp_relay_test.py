#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOCKS5 UDP ASSOCIATE tester -- 用于验证 SZ50 节点是否承载 UDP 转发。
用法: python .tools/udp_relay_test.py <socks_port> <dst_ip> <dst_port> [label]
"""
import socket, struct, sys, time

def dns_query(domain='example.com', qtype=1):
    tid = b'\x12\x34'
    flags = b'\x01\x00'
    qdcount = b'\x00\x01'
    rest = b'\x00\x00' * 3
    q = b''.join(bytes([len(p)]) + p.encode() for p in domain.split('.')) + b'\x00'
    return tid + flags + qdcount + rest + q + struct.pack('!HH', qtype, 1)


def socks5_udp(socks_host, socks_port, dst_ip, dst_port, payload, timeout=10):
    c = socket.create_connection((socks_host, socks_port), timeout=timeout)
    c.sendall(b'\x05\x01\x00')
    r = c.recv(2)
    if r != b'\x05\x00':
        raise RuntimeError('auth handshake failed: %r' % r)
    c.sendall(b'\x05\x03\x00\x01' + socket.inet_aton('0.0.0.0') + struct.pack('!H', 0))
    r = c.recv(10)
    if len(r) < 10 or r[0:2] != b'\x05\x00':
        raise RuntimeError('udp associate failed: %r' % r)
    if r[3] != 1:
        raise RuntimeError('unexpected atyp %d' % r[3])
    bnd = socket.inet_ntoa(r[4:8])
    bport = struct.unpack('!H', r[8:10])[0]
    host = bnd if bnd not in ('0.0.0.0', '::') else socks_host
    if host == '0.0.0.0':
        host = socks_host
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.settimeout(timeout)
    pkt = b'\x00\x00\x00\x01' + socket.inet_aton(dst_ip) + struct.pack('!H', dst_port) + payload
    t0 = time.time()
    u.sendto(pkt, (host, bport))
    data, addr = u.recvfrom(4096)
    dt = (time.time() - t0) * 1000
    c.close(); u.close()
    return data, dt


def main():
    port = int(sys.argv[1])
    dst_ip = sys.argv[2]
    dst_port = int(sys.argv[3])
    label = sys.argv[4] if len(sys.argv) > 4 else '%s:%d' % (dst_ip, dst_port)
    q = dns_query('example.com')
    try:
        data, dt = socks5_udp('127.0.0.1', port, dst_ip, dst_port, q, timeout=10)
        # 跳过 socks 头解析 DNS 响应
        if len(data) > 10 and data[3] == 1:
            dns = data[10:]
        else:
            dns = data
        answers = struct.unpack('!H', dns[6:8])[0] if len(dns) > 12 else -1
        print('OK   %-28s %.0f ms  resp=%d bytes  ancount=%d' % (label, dt, len(dns), answers))
        return 0
    except Exception as e:
        print('FAIL %-28s %s: %s' % (label, type(e).__name__, e))
        return 1


if __name__ == '__main__':
    sys.exit(main())
