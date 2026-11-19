#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 收尾：把开关数量与接口字段清单同步到五个。"""
import io, sys

p = 'README.md'
s = io.open(p, encoding='utf-8', newline='').read()


def sub(old, new, label):
    global s
    c = s.count(old)
    if c != 1:
        print('!! ABORT %s: count=%d' % (label, c))
        sys.exit(1)
    s = s.replace(old, new, 1)
    print('   ok  %s' % label)


sub('#### 1. UDP 与 IPv6 策略（四个独立开关）',
    '#### 1. UDP 与 IPv6 策略（五个独立开关）',
    '小节标题')

sub('/ `udp_strict`（均可选，全缺返回 400）；`GET /air-api/proxy` 回显这四个开关',
    '/ `udp_strict` / `dns_tunnel`（均可选，全缺返回 400）；`GET /air-api/proxy` 回显这五个开关',
    '接口说明字段清单')

sub('- **四个开关都不跟随代理总开关**：',
    '- **五个开关都不跟随代理总开关**：',
    '不跟随总开关')

sub('`quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` 四个字段可任选，全缺返回 400',
    '`quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel` 五个字段可任选，全缺返回 400',
    'API 表字段')

sub('「UDP 与 IPv6 策略」四个开关与状态栏及场景建议条',
    '「UDP 与 IPv6 策略」五个开关与状态栏及场景建议条',
    '源码表模板描述')

with io.open(p, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('README.md written')
