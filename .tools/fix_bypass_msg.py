#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一 /bypass 的锁定文案为新名字（严格模式）。"""
import io, sys

P = 'admin-auth/proxy.go'
with io.open(P, 'r', encoding='utf-8', newline='') as f:
    s = f.read()
NL = '\r\n' if '\r\n' in s[:200000] else '\n'
old = 'UDP 全量拒止已开启，排除名单被锁定，不可启用'
c = s.count(old)
if c != 1:
    print('!! ABORT: count=%d' % c)
    sys.exit(1)
s = s.replace(old, '严格模式已开启，排除名单被锁定，不可启用', 1)
with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('proxy.go /bypass 文案已统一')
