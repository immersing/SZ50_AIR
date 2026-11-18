#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 收尾：去掉「结论作废」留痕措辞；把下游 UDP 直连的原因改成架构性说明。"""
import io, sys

p = 'README.md'
s = io.open(p, encoding='utf-8', newline='').read()


def sub(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        print('!! ABORT %s: count=%d' % (label, n))
        sys.exit(1)
    s = s.replace(old, new, 1)
    print('   ok  %s' % label)


sub('换机房后复测确认该节点已承载 UDP 转发（此前「不承载 UDP 转发」的结论作废），据此重做 DNS 上游。',
    '换机房后复测确认该节点承载 UDP 转发，据此重做 DNS 上游。',
    '新条目措辞')

sub('（该节点 `VLESS + xtls-rprx-vision` 不承载 UDP 转发）',
    '（原因不在节点能力：下游 UDP 只有 `udp dpt:53` 被劫持进 Xray，其余流量没有任何转发机制，要接管需 TUN/TPROXY）',
    '下游 UDP 直连原因')

with io.open(p, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('done')
