#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修：补 strict_mode 写入 state + 修正 QUIC 锁定文案前缀。"""
import io, sys

P = 'admin-auth/proxy.go'
with io.open(P, 'r', encoding='utf-8', newline='') as f:
    s = f.read()
NL = '\r\n' if '\r\n' in s[:200000] else '\n'


def sub(old, new, label):
    global s
    o, n = old.replace('\n', NL), new.replace('\n', NL)
    c = s.count(o)
    if c != 1:
        print('!! ABORT %s: count=%d' % (label, c))
        sys.exit(1)
    s = s.replace(o, n, 1)
    print('   ok  %s' % label)


sub('{"error":"UDP 全量拒止严格模式已开启，QUIC 收口被锁定，不可更改"}',
    '{"error":"严格模式已开启，QUIC 收口被锁定，不可更改"}',
    '文案前缀')

sub('\t\tif req.DnsTunnel != nil {\n'
    '\t\t\tv := *req.DnsTunnel\n'
    '\t\t\tm.state.DnsTunnel = &v\n'
    '\t\t}',
    '\t\tif req.DnsTunnel != nil {\n'
    '\t\t\tv := *req.DnsTunnel\n'
    '\t\t\tm.state.DnsTunnel = &v\n'
    '\t\t}\n'
    '\t\tif req.StrictMode != nil {\n'
    '\t\t\tv := *req.StrictMode\n'
    '\t\t\tm.state.StrictMode = &v\n'
    '\t\t}',
    'strict_mode 写入')

with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('proxy.go fixed')
