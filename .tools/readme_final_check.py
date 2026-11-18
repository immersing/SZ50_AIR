#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 收尾核对：摘要补本轮内容、章节计数改六个、历史条目加解耦指向、登记验证脚本。"""
import io, os, shutil, sys

P = 'README.md'
shutil.copy(P, '.tools/backups/README.md.final')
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


# 1) 摘要：本轮内容
sub('更新日期：2026-09-25（末次更新：DNS 上游改为内置 DNS 模块按域名分流（新增「DNS 隧道解析」开关，可一键退回本地直连解析）—— 国内域名本地直连解析、境外域名经隧道解析，消除境外域名被污染与解析器出口不一致；此前',
    '更新日期：2026-09-25（末次更新：策略开关结构调整 —— 新增「严格模式」一键拉满全部防护'
    '（DNS 隧道解析 / IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / UDP 全量拒止 + 全局代理 + 禁用排除名单）并锁定、'
    '关闭时按快照逐项回滚；「UDP 全量拒止」与其它开关解耦，只保留对 QUIC 收口的依赖；'
    '此前 DNS 上游改为内置 DNS 模块按域名分流（新增「DNS 隧道解析」开关，可一键退回本地直连解析）—— '
    '国内域名本地直连解析、境外域名经隧道解析，消除境外域名被污染与解析器出口不一致；此前',
    '摘要行')

# 2) 章节标题计数
sub('#### 1. UDP 与 IPv6 策略（五个独立开关）',
    '#### 1. UDP 与 IPv6 策略（六个开关）',
    '章节计数')

# 3) 历史条目加解耦指向（保留"何时改的"，但不再与现状矛盾）
sub('| UDP 全量拒止的五项开关改为锁定不可更改 (2026-09-25) | ',
    '| UDP 全量拒止的五项开关改为锁定不可更改 (2026-09-25；同日稍后已解耦：这些锁定移交「严格模式」，UDP 全量拒止本身只保留对 QUIC 收口的依赖) | ',
    '历史条目 815')

sub('| 开关改名与 DNS 隧道纳入全量拒止联动 (2026-09-25) | ',
    '| 开关改名与 DNS 隧道纳入全量拒止联动 (2026-09-25；同日稍后已解耦：DNS 隧道的强制打开与锁定改由「严格模式」承担) | ',
    '历史条目 818')

# 4) 登记本次新增的可复跑验证脚本
sub('| `.tools/verify_ipv6_decouple.py` |',
    '| `.tools/check_strict_mode_ui.py`、`.tools/check_dns_switch_ui.py` | 代理页策略开关的真机**只读**界面校验（Playwright 经 `adb forward` + Basic 头）：核对严格模式锁定期七项置灰禁用、路由模式卡片禁用、DNS 隧道开关勾选态与控件名称顺序，并断言页面无 JS 报错；不点击开关、不改设备状态。 |\n'
    '| `.tools/dns_probe.py`、`.tools/dns_one.py` | DNS 上游分流的可复跑验证：向设备发真实 DNS 查询（经透明劫持链路），核对国内外域名的解析结果、耗时与解析器出口回显。 |\n'
    '| `.tools/udp_raw_test.py`、`.tools/udp_probe.py` | 下游 UDP 验证：前者经 dokodemo UDP 入站验证"UDP 经隧道转发"是否可用；后者强制经 RNDIS 发包，配合 `iptables -L AIR_PROXY_STRICT -vn` 计数核对 UDP 是否真被拒止。 |\n'
    '| `.tools/verify_ipv6_decouple.py` |',
    '登记验证脚本')

with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('README.md 收尾完成')
