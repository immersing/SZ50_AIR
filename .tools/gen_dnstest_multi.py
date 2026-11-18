#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 D4/D5：上游改为明文 UDP 经隧道；D5 用 domains+skipFallback 做域名隔离。"""
import json, re, io, copy

src = io.open('admin-auth/proxy_rules.go', encoding='utf-8').read()
cidrs = re.findall(r'"([^"]+)"', re.search(r'var chinaCIDRs = \[\]string\{(.*?)\n\}', src, re.S).group(1))
domains = re.findall(r'"([^"]+)"', re.search(r'var chinaDomains = \[\]string\{(.*?)\n\}', src, re.S).group(1))
print('chinaCIDRs =', len(cidrs), '| chinaDomains =', len(domains))

base = json.load(io.open('.tools/dnstest_d.json', encoding='utf-8'))

variants = {
    # D4: 国内优先(expectedIPs 过滤) → 明文 UDP 1.1.1.1:53 经隧道
    'dnstest_d4.json': ({'address': '1.1.1.1', 'port': 53}, 15353, 'dns-in',
                        {'address': '223.5.5.5', 'expectedIPs': cidrs}),
    # D5: 域名隔离 —— 国内域名只问阿里(skipFallback 不进兜底列表)，其余只用境外(经隧道)
    'dnstest_d5.json': ({'address': '1.1.1.1', 'port': 53}, 15354, 'dns-in2',
                        {'address': '223.5.5.5', 'domains': domains, 'skipFallback': True}),
}

for name, (upstream, port, tag, cn_srv) in variants.items():
    cfg = copy.deepcopy(base)
    cfg['dns']['servers'] = [cn_srv, upstream]
    cfg['inbounds'][0]['port'] = port
    cfg['inbounds'][0]['tag'] = tag
    cfg['routing']['rules'][0]['inboundTag'] = [tag]
    cfg['log'] = {"loglevel": "debug",
                  "access": '/tmp/%s.log' % name.replace('.json', ''),
                  "error": '/tmp/%s.err' % name.replace('.json', '')}
    with io.open('.tools/' + name, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print('written', name, '| port', port, '| cn_srv =', json.dumps(cn_srv, ensure_ascii=False)[:80])
