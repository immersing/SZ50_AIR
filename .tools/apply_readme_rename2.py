#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 改名 + 联动扩为五项（上一步在写盘前中止，本步重做）。"""
import io, os, shutil, sys

P = 'README.md'
shutil.copy(P, '.tools/backups/README.md.prerename')
with io.open(P, 'r', encoding='utf-8', newline='') as f:
    s = f.read()
NL = '\r\n' if '\r\n' in s[:200000] else '\n'


def repl(old, new, label):
    global s
    c = s.count(old)
    if c == 0:
        print('!! ABORT %s: 未找到' % label)
        sys.exit(1)
    s = s.replace(old, new)
    print('   ok  %s（%d 处）' % (label, c))


def sub(old, new, label):
    global s
    o, n = old.replace('\n', NL), new.replace('\n', NL)
    c = s.count(o)
    if c != 1:
        print('!! ABORT %s: count=%d' % (label, c))
        sys.exit(1)
    s = s.replace(o, n, 1)
    print('   ok  %s' % label)


repl('DNS 经隧道解析', 'DNS 隧道解析', 'DNS 名')
repl('超级严格模式', 'UDP 全量拒止', '改名（全称）')
repl('超级严格', 'UDP 全量拒止', '改名（简称）')
repl('这四项', '这五项', '四项→五项')
repl('的四项开关改为锁定不可更改', '的五项开关改为锁定不可更改', '标题四项')
repl('四项随即解锁', '五项随即解锁', '解锁')
repl('`quic_block` / `ipv6_reject` / `ipv6_udp_block` 全部置为 true，并把代理排除名单',
     '`quic_block` / `ipv6_reject` / `ipv6_udp_block` / `dns_tunnel` 全部置为 true，并把代理排除名单',
     '拉齐字段清单')

row = ('| 开关改名与 DNS 隧道纳入全量拒止联动 (2026-09-25) | 1. **改名**：原「超级严格模式」更名为「**UDP 全量拒止**」，'
       '「DNS 经隧道解析」更名为「**DNS 隧道解析**」（界面、接口报错文案与本文档统一）。'
       '2. **联动扩为五项**：UDP 全量拒止开启时，除 QUIC 收口 / IPv6 拒止 / IPv6 UDP 拒止 / 排除名单外，'
       '**DNS 隧道解析也被强制打开并锁定**（`dns_tunnel` 加入拉齐与接口层拒绝清单：锁定期内写入 `false` 返回 400，'
       '幂等写入 `true` 仍 200）；关闭后 `dns_tunnel` 保持开启（更安全的默认值，不回滚），其余四项按原逻辑解锁。'
       '3. **测试**：`proxy_test.go` 的 1.56 段预置 `dns_tunnel=false` 以验证被拉回、锁定期间写入 '
       '`{"dns_tunnel":false}` 返回 400 且状态不变。 |')
sub('\n\n## 备份与空间状态', '\n' + row + '\n\n## 备份与空间状态', '升级记录新增条目')

with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('README.md done')
